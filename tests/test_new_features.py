import types
from datetime import timedelta

import cv2
import numpy as np

import config
from computer_vision import temporal
from computer_vision.model import yolo_detections
from database.models import Building, EarthquakeEvent, Notification, User, now
from database.operations import add, count, fetch, notify
from database.seed import synthetic_concrete
from earthquakes.monitor import refresh
from scripts.map_metric import average_precision, instances


def _img(seed=5):
    return cv2.imdecode(np.frombuffer(synthetic_concrete(seed, 1, False), np.uint8), 1)


def _shift(img, angle=3, dx=12, dy=-8):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.03)
    M[:, 2] += (dx, dy)
    return cv2.warpAffine(img, M, (w, h), borderValue=(150, 150, 150))


# ---- temporal engine
def test_temporal_detects_new_crack_after_shift_and_lighting():
    before = _img()
    after = before.copy()
    cv2.line(after, (380, 100), (430, 260), 45, 3, cv2.LINE_AA)
    cv2.line(after, (430, 260), (400, 420), 45, 3, cv2.LINE_AA)
    after = cv2.convertScaleAbs(_shift(after), alpha=0.9, beta=12)
    res = temporal.compare(before, after)
    assert res["alignment_ok"] and res["verdict"] == "possible_growth"
    assert res["types"]["crack"]["new_regions"]


def test_temporal_same_element_no_change():
    before = _img()
    assert temporal.compare(before, _shift(before))["verdict"] == "no_visible_change"


def test_temporal_refuses_unrelated_images():
    res = temporal.compare(_img(5), _img(99))
    assert res["verdict"] == "unreliable" and not res["alignment_ok"]


# ---- YOLO masks
def test_yolo_result_gives_masks_when_segmentation():
    box = types.SimpleNamespace(xyxy=[[10, 10, 60, 40]], cls=0, conf=0.8)
    poly = np.array([[10, 10], [60, 10], [60, 40], [10, 40]], float)
    seg = types.SimpleNamespace(boxes=[box], names={0: "crack"}, masks=types.SimpleNamespace(xy=[poly]))
    det = yolo_detections(seg, (100, 100))
    assert det[0]["mask"] is not None and det[0]["mask"].sum() > 800 and det[0]["damage_type"] == "crack"
    boxes_only = types.SimpleNamespace(boxes=[box], names={0: "spalling"}, masks=None)
    assert yolo_detections(boxes_only, (100, 100))[0]["mask"] is None


# ---- mAP
def test_map_perfect_and_empty():
    gt = np.zeros((100, 100), bool)
    gt[20:80, 50:53] = True
    g = instances(gt)
    assert len(g) == 1
    assert average_precision([([(0.9, g[0])], g)], 0.5) == 1.0
    assert average_precision([([], g)], 0.5) == 0.0


def test_map_false_positive_lowers_ap():
    gt = np.zeros((100, 100), bool)
    gt[20:80, 50:53] = True
    g = instances(gt)
    wrong = np.zeros((100, 100), bool)
    wrong[5:15, 5:60] = True
    ap = average_precision([([(0.95, wrong), (0.6, g[0])], g)], 0.5)
    assert 0.4 < ap < 0.6


# ---- earthquake -> engineer inspection notice
def _payload(event_id, mag, lon, lat, age_hours):
    t = int((now() - timedelta(hours=age_hours)).replace(tzinfo=None).timestamp() * 1000)
    return {"features": [{"id": event_id, "properties": {"mag": mag, "time": t, "updated": t, "place": "x"},
                          "geometry": {"coordinates": [lon, lat, 10]}}]}


def test_quake_notifies_engineers_for_nearby_recent_event_only():
    b = add(Building(code="EQ-1", name="مبنى اختبار", address="x", latitude=30.0, longitude=31.2,
                     year_built=1990, floors=5, structural_system="خرساني", is_demo=False))
    engineers = count(User, User.role.in_(["engineer", "admin"]), User.active)
    before = count(Notification)
    # near + recent -> notice; near but old -> none; far -> none
    feeds = [_payload("eq-near", 4.8, 31.3, 30.1, 2), _payload("eq-old", 5.0, 31.3, 30.1, 400),
             _payload("eq-far", 4.8, 36.0, 36.0, 2)]
    for f in feeds:
        new, affected = refresh([b], fetcher=lambda *a, f=f, **k: f, notify_fn=notify)
        if f is feeds[0]:
            assert len(affected) == 1 and "معاينة" in fetch(Notification)[-1].message
        else:
            assert affected == []
    assert count(Notification) - before == engineers
    # the same event again is not re-notified
    assert refresh([b], fetcher=lambda *a, **k: feeds[0], notify_fn=notify)[1] == []


# ---- security
def test_no_hardcoded_demo_password_anywhere():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    for p in root.rglob("*.py"):
        if p.name != "test_new_features.py":
            assert "Bunyan@2026" not in p.read_text(encoding="utf-8"), p
    assert (config.DATA_DIR / "demo_credentials.txt").exists()


def test_ai_core_registry_imports():
    import importlib
    from ai_core import ENGINES
    for mod in ENGINES.values():
        importlib.import_module(mod)


def test_map_thin_prediction_matches_dilated_gt():
    from scripts.map_metric import dilate
    gt = np.zeros((100, 100), bool)
    gt[20:80, 50:53] = True
    g = instances(gt)
    assert average_precision([([(0.9, dilate(gt) > 0)], g)], 0.5) == 1.0


