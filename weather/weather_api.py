"""Open-Meteo client (https://open-meteo.com/)."""
import requests

URL = "https://api.open-meteo.com/v1/forecast"
DAILY = ("weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,"
         "wind_speed_10m_max,relative_humidity_2m_mean")
CURRENT = "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m"


def fetch_weather(lat, lon, past_days=30, forecast_days=7):
    response = requests.get(URL, timeout=15, params={
        "latitude": lat, "longitude": lon, "daily": DAILY, "current": CURRENT,
        "past_days": past_days, "forecast_days": forecast_days, "timezone": "UTC"})
    response.raise_for_status()
    return response.json()
