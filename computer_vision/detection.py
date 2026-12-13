"""Classical OpenCV baseline for visible-damage indicators.

This is NOT a trained model. It highlights dark thin structures (possible
cracks) and rough dark patches (possible spalling) for an engineer to review.
Shadows, wires, joints and stains can trigger false positives, and fine or
painted-over cracks are missed.
"""
import cv2
import numpy as np

VERSION = "opencv-baseline-1.0"


def _crack_candidates(gray):
    smooth = cv2.GaussianBlur(gray, (3, 3), 0)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    blackhat = cv2.morphologyEx(smooth, cv2.MORPH_BLACKHAT, kernel)
    threshold = max(25.0, float(blackhat.mean() + 3 * blackhat.std()))
    mask = (blackhat > threshold).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    min_length = 0.12 * max(gray.shape)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        length = float(np.hypot(w, h))
        if length < min_length or area < 60:
            continue
        thinness = area / (length * length)  # low = line-like
        if thinness > 0.12:
            continue
        contrast = float(blackhat[labels == i].mean())
        score = (0.35 + 0.3 * min(length / (0.5 * max(gray.shape)), 1)
                 + 0.3 * min(contrast / 90, 1))
        yield {"damage_type": "crack", "confidence": round(min(score, 0.95), 2),
               "box": (int(x), int(y), int(w), int(h)), "mask": labels == i}


def _spalling_candidates(gray):
    blur = cv2.GaussianBlur(gray, (21, 21), 0)
    dark = blur < float(np.median(blur)) - max(22.0, 1.2 * float(blur.std()))
    rough = cv2.blur(np.abs(cv2.Laplacian(gray, cv2.CV_32F)), (15, 15))
    mask = (dark & (rough > float(np.median(rough)) * 1.4)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((11, 11), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        fraction = area / gray.size
        if not 0.012 <= fraction <= 0.5 or area / (w * h) < 0.4:
            continue
        score = 0.4 + 0.4 * min(fraction / 0.1, 1)
        yield {"damage_type": "spalling", "confidence": round(score, 2),
               "box": (int(x), int(y), int(w), int(h)), "mask": labels == i}


def detect(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    found = list(_spalling_candidates(gray)) + list(_crack_candidates(gray))
    return sorted(found, key=lambda d: d["confidence"], reverse=True)[:8]
