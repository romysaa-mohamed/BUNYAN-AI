"""Demo data so the app is explorable on first run. Everything is marked demo."""
import os
import random
import secrets
from datetime import date, timedelta

import cv2
import numpy as np

import config
from ai_analysis.evidence_analysis import save_analysis
from authentication.auth import hash_password
from computer_vision.service import store_image
from database.db import init_db
from database.models import (Building, Inspection, MaintenanceRecord, Notification, ResidentReport,
                             StructuralElement, User, now)
from database.operations import add, count, fetch, update
from device_integration.simulator import save_readings, simulate
from earthquakes.earthquake_processor import save as save_quakes
from weather.weather_processor import save as save_weather

CREDENTIALS_FILE = "demo_credentials.txt"   # written under the data folder; never shown in the UI
DEMO_USERS = [("admin", "مدير المنصة", "admin"), ("engineer", "م. سارة عبد الرحمن", "engineer"),
              ("resident", "أحمد محمود", "resident")]


def synthetic_concrete(seed, cracks=1, spall=False):
    """A generated concrete texture with drawn defects (not a real photo)."""
    rng = np.random.default_rng(seed)
    h, w = 600, 800
    noise = cv2.GaussianBlur(rng.normal(0, 14, (h, w)).astype(np.float32), (0, 0), 1.2)
    blotch = cv2.GaussianBlur(rng.normal(0, 255, (h, w)).astype(np.float32), (0, 0), 45)
    img = np.clip(156 + noise + blotch * 1.5, 0, 255).astype(np.uint8)
    if spall:
        angles = np.linspace(0, 2 * np.pi, 18, endpoint=False)
        pts = np.array([[560 + (95 + rng.integers(-25, 25)) * np.cos(a),
                         390 + (75 + rng.integers(-20, 20)) * np.sin(a)] for a in angles], np.int32)
        mask = np.zeros((h, w), np.uint8)
        cv2.fillPoly(mask, [pts], 1)
        rough = np.clip(92 + rng.normal(0, 30, (h, w)), 0, 255).astype(np.uint8)
        img[mask == 1] = rough[mask == 1]
    for c in range(cracks):
        x, y = 90 + 240 * c + int(rng.integers(0, 80)), 20
        while y < h - 40:
            nx, ny = x + int(rng.integers(-24, 30)), y + int(rng.integers(18, 38))
            cv2.line(img, (x, y), (nx, ny), 45, int(rng.integers(2, 5)), cv2.LINE_AA)
            x, y = nx, ny
    return cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))[1].tobytes()


def _weather_rows(seed):
    rng = random.Random(seed)
    today = now().replace(hour=0, minute=0, second=0, microsecond=0)
    rows = []
    for offset in range(-30, 7):
        high = 22 + rng.uniform(-3, 5)
        rows.append({"kind": "historical" if offset < 0 else "forecast",
                     "observed_at": today + timedelta(days=offset), "temp_max": round(high, 1),
                     "temp_min": round(high - rng.uniform(7, 11), 1),
                     "humidity": round(rng.uniform(45, 78)),
                     "rain_mm": round(max(0, rng.gauss(-2, 4)), 1),
                     "wind_kmh": round(rng.uniform(8, 32)), "storm": False})
    return rows


