import os

import streamlit as st

import config
from ai_analysis.evidence_analysis import analyze
from authentication.permissions import require
from database.models import Report
from database.operations import fetch, image_file
from earthquakes.earthquake_processor import relevant_events
from ui import theme
from ui.components import (card, escape, html, meter, pick_building, priority_badge, title,
                           tower_svg)

user = require("view")
title("السجل الرقمي للمبنى", "كل ما حدث للمبنى على خط زمني واحد.")
b = pick_building()
r = analyze(b.id)
ev = r["evidence"]

left, right = st.columns([1, 1.1], gap="large")
with left:
    marks = {}
    for rep in ev["reports"]:
        if rep.status != "closed":
            color, n = marks.get(rep.floor, (theme.AMBER, 0))
            marks[rep.floor] = (theme.RED if rep.urgent else color, n + 1)
    html(tower_svg(b.floors, marks, height=420))
    st.caption("الأدوار الملونة بها بلاغات مفتوحة. الأحمر يعني بلاغًا يصف علامة خطر.")
with right:
    html(f'<h3>{escape(b.name)}</h3>{priority_badge(r["priority"])}')
    card("العنوان", b.address or "غير مسجل")
    card("البناء", f"{b.building_type}، {b.floors} أدوار، {b.structural_system}، "
         f"سنة {b.year_built or 'غير معروفة'}")
    card("الموقع", f"{b.latitude:.5f}, {b.longitude:.5f}")
    st.write(f"اكتمال الأدلة {r['completeness']}%")
    meter(r["completeness"])

events = []
for i in ev["inspections"]:
    events.append((i.inspection_date, "فحص", f"{i.inspection_type}: "
                   f"{config.SEVERITIES.get(i.severity, 'لم يعتمد')}. {i.notes}", theme.GREEN))
for rep in ev["reports"]:
    events.append((rep.created_at.date(), "بلاغ", f"{rep.report_type}: {rep.description}",
                   theme.RED if rep.urgent else theme.AMBER))
for m in ev["maintenance"]:
    events.append((m.done_on, "صيانة", f"{m.maintenance_type}: {m.description}", theme.BLUE))
for img in ev["images"]:
    n = sum(d.image_id == img.id for d, _ in ev["detections"])
    events.append((img.taken_at.date(), "صورة", f"{img.location} — مؤشرات: {n}", theme.CYAN))
for e, d in relevant_events(b, ev["earthquakes"]):
    events.append((e.event_time.date(), "زلزال", f"M{e.magnitude} على بعد {d:.0f} كم ({e.source})",
                   theme.AMBER))
for rep in fetch(Report, Report.building_id == b.id):
    events.append((rep.created_at.date(), "تقرير", f"تقرير PDF رقم {rep.id}", theme.MUTED))

timeline_tab, gallery_tab = st.tabs(["الخط الزمني", "معرض الصور"])
with timeline_tab:
    kinds = sorted({e[1] for e in events})
    chosen = st.multiselect("تصفية", kinds, kinds)
    for day, kind, text, color in sorted(events, key=lambda e: e[0], reverse=True):
        if kind in chosen:
            card(f"{kind} — {day}", text, color)
    if not events:
        st.info("لا يوجد تاريخ مسجل بعد.")
with gallery_tab:
    cols = st.columns(3)
    shown = [i for i in ev["images"] if os.path.exists(image_file(i.path))]
    for k, img in enumerate(reversed(shown[-12:])):
        cols[k % 3].image(image_file(img.annotated_path or img.path),
                          caption=f"{img.taken_at:%Y-%m-%d} {img.location}", width="stretch")
    if not shown:
        st.info("لا توجد صور.")
