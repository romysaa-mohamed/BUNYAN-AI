"""Inference front door.

Cracks: trained U-Net, else the ML pixel model, else OpenCV.
Other damage: trained YOLO (boxes only, its masks are not reliable), else the OpenCV spalling heuristic.
"""
from functools import lru_cache

import cv2
import numpy as np

import config
from computer_vision import detection, ml_segmenter

# BGR colours of the overlay
COLORS = {"crack": (110, 80, 255), "spalling": (36, 165, 245), "exposed_bars": (60, 60, 220),
          "corrosion_stain": (30, 105, 200), "efflorescence": (200, 200, 60), "surface": (240, 200, 70)}
TAGS = {"crack": "CRACK?", "spalling": "SPALL?", "exposed_bars": "BARS?", "corrosion_stain": "RUST?",
        "efflorescence": "SALTS?", "surface": "SURFACE?"}


@lru_cache(maxsize=1)
def _yolo():
    if not config.MODEL_PATH.exists():
        return None
    try:
        from ultralytics import YOLO
    except ImportError:
        return None
    return YOLO(str(config.MODEL_PATH))


@lru_cache(maxsize=1)
def _unet():
    if not config.UNET_PATH.exists():
        return None
    try:
        from computer_vision import train_unet
        return train_unet.load(config.UNET_PATH)
    except ImportError:  # torch / segmentation-models-pytorch not installed
        return None


def _ml():
    return ml_segmenter.load(config.ML_MODEL_PATH)


def backend_name():
    if _unet() is not None:
        crack = "U-Net"
    else:
        crack = ml_segmenter.VERSION if _ml() else detection.VERSION
    other = "YOLO" if _yolo() else "OpenCV"
    return f"{crack} (شروخ) + {other} (تلف آخر)"


def _class_of(name):
    name = name.lower()
    if name in config.DAMAGE_CLASSES:
        return name
    if "crack" in name:
        return "crack"
    return "spalling" if "spall" in name else "surface"


def _cracks(img):
    """Returns (crack detections with masks, version)."""
    net = _unet()
    if net is not None:
        from computer_vision import train_unet
        prob = train_unet.predict_proba(net, img)
        mask = ml_segmenter.to_mask(prob, config.UNET_THRESHOLD)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
        found = []
        for i in range(1, n):
            x, y, w, h, _area = stats[i]
            comp = labels == i
            found.append({"damage_type": "crack", "confidence": round(float(prob[comp].mean()), 2),
                          "box": (int(x), int(y), int(w), int(h)), "mask": comp})
        return found, "unet-crack-1.0"
    clf = _ml()
    if clf is not None:
        threshold = ml_segmenter.saved_threshold(config.ML_MODEL_PATH, config.ML_THRESHOLD)
        return ml_segmenter.detect(img, clf, threshold), ml_segmenter.VERSION
    return [d for d in detection.detect(img) if d["damage_type"] == "crack"], detection.VERSION


def _other_damage(img):
    model = _yolo()
    if model is None:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return [dict(d, version=detection.VERSION) for d in detection._spalling_candidates(gray)]
    result = model.predict(img, verbose=False, conf=config.YOLO_CONF)[0]
    return [dict(d, mask=None, version="yolo11s-damage-1.0")
            for d in yolo_detections(result, img.shape[:2]) if d["damage_type"] != "crack"]


def run_inference(img):
    """Returns (detections, model_version). Each detection also carries its own "version"."""
    cracks, version = _cracks(img)
    found = [dict(d, version=version) for d in cracks]
    best = lambda items: sorted(items, key=lambda d: d["confidence"], reverse=True)[:10]
    other = _other_damage(img)
    names = " + ".join(dict.fromkeys([version] + [d["version"] for d in other]))
    return best(found) + best(other), names


def yolo_detections(result, shape):
    """Convert one ultralytics result to our detections. Segmentation weights give real masks;
    detection-only weights give boxes and mask=None."""
    h, w = shape
    polygons = list(result.masks.xy) if getattr(result, "masks", None) is not None else []
    found = []
    for i, box in enumerate(result.boxes):
        x1, y1, x2, y2 = (int(v) for v in box.xyxy[0])
        mask = None
        if i < len(polygons) and len(polygons[i]) >= 3:
            canvas = np.zeros((h, w), np.uint8)
            cv2.fillPoly(canvas, [np.round(polygons[i]).astype(np.int32)], 1)
            mask = canvas.astype(bool)
        found.append({"damage_type": _class_of(result.names[int(box.cls)]),
                      "confidence": round(float(box.conf), 2),
                      "box": (x1, y1, x2 - x1, y2 - y1), "mask": mask})
    return found


def annotate(img, detections):
    out = img.copy()
    thick = max(2, max(img.shape[:2]) // 400)
    for i, d in enumerate(detections, 1):
        color = COLORS[d["damage_type"]]
        if d.get("mask") is not None:
            layer = out.copy()
            mask = cv2.dilate(d["mask"].astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            layer[mask] = color
            out = cv2.addWeighted(layer, 0.55, out, 0.45, 0)
        x, y, w, h = d["box"]
        cv2.rectangle(out, (x, y), (x + w, y + h), color, thick)
        cv2.putText(out, f"{i} {TAGS[d['damage_type']]} {d['confidence']:.2f}",
                    (x, max(18, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)
    return out
