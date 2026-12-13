"""Poll USGS and notify engineers when a quake near a registered building needs an inspection.

    python -m scripts.poll_earthquakes             # once (put it in cron every 5-10 minutes)
    python -m scripts.poll_earthquakes --every 300 # keep running, poll every 300 seconds
Real buildings only: demo buildings are skipped unless --include-demo is given.
"""
import argparse
import time

import requests

from database.db import init_db
from database.models import Building
from database.operations import fetch
from earthquakes.monitor import refresh


def once(include_demo):
    buildings = [b for b in fetch(Building) if include_demo or not b.is_demo]
    if not buildings:
        print("no buildings to monitor")
        return
    try:
        new, affected = refresh(buildings, days=3)
    except (requests.RequestException, ValueError, KeyError) as exc:
        print(f"USGS unreachable: {exc}")
        return
    print(f"new events: {len(new)}, inspection notices: {len(affected)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=int, default=0)
    ap.add_argument("--include-demo", action="store_true")
    a = ap.parse_args()
    init_db()
    while True:
        once(a.include_demo)
        if not a.every:
            break
        time.sleep(a.every)
