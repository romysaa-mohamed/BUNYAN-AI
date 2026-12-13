"""Per-element NDT trends: compare the latest inspection with the previous one for the SAME element and metric.

Averaging every reading of a metric across the whole record can hide a real change over time
(e.g. a column that dropped from 4.2 to 3.4 km/s next to healthy columns). Here every
(element, metric) series is analysed on its own.
"""
from __future__ import annotations
from collections import defaultdict
from statistics import mean

import config


def series(measurements, include_simulated=True):
    """{(element_id, metric): [(timestamp, mean_value, inspection_id, source), ...]} sorted by time.
    Readings of one inspection are averaged (an inspection is one observation)."""
    groups = defaultdict(list)
    for m in measurements:
        if not include_simulated and m.data_source == "SIMULATED":
            continue
        groups[(m.element_id, m.metric, m.inspection_id)].append(m)
    out = defaultdict(list)
    for (eid, metric, iid), rows in groups.items():
        sources = {r.data_source for r in rows}
        out[(eid, metric)].append((max(r.timestamp for r in rows), mean(r.value for r in rows), iid,
                                   "SIMULATED" if "SIMULATED" in sources else sorted(sources)[0]))
    return {k: sorted(v, key=lambda t: (t[0], t[2] or 0)) for k, v in out.items()}


def analyse(measurements, include_simulated=True):
    """One record per (element, metric): latest, previous, relative change, flags."""
    result = []
    for (eid, metric), pts in series(measurements, include_simulated).items():
        latest = pts[-1]
        prev = pts[-2] if len(pts) > 1 else None
        change = (latest[1] - prev[1]) / prev[1] if prev and prev[1] else None
        limit = config.NDT_REVIEW_BELOW.get(metric)
        drop = config.NDT_TREND_DROP.get(metric)
        result.append({"element_id": eid, "metric": metric, "latest": latest[1], "previous": prev[1] if prev else None,
                       "n_inspections": len(pts), "change": change, "source": latest[3],
                       "below_limit": bool(limit is not None and latest[1] < limit),
                       "dropping": bool(change is not None and drop is not None and change <= -drop),
                       "limit": limit})
    return sorted(result, key=lambda r: (r["element_id"] is None, r["element_id"] or 0, r["metric"]))
