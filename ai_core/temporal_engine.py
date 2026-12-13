"""Temporal Engine: change over time, from photos of the same element and from repeated measurements."""
from ai_analysis import trends
from computer_vision import temporal

NAME = "Temporal Engine"


def compare_photos(before_bgr, after_bgr, mask_fn=None):
    return temporal.compare(before_bgr, after_bgr, mask_fn) if mask_fn else temporal.compare(before_bgr, after_bgr)


def measurement_trends(measurements):
    return trends.analyse(measurements)


__all__ = ["NAME", "compare_photos", "measurement_trends", "temporal"]
