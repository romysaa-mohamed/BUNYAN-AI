from earthquakes.earthquake_processor import haversine_km, needs_follow_up, parse, save

PAYLOAD = {"features": [{"id": "us1", "properties": {"mag": 4.6, "time": 1_760_000_000_000,
                         "updated": 1_760_000_100_000, "place": "test"},
                         "geometry": {"coordinates": [31.2, 30.0, 10]}},
                        {"id": "us2", "properties": {"mag": None, "time": 1},
                         "geometry": {"coordinates": [0, 0, 0]}}]}


def test_distance_cairo_alexandria():
    assert 170 < haversine_km(30.0444, 31.2357, 31.2001, 29.9187) < 190


def test_rules():
    assert needs_follow_up(4.6, 250) and not needs_follow_up(4.6, 350)
    assert not needs_follow_up(2.5, 5)


def test_parse_and_upsert():
    events = parse(PAYLOAD)
    assert [e["event_id"] for e in events] == ["us1"]
    assert len(save(events)) == 1 and len(save(events)) == 0
