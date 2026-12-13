"""Fetch quakes, find buildings near them and tell the engineers to go and inspect.

Used by the Earthquake page (button) and by scripts/poll_earthquakes.py (cron / always-on).
The notification is a request to INSPECT. It is not an evacuation order and does not say damage occurred.
"""
from datetime import timedelta

import config
from ai_analysis.evidence_analysis import save_analysis
from database.models import now
from database.operations import notify
from earthquakes.earthquake_api import fetch_events
from earthquakes.earthquake_processor import haversine_km, needs_follow_up, parse, save


def inspection_message(building, event, distance_km):
    return (f"زلزال M{event.magnitude:.1f} على بعد {distance_km:.0f} كم من {building.name} "
            f"({event.event_time:%Y-%m-%d %H:%M} UTC). يُرجى النزول لمعاينة المبنى وتسجيل فحص من نوع «بعد زلزال».")


def refresh(buildings, days=30, min_magnitude=2.5, radius_km=600, fetcher=fetch_events, notify_fn=notify):
    """Returns (new_events, affected) where affected = [(building, event, distance_km)] that were notified."""
    start = (now() - timedelta(days=days)).date()
    events = {}
    for lat, lon in {(round(b.latitude, 1), round(b.longitude, 1)) for b in buildings}:
        for e in parse(fetcher(lat, lon, radius_km, start, min_magnitude)):
            events[e["event_id"]] = e
    new = save(list(events.values()))
    recent_after = now() - timedelta(hours=config.QUAKE_NOTIFY_WITHIN_HOURS)
    affected = []
    for b in buildings:
        for e in new:
            d = haversine_km(b.latitude, b.longitude, e.latitude, e.longitude)
            if e.event_time >= recent_after and needs_follow_up(e.magnitude, d):
                affected.append((b, e, d))
    for b in {a[0].id: a[0] for a in affected}.values():
        save_analysis(b.id)
    for b, e, d in affected:
        notify_fn(inspection_message(b, e, d))
    return new, affected