# ---- temporal comparison feeds the inspection priority
def test_saved_comparison_raises_priority_until_rejected():
    from ai_analysis.evidence_analysis import analyze
    from database.models import Image, ImageComparison
    from database.operations import update
    b = add(Building(code="TC-1", name="مبنى مقارنة", address="x", latitude=30.0, longitude=31.2,
                     year_built=2015, floors=4, structural_system="خرساني", is_demo=False))
    uploader = fetch(User)[0].id
    i1 = add(Image(building_id=b.id, uploader_id=uploader, path="a.jpg"))
    i2 = add(Image(building_id=b.id, uploader_id=uploader, path="b.jpg"))
    base = analyze(b.id)["score"]
    c = add(ImageComparison(building_id=b.id, before_image_id=i1.id, after_image_id=i2.id,
                            verdict="possible_growth", new_length_px=120, growth_ratio=0.4, inlier_ratio=0.7))
    pending = analyze(b.id)
    assert pending["score"] - base == 10
    assert any("مقارنة صور" in text for _, text in pending["reasons"])
    update(ImageComparison, c.id, review="confirmed")
    assert analyze(b.id)["score"] - base == 15
    update(ImageComparison, c.id, review="rejected")
    assert analyze(b.id)["score"] == base
    no_change = add(ImageComparison(building_id=b.id, before_image_id=i1.id, after_image_id=i2.id,
                                    verdict="no_visible_change"))
    assert analyze(b.id)["score"] == base


# ---- email to engineers
def test_register_requires_email_for_engineers_and_login_by_email():
    from authentication import auth
    user, err = auth.register("eng_nomail", "No Mail", "abc12345", role="engineer")
    assert user is None and "بريد" in err
    user, err = auth.register("eng_mail", "With Mail", "abc12345", role="engineer", email="Eng.One@Example.com")
    assert err is None and user.email == "eng.one@example.com"
    assert auth.login("eng.one@example.com", "abc12345")[0].id == user.id
    assert auth.login("eng_mail", "abc12345")[0].id == user.id
    assert auth.register("eng_dup", "Dup", "abc12345", role="engineer", email="eng.one@example.com")[0] is None
    assert auth.register("eng_bad", "Bad", "abc12345", role="engineer", email="not-an-email")[0] is None


def test_notify_emails_engineer_dry_run_and_dedupes(monkeypatch):
    from authentication import auth
    from database.models import EmailLog
    for k in ("BUNYAN_SMTP_HOST",):
        monkeypatch.delenv(k, raising=False)
    eng, _ = auth.register("eng_notify", "Notify Eng", "abc12345", role="engineer", email="notify@example.com")
    before = count(EmailLog)
    notify("زلزال M4.8 قرب مبنى تجريبي، انزل عاين.", user_id=eng.id)
    notify("زلزال M4.8 قرب مبنى تجريبي، انزل عاين.", user_id=eng.id)       # same text within 6h: no second mail
    rows = fetch(EmailLog, EmailLog.user_id == eng.id)
    assert count(EmailLog) - before == 1 and rows[0].status == "dry_run" and rows[0].to_address == "notify@example.com"
    assert any((config.DATA_DIR / "outbox").glob("*.eml"))


def test_email_smtp_success_failure_and_header_injection(monkeypatch):
    import smtplib
    from messaging import email_sender
    monkeypatch.setenv("BUNYAN_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("BUNYAN_SMTP_USER", "bot@test")
    monkeypatch.setenv("BUNYAN_SMTP_PASSWORD", "pw")
    sent = []

    class Fake:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, **k): pass
        def login(self, u, p): sent.append(("login", u))
        def send_message(self, m): sent.append(("msg", m["To"], m["Subject"]))

    monkeypatch.setattr(smtplib, "SMTP", Fake)
    assert email_sender.send(None, "a@b.com", "عنوان\r\nBcc: evil@x.com", "نص 1", dedupe=False) == "sent"
    assert sent[-1][1] == "a@b.com" and "\n" not in sent[-1][2] and "Bcc" in sent[-1][2]   # flattened into one line

    class Boom(Fake):
        def login(self, u, p): raise smtplib.SMTPAuthenticationError(535, b"bad")

    monkeypatch.setattr(smtplib, "SMTP", Boom)
    assert email_sender.send(None, "a@b.com", "s", "نص 2", dedupe=False) == "failed"
    assert email_sender.send(None, "bad address", "s", "x") == "invalid"
    # a failed mail must never break notify()
    from database.operations import notify as n
    n("رسالة بعد فشل SMTP", user_id=fetch(User)[0].id)


def test_old_database_gets_email_column(tmp_path):
    from sqlalchemy import create_engine, text, inspect
    import database.db as dbmod
    eng = create_engine(f"sqlite:///{tmp_path}/old.db")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(60))"))
    real = dbmod.engine
    dbmod.engine = eng
    try:
        dbmod._migrate()
    finally:
        dbmod.engine = real
    assert "email" in {c["name"] for c in inspect(eng).get_columns("users")}


# ---- autoencoder vibration detector
def test_autoencoder_flags_damage_more_than_healthy():
    from ai_analysis import vibration as vib, vibration_ae as vae
    ref = []
    for i in range(20):
        x, fs = vib.simulate_record("healthy", seed=i, seconds=120)
        ref += [vib.record_features(w, fs) for w in vib.windows(x, fs, 20)]
    m = vae.fit(ref)
    rate = {}
    for state in ("healthy", "damaged"):
        flags = [vae.score(m, vib.record_features(*vib.simulate_record(state, seed=900 + j, seconds=20)))["anomaly"]
                 for j in range(30)]
        rate[state] = sum(flags) / len(flags)
    assert rate["damaged"] >= 0.8 and rate["healthy"] <= 0.25
    assert m["n_held_out"] >= 5
