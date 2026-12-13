"""Instance-level average precision for crack detections.

Ground truth instances = connected components of the (dilated) annotation mask. Predictions = scored
instances from the model. A prediction matches a ground-truth instance when their mask IoU >= thr.
Because cracks are 2-5 px wide, masks are dilated by `tol` px before the IoU (same idea as the 3 px
tolerance used for pixel metrics). Reported as mAP@0.3 and mAP@0.5 over this single class.
"""
import cv2
import numpy as np


def dilate(mask, tol=3):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * tol + 1, 2 * tol + 1))
    return cv2.dilate(mask.astype(np.uint8), k)


def instances(mask, tol=3, min_area=30):
    """Ground-truth instances. Predictions must be passed through `dilate` too (same tolerance)."""
    m = dilate(mask, tol)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m)
    return [labels == i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= min_area]


def _iou(a, b):
    return float((a & b).sum()) / max(1, float((a | b).sum()))


def average_precision(per_image, thr=0.5):
    """per_image: list of (pred=[(score, mask)], gt=[mask]). Returns AP (all-point interpolation)."""
    records, n_gt = [], 0
    for preds, gts in per_image:
        n_gt += len(gts)
        used = set()
        for score, pm in sorted(preds, key=lambda p: -p[0]):
            best, best_j = 0.0, -1
            for j, g in enumerate(gts):
                if j in used:
                    continue
                v = _iou(pm, g)
                if v > best:
                    best, best_j = v, j
            hit = best >= thr
            if hit:
                used.add(best_j)
            records.append((score, hit))
    if n_gt == 0:
        return None
    records.sort(key=lambda r: -r[0])
    tp = np.cumsum([r[1] for r in records]) if records else np.array([])
    fp = np.cumsum([not r[1] for r in records]) if records else np.array([])
    if not len(tp):
        return 0.0
    recall = tp / n_gt
    precision = tp / np.maximum(1, tp + fp)
    mrec = np.concatenate([[0.0], recall, [1.0]])
    mpre = np.concatenate([[0.0], precision, [0.0]])
    for i in range(len(mpre) - 2, -1, -1):
        mpre[i] = max(mpre[i], mpre[i + 1])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]).sum())
