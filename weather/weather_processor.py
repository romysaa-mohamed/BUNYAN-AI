"""Turn Open-Meteo JSON into records, keeping current/historical/forecast apart."""
from datetime import datetime

from sqlalchemy import delete

from database.db import session_scope
from database.models import WeatherRecord

STORM_CODES = {95, 96, 99}


def parse(payload):
    rows = []
    cur = payload.get("current") or {}
    today = cur.get("time", "")[:10]
    if cur:
        rows.append({"kind": "current", "observed_at": datetime.fromisoformat(cur["time"]),
                     "temp_max": cur.get("temperature_2m"), "temp_min": cur.get("temperature_2m"),
                     "humidity": cur.get("relative_humidity_2m"), "rain_mm": cur.get("precipitation"),
                     "wind_kmh": cur.get("wind_speed_10m"),
                     "storm": cur.get("weather_code") in STORM_CODES})
    daily = payload.get("daily") or {}
    for i, day in enumerate(daily.get("time", [])):
        def value(key):
            series = daily.get(key) or []
            return series[i] if i < len(series) else None
        # today and later are not finished events, so they stay "forecast"
        rows.append({"kind": "historical" if today and day < today else "forecast",
                     "observed_at": datetime.fromisoformat(day),
                     "temp_max": value("temperature_2m_max"), "temp_min": value("temperature_2m_min"),
                     "humidity": value("relative_humidity_2m_mean"),
                     "rain_mm": value("precipitation_sum"), "wind_kmh": value("wind_speed_10m_max"),
                     "storm": value("weather_code") in STORM_CODES})
    return rows


def save(building_id, rows, source="Open-Meteo"):
    """Replace stale current/forecast rows and upsert history."""
    with session_scope() as s:
        W = WeatherRecord
        s.execute(delete(W).where(W.building_id == building_id, W.kind != "historical"))
        dates = [r["observed_at"] for r in rows if r["kind"] == "historical"]
        s.execute(delete(W).where(W.building_id == building_id, W.observed_at.in_(dates)))
        s.add_all([W(building_id=building_id, source=source, **r) for r in rows])
    return len(rows)


def summarize(records):
    """Plain observations over past records only (never the forecast)."""
    past = [r for r in records if r.kind == "historical"]
    notes = []
    rain = sum(r.rain_mm or 0 for r in past)
    if rain >= 30:
        notes.append(f"أمطار متراكمة {rain:.0f} مم: تابع التسرب والرطوبة.")
    humid = [r.humidity for r in past if r.humidity is not None]
    if humid and sum(humid) / len(humid) >= 70:
        notes.append("رطوبة مرتفعة في المتوسط: تابع مؤشرات التآكل.")
    swings = [r.temp_max - r.temp_min for r in past
              if r.temp_max is not None and r.temp_min is not None]
    if swings and max(swings) >= 15:
        notes.append("فروق حرارة يومية كبيرة: تابع شروخ التمدد والانكماش.")
    if any(r.storm for r in past):
        notes.append("سُجلت عواصف خلال الفترة.")
    return notes
