"""Image validation, quality assessment and preprocessing."""
import cv2
import numpy as np

MAX_BYTES = 10 * 1024 * 1024
MIN_SIDE = 200
MAX_SIDE = 1600


def decode_image(data: bytes):
    """Returns (bgr_image, error)."""
    if not data or len(data) > MAX_BYTES:
        return None, "حجم الملف غير مقبول (الحد الأقصى 10 ميجا)."
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None, "الملف ليس صورة صالحة (JPG أو PNG)."
    if min(img.shape[:2]) < MIN_SIDE:
        return None, f"الصورة صغيرة جدًا. أقل ضلع مطلوب {MIN_SIDE} بكسل."
    return img, None


def preprocess(img):
    scale = MAX_SIDE / max(img.shape[:2])
    if scale < 1:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return img


def assess_quality(img):
    """Returns (score 0..100, list of issues)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    issues, score = [], 100
    if cv2.Laplacian(gray, cv2.CV_64F).var() < 40:
        issues.append("الصورة غير واضحة (ضبابية)")
        score -= 45
    mean = float(gray.mean())
    if mean < 55:
        issues.append("الإضاءة ضعيفة")
        score -= 30
    elif mean > 210:
        issues.append("الصورة شديدة السطوع")
        score -= 30
    if gray.std() < 12:
        issues.append("تباين منخفض أو سطح أملس (قد يكون مدهونًا حديثًا)")
        score -= 20
    if min(gray.shape) < 480:
        issues.append("الدقة منخفضة")
        score -= 15
    return max(score, 0), issues
