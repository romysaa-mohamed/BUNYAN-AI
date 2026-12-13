"""Evaluate crack-segmentation models on a held-out test split and write evaluation/report.md.

    python -m scripts.evaluate_models --model baseline
    python -m scripts.evaluate_models --model ml
    python -m scripts.evaluate_models --model unet --weights models/unet_crack.pt     # needs torch (Colab)
    python -m scripts.evaluate_models --model yolo --weights models/damage.pt        # needs ultralytics (segmentation weights)
    python -m scripts.evaluate_models --summary                                      # builds the comparison table

Add `--negatives folder_of_crack_free_images` to measure the false-alarm rate on images WITHOUT cracks
(DeepCrack has none, so this is strongly recommended with e.g. SDNET2018 non-cracked images).
Pixel metrics are pooled over all test images. "tol3px" accepts predictions within 3 px of the annotation
(thin cracks are hard to annotate to the pixel). Strict metrics are the honest headline numbers.
"""
import argparse
import json
import time

import cv2
import numpy as np

import config
from computer_vision import detection, ml_segmenter as ml
from scripts.datasets_util import images_in, pairs, read
from scripts.map_metric import average_precision, dilate, instances

ROOT = config.DATA_DIR / "datasets" / "deepcrack"
OUT = config.BASE_DIR / "evaluation"
K = np.ones((7, 7), np.uint8)


def predictor(name, weights):
    if name == "baseline":
        def f(img):
            m = np.zeros(img.shape[:2], bool)
            for d in detection.detect(img):
                if d["damage_type"] == "crack":
                    m |= d["mask"]
            return m
        return f, detection.VERSION
    if name == "ml":
        clf = ml.load(config.ML_MODEL_PATH)
        th = ml.saved_threshold(config.ML_MODEL_PATH)
        return (lambda img: ml.to_mask(ml.predict_proba(img, clf), th)), f"{ml.VERSION} (threshold {th})"
    if name == "unet":
        from computer_vision import train_unet
        net = train_unet.load(weights)
        return (lambda img: train_unet.predict_mask(net, img)), f"unet:{weights}"
    if name == "yolo":
        from ultralytics import YOLO
        model = YOLO(weights)

        def f(img):
            r = model.predict(img, verbose=False, conf=0.25)[0]
            m = np.zeros(img.shape[:2], np.uint8)
            if r.masks is not None:
                for poly, cls in zip(r.masks.xy, r.boxes.cls):
                    if "crack" in r.names[int(cls)].lower() and len(poly) >= 3:  # spalling etc. are not cracks
                        cv2.fillPoly(m, [poly.astype(np.int32)], 1)
            return m > 0
        return f, f"yolo:{weights}"
    raise SystemExit("unknown model")


def detector(name, weights):
    """img -> [(score, mask)] scored crack instances, or None when the model gives no scores (U-Net)."""
    if name == "baseline":
        return lambda img: [(d["confidence"], d["mask"]) for d in detection.detect(img) if d["damage_type"] == "crack"]
    if name == "ml":
        clf, th = ml.load(config.ML_MODEL_PATH), ml.saved_threshold(config.ML_MODEL_PATH)
        return lambda img: [(d["confidence"], d["mask"]) for d in ml.detect(img, clf, th)]
    if name == "yolo":
        from computer_vision.model import yolo_detections
        from ultralytics import YOLO
        model = YOLO(weights)
        return lambda img: [(d["confidence"], d["mask"]) for d in
                            yolo_detections(model.predict(img, verbose=False, conf=0.05)[0], img.shape[:2])
                            if d["damage_type"] == "crack" and d["mask"] is not None]
    return None


