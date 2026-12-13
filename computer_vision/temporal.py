"""Temporal image engine: did visible damage on the SAME element change between two photos?

Pipeline: align (ORB + RANSAC homography) -> detect damage in both -> compare inside the overlap.
It never claims a change when the alignment is unreliable. A result is a prompt for an engineer to
look, not a measurement of crack width or a statement about safety.
"""
import cv2
import numpy as np

from computer_vision import detection

VERSION = "temporal-1.0"
MIN_INLIERS = 25          # fewer matched points than this -> the two photos are not comparable
MIN_INLIER_RATIO = 0.30
TOLERANCE_PX = 6          # a crack that moved less than this between photos is the same crack
MIN_NEW_LENGTH_PX = 40    # new crack length (skeleton pixels) worth reporting
GROWTH_RATIO = 0.15       # relative growth of total crack length worth reporting
MIN_AREA_FRACTION = 0.01  # overlap smaller than this share of the image -> unreliable


def _gray(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(g)


def align(reference, moving):
    """Warp `moving` onto `reference`. Returns dict(image, valid, inliers, inlier_ratio, ok, reason)."""
    h, w = reference.shape[:2]
    moving = cv2.resize(moving, (w, h)) if moving.shape[:2] != (h, w) else moving
    orb = cv2.ORB_create(4000)
    k1, d1 = orb.detectAndCompute(_gray(reference), None)
    k2, d2 = orb.detectAndCompute(_gray(moving), None)
    fail = {"image": moving, "valid": np.ones((h, w), bool), "inliers": 0, "inlier_ratio": 0.0, "ok": False}
    if d1 is None or d2 is None or len(k1) < MIN_INLIERS or len(k2) < MIN_INLIERS:
        return {**fail, "reason": "الصورتان لا تحتويان نقاطًا كافية للمطابقة"}
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(d2, d1, k=2)
    good = [m for m, n in (p for p in pairs if len(p) == 2) if m.distance < 0.75 * n.distance]
    if len(good) < MIN_INLIERS:
        return {**fail, "reason": "تعذرت مطابقة الصورتين (عنصران مختلفان أو زاوية مختلفة جدًا)"}
    src = np.float32([k2[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([k1[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, inl = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
    if H is None:
        return {**fail, "reason": "تعذر حساب التحويل بين الصورتين"}
    n_in = int(inl.sum())
    ratio = n_in / len(good)
    warped = cv2.warpPerspective(moving, H, (w, h))
    valid = cv2.warpPerspective(np.full((h, w), 255, np.uint8), H, (w, h)) > 0
    valid = cv2.erode(valid.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    ok = n_in >= MIN_INLIERS and ratio >= MIN_INLIER_RATIO and valid.mean() >= MIN_AREA_FRACTION * 10
    reason = "" if ok else "المطابقة ضعيفة: لا يمكن الجزم بتغير أو بثبات"
    return {"image": warped, "valid": valid, "inliers": n_in, "inlier_ratio": round(ratio, 2), "ok": bool(ok),
            "reason": reason}


def damage_masks(img):
    """{'crack': bool mask, 'spalling': bool mask} from whichever model is active."""
    from computer_vision.model import run_inference
    found, version = run_inference(img)
    if any(d["damage_type"] == "spalling" and d.get("mask") is None for d in found):
        # YOLO gives boxes only: compare spalling areas with the classical masks instead
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        found = found + list(detection._spalling_candidates(gray))
    out = {"crack": np.zeros(img.shape[:2], bool), "spalling": np.zeros(img.shape[:2], bool)}
    for d in found:
        if d["damage_type"] in out and d.get("mask") is not None:
            out[d["damage_type"]] |= d["mask"].astype(bool)
    return out, version


def _length(mask):
    from skimage.morphology import skeletonize
    return int(skeletonize(mask).sum()) if mask.any() else 0


def compare(before, after, mask_fn=damage_masks):
    """Compare two BGR photos of the same element. `mask_fn(img) -> ({type: mask}, version)`."""
    al = align(before, after)
    result = {"version": VERSION, "alignment_ok": bool(al["ok"]), "inliers": al["inliers"],
              "inlier_ratio": al["inlier_ratio"], "aligned": al["image"], "types": {}}
    if not al["ok"]:
        result.update(verdict="unreliable", message=al["reason"])
        return result
    m_before, ver = mask_fn(before)
    m_after, _ = mask_fn(al["image"])
    valid = al["valid"]
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * TOLERANCE_PX + 1,) * 2)
    verdict = "no_visible_change"
    for kind in ("crack", "spalling"):
        b, a = m_before[kind] & valid, m_after[kind] & valid
        near_b = cv2.dilate(b.astype(np.uint8), k) > 0
        near_a = cv2.dilate(a.astype(np.uint8), k) > 0
        new, gone = a & ~near_b, b & ~near_a
        len_b, len_a, len_new = _length(b), _length(a), _length(new)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(new.astype(np.uint8))
        regions = [tuple(int(v) for v in stats[i, :4]) for i in range(1, n)
                   if stats[i, cv2.CC_STAT_AREA] >= 30]
        growth = (len_a - len_b) / len_b if len_b else (1.0 if len_a else 0.0)
        changed = (kind == "crack" and len_new >= MIN_NEW_LENGTH_PX and (growth >= GROWTH_RATIO or not len_b)) or \
                  (kind == "spalling" and new.sum() > 0.005 * new.size)
        result["types"][kind] = {"before_px": int(b.sum()), "after_px": int(a.sum()),
                                 "length_before_px": len_b, "length_after_px": len_a,
                                 "new_px": int(new.sum()), "new_length_px": len_new,
                                 "disappeared_px": int(gone.sum()), "growth_ratio": round(growth, 2),
                                 "new_regions": regions, "changed": bool(changed)}
        if changed:
            verdict = "possible_growth"
    result.update(verdict=verdict, model_version=ver, message={
        "no_visible_change": "لا تغير ظاهر بين الصورتين ضمن قدرة الكشف الحالية.",
        "possible_growth": "ظهر تلف جديد أو زيادة في الطول. يلزم معاينة المهندس لنفس العنصر."}[verdict])
    return result


def overlay(aligned_after, result):
    """The later photo with the NEW damage regions boxed."""
    out = aligned_after.copy()
    for kind, color in (("crack", (110, 80, 255)), ("spalling", (36, 165, 245))):
        for x, y, w, h in result.get("types", {}).get(kind, {}).get("new_regions", []):
            cv2.rectangle(out, (x, y), (x + w, y + h), color, 3)
    return out
