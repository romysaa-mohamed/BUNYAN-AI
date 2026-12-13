"""Vision Engine: damage indicators in a single photo."""
from computer_vision.model import annotate, backend_name, run_inference
from computer_vision.preprocessing import assess_quality, decode_image, preprocess

NAME = "Vision Engine"


def analyze(data: bytes):
    """bytes -> dict(image, quality, issues, detections, model_version, annotated) or dict(error)."""
    img, error = decode_image(data)
    if error:
        return {"error": error}
    img = preprocess(img)
    score, issues = assess_quality(img)
    detections, version = run_inference(img)
    return {"image": img, "quality": score, "issues": issues, "detections": detections,
            "model_version": version, "annotated": annotate(img, detections)}


__all__ = ["NAME", "analyze", "backend_name"]
