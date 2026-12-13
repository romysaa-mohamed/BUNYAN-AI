"""Upload -> validate -> assess -> detect -> save into the building record."""
import cv2

from computer_vision.model import annotate, run_inference
from computer_vision.preprocessing import assess_quality, decode_image, preprocess
from database.models import AIDetectionResult, Image
from database.operations import add, image_file, new_image_name


def store_image(data, building_id, uploader_id, analyze=True, painted=False, **fields):
    """Returns (image_row, detections, error)."""
    img, error = decode_image(data)
    if error:
        return None, [], error
    img = preprocess(img)
    score, issues = assess_quality(img)
    name = new_image_name()
    cv2.imwrite(image_file(name), img)
    detections, version, annotated = [], None, None
    if analyze:
        detections, version = run_inference(img)
        annotated = new_image_name()
        cv2.imwrite(image_file(annotated), annotate(img, detections))
    if painted:
        issues = issues + ["السطح مدهون أو مرمم حديثًا: الدليل غير كافٍ للمقارنة"]
    row = add(Image(building_id=building_id, uploader_id=uploader_id, path=name,
                    annotated_path=annotated, quality_score=score,
                    quality_issues="، ".join(issues), painted_surface=painted, **fields))
    for d in detections:
        x, y, w, h = d["box"]
        add(AIDetectionResult(image_id=row.id, damage_type=d["damage_type"],
                              confidence=d["confidence"], x=x, y=y, w=w, h=h,
                              model_version=d.get("version", version)))
    return row, detections, None
