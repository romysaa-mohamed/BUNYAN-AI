import io

import cv2
import numpy as np

from ai_analysis.evidence_analysis import analyze, similar_reports
from computer_vision.detection import detect
from computer_vision.preprocessing import assess_quality, decode_image
from database.models import Building, ResidentReport
from database.operations import add, fetch
from database.seed import synthetic_concrete
from device_integration.data_import import parse_csv
from reports.report_generator import build_pdf


def _img(data):
    return decode_image(data)[0]


def test_invalid_upload_rejected():
    assert decode_image(b"not an image")[0] is None


def test_detector_finds_drawn_crack_and_ignores_flat_surface():
    assert any(d["damage_type"] == "crack" for d in detect(_img(synthetic_concrete(1, cracks=1))))
    assert detect(np.full((600, 800, 3), 150, np.uint8)) == []


def test_blurry_image_scores_lower():
    sharp = _img(synthetic_concrete(2))
    assert assess_quality(cv2.GaussianBlur(sharp, (0, 0), 8))[0] < assess_quality(sharp)[0]


def test_priority_is_explained():
    codes = {b.code: b.id for b in fetch(Building)}
    high = analyze(codes["BLD-001"])
    assert high["priority"] == "high" and high["reasons"]
    assert analyze(codes["BLD-002"])["priority"] == "routine"


def test_missing_evidence_is_not_safety():
    b = add(Building(code="T-EMPTY", name="x", latitude=0, longitude=0))
    result = analyze(b.id)
    assert result["completeness"] == 0 and result["priority"] == "medium"
    assert any(points == 25 for points, _ in result["reasons"])  # never inspected


def test_similar_reports():
    rows = fetch(ResidentReport)
    a = rows[0]
    twin = ResidentReport(id=999, building_id=a.building_id, report_type="أخرى", floor=5,
                          description=a.description, status="new")
    assert twin in similar_reports(a, rows + [twin])


def test_csv_import_validates():
    groups, errors = parse_csv(io.StringIO("device_type,value\nUPV,3.2\nFoo,1\nUPV,-1\n"))
    assert len(groups["UPV"]) == 1 and len(errors) == 2


def test_pdf_report():
    pdf = build_pdf(fetch(Building, Building.code == "BLD-001")[0].id)
    assert pdf.startswith(b"%PDF") and len(pdf) > 20_000
