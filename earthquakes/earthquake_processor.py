"""Parse events, measure distances and decide which buildings need follow-up."""
import math
from datetime import datetime, timezone

from sqlalchemy import select

import config
from database.db import session_scope
from database.models import EarthquakeEvent


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def _time(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).replace(tzinfo=None) if ms else None


def parse(payload):
    events = []
    for feature in payload.get("features", []):
        props, coords = feature["properties"], feature["geometry"]["coordinates"]
        if props.get("mag") is None or props.get("time") is None:
            continue
        events.append({"event_id": feature["id"], "magnitude": props["mag"],
                       "longitude": coords[0], "latitude": coords[1],
                       "depth_km": coords[2] if len(coords) > 2 else None,
                       "event_time": _time(props["time"]), "place": (props.get("place") or "")[:200],
                       "updated_at": _time(props.get("updated")), "source": "USGS"})
    return events


def save(events):
    """Upsert by event id. Returns the newly seen events."""
    new = []
    with session_scope() as s:
        for e in events:
            row = s.scalar(select(EarthquakeEvent).where(EarthquakeEvent.event_id == e["event_id"]))
            if row:
                for key, value in e.items():
                    setattr(row, key, value)
            else:
                row = EarthquakeEvent(**e)
                s.add(row)
                new.append(row)
    return new


def needs_follow_up(magnitude, distance_km):
    """A screening rule for collecting evidence. It never means damage occurred."""
    return any(magnitude >= m and distance_km <= d for m, d in config.QUAKE_RULES)


def relevant_events(building, events):
    """[(event, distance_km)] that meet the follow-up rule, newest first."""
    out = []
    for e in events:
        d = haversine_km(building.latitude, building.longitude, e.latitude, e.longitude)
        if needs_follow_up(e.magnitude, d):
            out.append((e, d))
    return sorted(out, key=lambda x: x[0].event_time, reverse=True)