def evaluate(name, weights, split, limit, negatives, root=None):
    pred_fn, version = predictor(name, weights)
    items = pairs(root or ROOT, split)[:limit]
    if not items:
        raise SystemExit("No test data. Run `python -m scripts.prepare_deepcrack`.")
    tp = fp = fn = ttp = tfp = tfn = 0
    ious, t0 = [], time.time()
    det_fn, per_image = detector(name, weights), []
    for ip, mp in items:
        img, gt = read(ip, mp)
        pred = pred_fn(img)
        tp += (pred & gt).sum(); fp += (pred & ~gt).sum(); fn += (~pred & gt).sum()
        gd, pdl = cv2.dilate(gt.astype(np.uint8), K) > 0, cv2.dilate(pred.astype(np.uint8), K) > 0
        ttp += (pred & gd).sum(); tfp += (pred & ~gd).sum(); tfn += (gt & ~pdl).sum()
        ious.append((pred & gt).sum() / max(1, (pred | gt).sum()))
        if det_fn:
            per_image.append(([(sc, dilate(m) > 0) for sc, m in det_fn(img)], instances(gt)))
    sec = (time.time() - t0) / len(items)
    prf = lambda a, b, c: (a / max(1, a + b), a / max(1, a + c))
    P, R = prf(tp, fp, fn)
    P2, R2 = prf(ttp, tfp, tfn)
    res = {"model": name, "version": version, "split": split, "n_images": len(items), "sec_per_image": round(sec, 2),
           "precision": round(float(P), 3), "recall": round(float(R), 3),
           "f1": round(float(2 * P * R / max(1e-9, P + R)), 3), "iou_pooled": round(float(tp / max(1, tp + fp + fn)), 3),
           "iou_mean_per_image": round(float(np.mean(ious)), 3),
           "tol3px_precision": round(float(P2), 3), "tol3px_recall": round(float(R2), 3),
           "tol3px_f1": round(float(2 * P2 * R2 / max(1e-9, P2 + R2)), 3)}
    if det_fn:
        res.update(map30=round(average_precision(per_image, 0.3), 3), map50=round(average_precision(per_image, 0.5), 3))
    if negatives:
        neg = images_in(negatives)
        flagged = sum(bool(pred_fn(cv2.imread(str(p))).sum() > 0.0005 * cv2.imread(str(p))[..., 0].size) for p in neg)
        res.update(negatives_n=len(neg), false_alarm_image_rate=round(flagged / max(1, len(neg)), 3))
    OUT.mkdir(exist_ok=True)
    (OUT / f"result_{name}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))


def summary():
    rows = [json.loads(p.read_text()) for p in sorted(OUT.glob("result_*.json"))]
    lines = ["# Crack segmentation - model comparison", "",
             f"Held-out test split ({rows[0]['n_images'] if rows else 0} images, never used for training or tuning; same images for every model).", "",
             "| Model | Precision | Recall | F1 | IoU (pooled) | IoU (mean/img) | F1 tol-3px | mAP@0.3 | mAP@0.5 | s/image | False-alarm rate |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -r["iou_pooled"]):
        lines.append(f"| {r['version']} | {r['precision']} | {r['recall']} | {r['f1']} | {r['iou_pooled']} | "
                     f"{r['iou_mean_per_image']} | {r['tol3px_f1']} | {r.get('map30', 'n/a')} | {r.get('map50', 'n/a')} | {r['sec_per_image']} | {r.get('false_alarm_image_rate', 'not measured')} |")
    lines += ["", "Notes: mAP is instance-level on dilated masks (see scripts/map_metric.py); U-Net outputs no per-instance score, so it shows n/a. The crack datasets contain no crack-free images, so the false-alarm rate is only reported when `--negatives` is given.",
              "Results come from one dataset; they do not guarantee the same performance on other buildings, cameras or lighting."]
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["baseline", "ml", "unet", "yolo"])
    ap.add_argument("--weights")
    ap.add_argument("--split", default="test")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--negatives")
    ap.add_argument("--root")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    summary() if a.summary else evaluate(a.model, a.weights, a.split, a.limit, a.negatives, a.root)
