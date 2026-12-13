from collections import defaultdict

import plotly.graph_objects as go
import streamlit as st

import config
from ai_analysis import trends
from ai_analysis.evidence_analysis import collect
from authentication.permissions import require
from ui import theme
from ui.components import chart, html, pick_building, table, title

user = require("view")
title("التوأم الرقمي للمبنى", "نموذج ثلاثي الأبعاد تخطيطي: كل عنصر ملون بحالة أدلته المسجلة.")
b = pick_building()
ev = collect(b.id)
usable = [m for m in ev["measurements"] if b.is_demo or m.data_source != "SIMULATED"]
by_element = defaultdict(list)
for t in trends.analyse(usable):
    by_element[t["element_id"]].append(t)
images_of = defaultdict(list)
for i in ev["images"]:
    images_of[i.element_id].append(i)
dets_of = defaultdict(list)
for d, img in ev["detections"]:
    if d.review != "rejected":
        dets_of[img.element_id].append(d)
reports_floor = defaultdict(list)
for r in ev["reports"]:
    if r.status != "closed":
        reports_floor[r.floor].append(r)

STATUS = {"red": ("يحتاج مراجعة", theme.RED), "amber": ("متابعة", theme.AMBER),
          "green": ("لا مؤشرات ظاهرة (ليس دليل أمان)", theme.GREEN), "grey": ("لا توجد بيانات", "#6B7A99")}


def status_of(el):
    ts = by_element.get(el.id, [])
    ds = dets_of.get(el.id, [])
    if any(t["below_limit"] or t["dropping"] for t in ts) or any(d.review == "confirmed" for d in ds) \
            or any(r.urgent for r in reports_floor.get(el.floor, [])):
        return "red"
    if ds or reports_floor.get(el.floor):
        return "amber"
    return "green" if ts or images_of.get(el.id) else "grey"


W, D, H = 14.0, 10.0, 3.2
fig = go.Figure()
floors = max(b.floors, 1)
for f in range(floors):
    z0, z1 = f * H, (f + 1) * H
    xs, ys = [0, W, W, 0, 0], [0, 0, D, D, 0]
    for z in (z0, z1):
        fig.add_trace(go.Scatter3d(x=xs, y=ys, z=[z] * 5, mode="lines", line=dict(color="#5B6B8C", width=3),
                                   hoverinfo="skip", showlegend=False))
    for x, y in zip(xs[:4], ys[:4]):
        fig.add_trace(go.Scatter3d(x=[x, x], y=[y, y], z=[z0, z1], mode="lines", line=dict(color="#5B6B8C", width=2),
                                   hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Mesh3d(x=[0, W, W, 0], y=[0, 0, D, D], z=[z1] * 4, i=[0, 0], j=[1, 2], k=[2, 3],
                            color="#3B82F6", opacity=0.06, hoverinfo="skip", showlegend=False))
    if reports_floor.get(f):
        fig.add_trace(go.Scatter3d(x=[W + 1.2], y=[D / 2], z=[z0 + H / 2], mode="markers+text",
                                   marker=dict(size=7, color=theme.AMBER, symbol="diamond"), text=[f"{len(reports_floor[f])} بلاغ"],
                                   textposition="middle right", hoverinfo="skip", showlegend=False))

rows = []
for el in ev["elements"]:
    s = status_of(el)
    # schematic position: deterministic from element id (the real position is not surveyed)
    px, py = 1.2 + (el.id * 5.3) % (W - 2.4), 1.2 + (el.id * 3.7) % (D - 2.4)
    pz = max(el.floor, 0) * H + H * 0.5
    ts = by_element.get(el.id, [])
    hover = (f"<b>{el.element_type}</b> — طابق {el.floor}<br>{el.location}<br>الحالة: {STATUS[s][0]}<br>"
             f"صور: {len(images_of.get(el.id, []))} · مؤشرات تلف: {len(dets_of.get(el.id, []))}<br>"
             + "<br>".join(f"{config.METRIC_LABELS.get(t['metric'], t['metric'])}: {t['latest']:.2f}"
                           + (f" ({t['change'] * 100:+.0f}%)" if t["change"] is not None else "") for t in ts))
    fig.add_trace(go.Scatter3d(x=[px], y=[py], z=[pz], mode="markers", name=STATUS[s][0], legendgroup=s,
                               marker=dict(size=9, color=STATUS[s][1], line=dict(color="white", width=1)),
                               hovertemplate=hover + "<extra></extra>"))
    rows.append({"العنصر": f"{el.element_type} #{el.id}", "الطابق": el.floor, "الحالة": STATUS[s][0],
                 "صور": len(images_of.get(el.id, [])), "مؤشرات": len(dets_of.get(el.id, [])),
                 "قياسات متتبعة": len(ts)})
seen = set()
for tr in fig.data:
    if tr.legendgroup:
        tr.showlegend = tr.legendgroup not in seen
        seen.add(tr.legendgroup)
fig.update_layout(height=620, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h"),
                  scene=dict(aspectmode="data", xaxis_visible=False, yaxis_visible=False,
                             zaxis=dict(title="الارتفاع (م)"), camera=dict(eye=dict(x=1.6, y=-1.6, z=0.9))))
chart(fig)
st.caption("المواضع تخطيطية (ليست مقاسة ولا من نموذج BIM). اللون يلخص الأدلة المسجلة لكل عنصر ولا يعني حكمًا بسلامته. "
           "قياسات المحاكاة لا تُلوّن عناصر المباني الحقيقية.")
if rows:
    table(rows)
else:
    st.info("لا توجد عناصر إنشائية مسجلة لهذا المبنى. أضفها من صفحة إدارة المباني.")
