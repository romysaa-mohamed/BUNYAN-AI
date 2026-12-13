"""Learned crack segmenter (CPU-only, no deep-learning framework needed).

A gradient-boosted pixel classifier trained on multi-scale ridge/contrast features.
It is a REAL trained model (learned from annotated crack masks), light enough to train
on a laptop. It is a stronger baseline than the hand-written OpenCV rules and is compared
against them (and against YOLO/U-Net) by scripts/evaluate_models.py.
"""
from __future__ import annotations
import cv2
import numpy as np

VERSION = "ml-hgb-pixel-1.0"
SIGMAS = (1.0, 1.5, 2.5, 4.0)
WORK_SIDE = 640          # images are analysed at this max side, masks are resized back


def _prep(img_bgr):
    h, w = img_bgr.shape[:2]
    s = min(1.0, WORK_SIDE / max(h, w))
    small = cv2.resize(img_bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img_bgr
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return small, gray, s


def features(gray: np.ndarray) -> np.ndarray:
    """(H*W, F) feature matrix. Cracks = thin dark ridges -> Hessian eigenvalues + black-hat + contrast."""
    g = gray / 255.0
    bg = cv2.GaussianBlur(g, (0, 0), 15)
    feats = [g - bg, (g - bg) / (cv2.GaussianBlur(np.abs(g - bg), (0, 0), 15) + 1e-3)]
    for s in SIGMAS:
        sm = cv2.GaussianBlur(g, (0, 0), s)
        ixx = cv2.Sobel(sm, cv2.CV_32F, 2, 0, ksize=3)
        iyy = cv2.Sobel(sm, cv2.CV_32F, 0, 2, ksize=3)
        ixy = cv2.Sobel(sm, cv2.CV_32F, 1, 1, ksize=3)
        tmp = np.sqrt(((ixx - iyy) / 2) ** 2 + ixy ** 2)
        l1, l2 = (ixx + iyy) / 2 + tmp, (ixx + iyy) / 2 - tmp      # l1 >= l2 ; dark ridge -> l1 large
        norm = s ** 2
        feats += [l1 * norm, l2 * norm, (sm - bg)]
        gm = np.hypot(cv2.Sobel(sm, cv2.CV_32F, 1, 0), cv2.Sobel(sm, cv2.CV_32F, 0, 1))
        feats.append(gm * s)
    for k in (9, 21):
        kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        feats.append(cv2.morphologyEx(cv2.GaussianBlur(g, (0, 0), 1), cv2.MORPH_BLACKHAT, kern))
    feats.append(np.sqrt(np.maximum(cv2.GaussianBlur(g * g, (0, 0), 5) - cv2.GaussianBlur(g, (0, 0), 5) ** 2, 0)))
    return np.stack([f.ravel() for f in feats], axis=1).astype(np.float32)


def train(pairs, model_path, max_pos=800, max_neg=1600, seed=0, meta=None):
    """pairs: iterable of (bgr_image, binary_mask). Saves a joblib model (+ optional metadata)."""
    import joblib
    from sklearn.ensemble import HistGradientBoostingClassifier
    rng = np.random.default_rng(seed)
    X, y = [], []
    for img, mask in pairs:
        _, gray, s = _prep(img)
        m = cv2.resize(mask.astype(np.uint8), (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_NEAREST).ravel() > 0
        F = features(gray)
        pos, neg = np.flatnonzero(m), np.flatnonzero(~m)
        pi = rng.choice(pos, min(max_pos, len(pos)), replace=False) if len(pos) else pos
        ni = rng.choice(neg, min(max_neg, len(neg)), replace=False)
        X.append(F[pi]); y.append(np.ones(len(pi), np.uint8))
        X.append(F[ni]); y.append(np.zeros(len(ni), np.uint8))
    X, y = np.concatenate(X), np.concatenate(y)
    clf = HistGradientBoostingClassifier(max_iter=120, learning_rate=0.15, max_leaf_nodes=31,
                                         class_weight={0: 1.0, 1: 1.5}, random_state=seed)
    clf.fit(X, y)
    joblib.dump({"model": clf, "version": VERSION, "n_samples": int(len(y)), **(meta or {})}, model_path)
    return clf


_cache = {}


def _bundle(model_path):
    import joblib
    key = str(model_path)
    if key not in _cache:
        _cache[key] = joblib.load(model_path) if model_path.exists() else None
    return _cache[key]


def load(model_path):
    b = _bundle(model_path)
    return b["model"] if b else None


def saved_threshold(model_path, default=0.65):
    """Decision threshold chosen on a validation split at training time."""
    b = _bundle(model_path)
    return float(b.get("threshold", default)) if b else default


def predict_proba(img_bgr, clf) -> np.ndarray:
    """Probability map (H, W) at the ORIGINAL image size."""
    h, w = img_bgr.shape[:2]
    _, gray, _ = _prep(img_bgr)
    p = clf.predict_proba(features(gray))[:, 1].reshape(gray.shape).astype(np.float32)
    return cv2.resize(p, (w, h), interpolation=cv2.INTER_LINEAR)


def to_mask(prob, threshold=0.5, min_area_frac=0.0004):
    m = (prob >= threshold).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    min_area = max(30, int(min_area_frac * m.size))
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] >= min_area:
            keep[labels == i] = 1
    return keep.astype(bool)


def detect(img_bgr, clf, threshold=0.5):
    """Same output format as computer_vision.detection.detect (with real masks)."""
    prob = predict_proba(img_bgr, clf)
    mask = to_mask(prob, threshold)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        comp = labels == i
        out.append({"damage_type": "crack", "confidence": round(float(prob[comp].mean()), 2),
                    "box": (int(x), int(y), int(w), int(h)), "mask": comp, "area_px": int(area)})
    return sorted(out, key=lambda d: d["confidence"], reverse=True)[:12]
