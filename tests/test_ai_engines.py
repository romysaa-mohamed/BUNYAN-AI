"""Tests for the learned segmenter, per-element trends, vibration anomaly detection and fusion."""
from datetime import datetime, timedelta
from types import SimpleNamespace as NS

from pathlib import Path

import cv2
import numpy as np
import pytest

import config
from ai_analysis import trends, vibration as vib
from ai_analysis.evidence_analysis import analyze
from ai_analysis.fusion import fuse
from computer_vision import ml_segmenter as ml
from database.models import Building
from database.operations import fetch

DEEPCRACK = Path(__file__).resolve().parents[1] / "data" / "datasets" / "deepcrack"


def m(element, value, day, insp, metric="pulse_velocity", source="MANUAL"):
    return NS(element_id=element, metric=metric, value=value, inspection_id=insp, data_source=source,
              timestamp=datetime(2026, 1, 1) + timedelta(days=day))


def test_trend_is_per_element_not_global_average():
    rows = [m(1, 4.2, 0, 10), m(1, 4.2, 0, 10), m(2, 4.2, 0, 10),         # first inspection
            m(1, 3.5, 90, 11), m(1, 3.5, 90, 11), m(2, 4.2, 90, 11)]     # element 1 dropped, element 2 stable
    out = {r["element_id"]: r for r in trends.analyse(rows)}
    assert out[1]["dropping"] and not out[2]["dropping"]
    # a global average (3.9) would sit above the 3.0 review limit and hide the 17% drop of element 1
    assert abs(out[1]["change"] + 0.1667) < 0.01


def test_trend_can_exclude_simulated():
    rows = [m(1, 2.0, 0, 1, source="SIMULATED")]
    assert trends.analyse(rows, include_simulated=False) == []
    assert trends.analyse(rows)[0]["source"] == "SIMULATED"


def test_vibration_detects_frequency_shift_and_few_false_alarms():
    ref = []
    for s in range(20):
        x, fs = vib.simulate_record("healthy", seed=s, seconds=120)
        ref += [vib.record_features(w, fs) for w in vib.windows(x, fs, 20)]
    model = vib.fit_baseline(ref)

    def rate(state):
        return np.mean([vib.score(model, vib.record_features(vib.simulate_record(state, seed=s, seconds=20)[0], 100))["anomaly"]
                        for s in range(100, 140)])
    assert rate("healthy") <= 0.15
    assert rate("damaged") >= 0.8
    r = vib.score(model, vib.record_features(vib.simulate_record("damaged", seed=7, seconds=20)[0], 100))
    assert r["freq_shift_pct"] < -10


def test_ml_segmenter_model_loads_and_outputs_valid_mask():
    clf = ml.load(config.ML_MODEL_PATH)
    assert clf is not None
    img = np.full((300, 400, 3), 150, np.uint8)
    cv2.line(img, (20, 40), (380, 260), (40, 40, 40), 3)
    prob = ml.predict_proba(img, clf)
    assert prob.shape == (300, 400) and 0 <= prob.min() and prob.max() <= 1
    assert 0.5 <= ml.saved_threshold(config.ML_MODEL_PATH) <= 0.99


@pytest.mark.skipif(not (DEEPCRACK / "test_img").exists(), reason="DeepCrack not downloaded")
def test_ml_beats_hand_written_baseline_on_real_images():
    from computer_vision import detection
    from scripts.datasets_util import pairs, read
    clf, th = ml.load(config.ML_MODEL_PATH), ml.saved_threshold(config.ML_MODEL_PATH)
    scores = {"ml": [], "base": []}
    for ip, mp in pairs(DEEPCRACK, "test")[:12]:
        img, gt = read(ip, mp)
        pm = ml.to_mask(ml.predict_proba(img, clf), th)
        bm = np.zeros(gt.shape, bool)
        for d in detection.detect(img):
            if d["damage_type"] == "crack":
                bm |= d["mask"]
        scores["ml"].append((pm & gt).sum() / max(1, (pm | gt).sum()))
        scores["base"].append((bm & gt).sum() / max(1, (bm | gt).sum()))
    assert np.mean(scores["ml"]) > np.mean(scores["base"]) + 0.1


def test_fusion_explains_each_source_and_discounts_simulated_data():
    for b in fetch(Building):
        result = analyze(b.id)
        f = fuse(result)
        assert 0 <= f["fused_score"] <= 100
        assert {r["source"] for r in f["rows"]} == set(result["by_source"])
        for row in f["rows"]:
            assert row["effective"] <= row["raw"] + 1e-6 and 0 <= row["reliability"] <= 1
            if row["source"] in ("ndt", "sensor") and "محاكاة" in row["quality"]:
                assert row["reliability"] <= 0.3


def test_reasons_still_match_by_source_points():
    for b in fetch(Building):
        r = analyze(b.id)
        assert sum(p for p, _ in r["reasons"]) == sum(p for items in r["by_source"].values() for p, _ in items)
