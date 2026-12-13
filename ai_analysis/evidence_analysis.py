"""BUNYAN Evidence Intelligence Engine: collect, validate, integrate, explain."""
import json
import re
from difflib import SequenceMatcher

from sqlalchemy import select

from ai_analysis import data_quality
from ai_analysis.prioritization import prioritize
from database.db import session_scope
from database.models import (AIDetectionResult, AIPrioritization, Building, EarthquakeEvent, Image, ImageComparison,
                             Inspection, MaintenanceRecord, Measurement, ResidentReport,
                             StructuralElement, WeatherRecord)
from database.operations import add, notify


def collect(building_id):
    with session_scope() as s:
        def rows(model):
            return list(s.scalars(select(model).where(model.building_id == building_id)))
        return {
            "building": s.get(Building, building_id),
            "inspections": rows(Inspection), "images": rows(Image), "elements": rows(StructuralElement),
            "measurements": rows(Measurement), "reports": rows(ResidentReport), "comparisons": rows(ImageComparison),
            "maintenance": rows(MaintenanceRecord), "weather": rows(WeatherRecord),
            "detections": [tuple(r) for r in s.execute(
                select(AIDetectionResult, Image).join(Image)
                .where(Image.building_id == building_id))],
            "earthquakes": list(s.scalars(select(EarthquakeEvent))),
        }


def analyze(building_id):
    ev = collect(building_id)
    completeness, checks = data_quality.assess(ev)
    result = prioritize(ev)
    result.update(completeness=completeness, checks=checks,
                  conflicts=data_quality.conflicts(ev), evidence=ev,
                  missing=[hint for _, ok, hint in checks if not ok])
    return result


def save_analysis(building_id):
    """Persist a snapshot and notify engineers when priority becomes high."""
    result = analyze(building_id)
    with session_scope() as s:
        previous = s.scalar(select(AIPrioritization.priority)
                            .where(AIPrioritization.building_id == building_id)
                            .order_by(AIPrioritization.id.desc()).limit(1))
    add(AIPrioritization(
        building_id=building_id, priority=result["priority"], score=result["score"],
        completeness=result["completeness"],
        reasons_json=json.dumps(result["reasons"], ensure_ascii=False),
        missing_json=json.dumps(result["missing"], ensure_ascii=False)))
    if result["priority"] == "high" and previous != "high":
        notify(f"المبنى {result['evidence']['building'].name} أصبح بأولوية معاينة عالية.")
    return result


def _normalize(text):
    text = re.sub(r"[ً-ْـ]", "", text)
    text = text.translate(str.maketrans("أإآىة", "ااايه"))
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def similar_reports(report, others, threshold=0.55):
    """Open reports of the same building that look like this one."""
    base = _normalize(report.description)
    out = []
    for other in others:
        if other.id == report.id or other.building_id != report.building_id or other.status == "closed":
            continue
        ratio = SequenceMatcher(None, base, _normalize(other.description)).ratio()
        if ratio >= threshold or (other.report_type == report.report_type and other.floor == report.floor):
            out.append(other)
    return out
