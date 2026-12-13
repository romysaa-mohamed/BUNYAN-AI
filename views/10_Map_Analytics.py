from collections import Counter

import plotly.graph_objects as go
import streamlit as st

import config
from ai_analysis.evidence_analysis import analyze
from authentication.permissions import require
from database.models import (AIDetectionResult, Building, EarthquakeEvent, Inspection,
                             ResidentReport)
from database.operations import fetch
from ui import theme
from ui.components import bar, chart, title
from ui.maps import draw_map

require("view")
title("الخريطة والتحليلات")
buildings = fetch(Building)
if not buildings:
    st.info("لا توجد مبانٍ بعد.")
    st.stop()
results = {b.id: analyze(b.id) for b in buildings}
reports = fetch(ResidentReport)
inspections = fetch(Inspection)

c1, c2 = st.columns([2, 1])
shown = c1.multiselect("الأولوية", list(config.PRIORITIES), list(config.PRIORITIES),
                       format_func=config.PRIORITIES.get)
with_events = c2.checkbox("عرض الزلازل", True)
info = {}
for b in buildings:
    open_reports = sum(r.building_id == b.id and r.status != "closed" for r in reports)
    n = sum(i.building_id == b.id for i in inspections)
    info[b.id] = f"بلاغات مفتوحة: {open_reports} | فحوص: {n}"
draw_map([b for b in buildings if results[b.id]["priority"] in shown],
         priorities={i: r["priority"] for i, r in results.items()}, info=info,
         events=fetch(EarthquakeEvent) if with_events else [], key="main_map", height=470)

a, b_ = st.columns(2, gap="large")
with a:
    st.subheader("الفحوص بمرور الوقت")
    months = Counter(f"{i.inspection_date:%Y-%m}" for i in inspections)
    bar(sorted(months), [months[m] for m in sorted(months)])
    st.subheader("البلاغات حسب النوع")
    kinds = Counter(r.report_type for r in reports)
    bar(list(kinds), list(kinds.values()), theme.AMBER)
with b_:
    st.subheader("أنواع التلف المسجلة")
    damage = Counter(config.DAMAGE_CLASSES[d.damage_type]
                     for d in fetch(AIDetectionResult) if d.review != "rejected")
    bar(list(damage), list(damage.values()), theme.RED)
    st.subheader("توزيع أولويات المعاينة")
    keys = list(config.PRIORITIES)
    fig = go.Figure(go.Pie(labels=[config.PRIORITIES[k] for k in keys], hole=.65, sort=False,
                           values=[sum(r["priority"] == k for r in results.values()) for k in keys],
                           marker=dict(colors=[theme.PRIORITY_COLOR[k] for k in keys],
                                       line=dict(color=theme.INK, width=3))))
    chart(fig, height=280, legend=True)
st.caption("التغيرات الجوية التفصيلية في صفحة الطقس، وسجل الأحداث في صفحة الزلازل.")
