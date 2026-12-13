from database.models import WeatherRecord
from database.operations import count
from weather.weather_processor import parse, save

PAYLOAD = {
    "current": {"time": "2026-05-10T12:00", "temperature_2m": 30, "relative_humidity_2m": 40,
                "precipitation": 0, "weather_code": 0, "wind_speed_10m": 12},
    "daily": {"time": ["2026-05-09", "2026-05-10", "2026-05-11"],
              "temperature_2m_max": [31, 32, 33], "temperature_2m_min": [20, 21, 22],
              "precipitation_sum": [1, 0, 0], "wind_speed_10m_max": [10, 11, 12],
              "relative_humidity_2m_mean": [50, 51, 52], "weather_code": [95, 0, 0]},
}


def test_forecast_is_never_history():
    rows = parse(PAYLOAD)
    kinds = {r["observed_at"].date().isoformat(): r["kind"] for r in rows if r["kind"] != "current"}
    assert kinds == {"2026-05-09": "historical", "2026-05-10": "forecast", "2026-05-11": "forecast"}
    assert next(r for r in rows if r["kind"] == "historical")["storm"]


def test_save_twice_does_not_duplicate():
    save(1, parse(PAYLOAD))
    first = count(WeatherRecord, WeatherRecord.building_id == 1)
    save(1, parse(PAYLOAD))
    assert count(WeatherRecord, WeatherRecord.building_id == 1) == first