def seed():
    """Idempotent: does nothing if any user exists."""
    init_db()
    if count(User):
        return False
    passwords = {u: os.getenv("BUNYAN_DEMO_PASSWORD") or secrets.token_urlsafe(9) + "a1"
                 for u, _, _ in DEMO_USERS}
    users = {role: add(User(username=u, full_name=n, role=role,
                            password_hash=hash_password(passwords[u])))
             for u, n, role in DEMO_USERS}
    creds = config.DATA_DIR / CREDENTIALS_FILE
    creds.write_text("\n".join(f"{u}: {p}" for u, p in passwords.items()) + "\n")
    try:
        creds.chmod(0o600)
    except OSError:
        pass
    eng, resident = users["engineer"], users["resident"]
    specs = [
        ("BLD-001", "عمارة النيل (تجريبي)", "شبرا، القاهرة", 30.0810, 31.2450, 1968, 7, "هيكل خرساني"),
        ("BLD-002", "برج الياسمين (تجريبي)", "مدينة نصر، القاهرة", 30.0566, 31.3300, 2004, 12, "هيكل خرساني"),
        ("BLD-003", "عمارة الكورنيش (تجريبي)", "الأنفوشي، الإسكندرية", 31.2085, 29.8820, 1952, 5, "حوائط حاملة"),
        ("BLD-004", "مجمع الواحة (تجريبي)", "6 أكتوبر، الجيزة", 29.9720, 30.9430, 2017, 6, "هيكل خرساني"),
        ("BLD-005", "مبنى المدرسة القديمة (تجريبي)", "الفيوم", 29.3090, 30.8420, None, 3, "غير معروف"),
    ]
    buildings = [add(Building(code=c, name=n, address=a, latitude=la, longitude=lo, year_built=y,
                              floors=f, structural_system=s, is_demo=True))
                 for c, n, a, la, lo, y, f, s in specs]
    for k, b in enumerate(buildings):
        save_weather(b.id, _weather_rows(k), source="DEMO")

    # (building, days ago, profile, severity or None, floor, element, cracks, spall)
    plan = [(0, 40, "متدهور", "moderate", 0, "عمود", 2, True),
            (1, 90, "سليم", "none", 3, "كمرة", 0, False),
            (2, 500, "متوسط", "minor", 2, "جدار", 1, False),
            (3, 60, "سليم", "none", 1, "بلاطة", 0, False),
            (0, 420, "متوسط", "minor", 4, "كمرة", 1, False)]
    for k, (bi, ago, profile, severity, floor, kind, cracks, spall) in enumerate(plan):
        b = buildings[bi]
        element = add(StructuralElement(building_id=b.id, element_type=kind, floor=floor,
                                        location="الواجهة الداخلية"))
        day = date.today() - timedelta(days=ago)
        inspection = add(Inspection(
            building_id=b.id, element_id=element.id, inspector_id=eng.id, inspection_date=day,
            inspection_type="دورية", notes="معاينة تجريبية للعنصر.", severity=severity,
            assessment="تقييم تجريبي لأغراض العرض.", status="approved", approved_at=now()))
        for device in ("Rebound Hammer", "UPV", "Rebar Cover Meter"):
            save_readings(inspection, device, simulate(device, profile, seed=k * 10 + len(device)))
        store_image(synthetic_concrete(k + 3, cracks, spall), b.id, eng.id, element_id=element.id,
                    inspection_id=inspection.id, location="صورة مولدة صناعيًا")

    for bi, kind, text, floor, ago, urgent in [
            (0, "شرخ جديد", "شرخ رأسي في العمود بجوار المدخل وبيزيد", 0, 6, False),
            (0, "تقشر خرسانة", "حديد ظاهر في سقف الجراج مع تقشر الخرسانة", 0, 2, True),
            (2, "تسرب مياه", "رشح مياه في حائط السلم بالدور الثاني", 2, 15, False)]:
        add(ResidentReport(building_id=buildings[bi].id, reporter_id=resident.id, report_type=kind,
                           description=text, floor=floor, urgent=urgent,
                           created_at=now() - timedelta(days=ago)))
    add(MaintenanceRecord(building_id=buildings[2].id, maintenance_type="ترميم محارة",
                          description="إعادة محارة ودهان واجهة السلم",
                          done_on=date.today() - timedelta(days=120), responsible="مقاول محلي"))
    save_quakes([{"event_id": "demo-eq-1", "magnitude": 4.8, "latitude": 31.9, "longitude": 29.5,
                  "depth_km": 18.0, "event_time": now() - timedelta(days=12),
                  "place": "حدث تجريبي شمال الإسكندرية", "source": "DEMO", "updated_at": now()}])
    for b in buildings:
        save_analysis(b.id)
    for n in fetch(Notification):
        update(Notification, n.id, is_read=False)
    return True


if __name__ == "__main__":
    print("seeded" if seed() else "already seeded")
