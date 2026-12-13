"""USGS Earthquake Catalog client (https://earthquake.usgs.gov/fdsnws/event/1/)."""
import requests

URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"


def fetch_events(lat, lon, radius_km=600, start=None, min_magnitude=2.5):
    params = {"format": "geojson", "latitude": lat, "longitude": lon,
              "maxradiuskm": radius_km, "minmagnitude": min_magnitude,
              "orderby": "time", "limit": 500}
    if start:
        params["starttime"] = start.isoformat()
    response = requests.get(URL, params=params, timeout=20)
    response.raise_for_status()
    return response.json()
