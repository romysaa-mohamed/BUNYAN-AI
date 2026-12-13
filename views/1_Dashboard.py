from datetime import date, timedelta
from html import escape

import streamlit as st

import config
from ai_analysis.evidence_analysis import analyze
from authentication.permissions import require
from database.models import (AuditLog, Building, EarthquakeEvent, Inspection, ResidentReport, User,
                             WeatherRecord)
from database.operations import count, fetch
from ui import theme
from ui.components import (card, html, priority_badge, tiles, title, tower_svg)

user = require("view")
title("لوحة التحكم", "ملخص حالة البيانات المسجلة، مرتبًا بما يحتاج انتباهك أولًا.")

buildings = fetch(Building, order=Building.code)
results = {b.id: analyze(b.id) for b in buildings}
ranked = sorted(buildings, key=lambda b: (results[b.id]["priority"] == "high",
                                          results[b.id]["score"]), reverse=True)
need_review = sum(r["priority"] != "routine" for r in results.values())
tiles([("إجمالي المباني", len(buildings), theme.BLUE),
       ("فحوص منفذة", count(Inspection, Inspection.status == "approved"), theme.CYAN),
       ("فحوص لم تكتمل", count(Inspection, Inspection.status == "open"), theme.CYAN),
       ("بلاغات جديدة", count(ResidentReport, ResidentReport.status == "new"), theme.AMBER),
       ("مبانٍ تحتاج مراجعة", need_review, theme.RED)])

if not buildings:
    st.info("ابدأ بإضافة أول مبنى من صفحة إدارة المباني.")
    st.stop()

def panel(rows):
    html('<div class="panel">' + "".join(rows) + "</div>")


left, right = st.columns([1.7, 1], gap="large")
with left:
    st.subheader("قائمة أولويات المعاينة")
    rows = []
    for b in ranked[:6]:
        r = results[b.id]
        color = theme.PRIORITY_COLOR[r["priority"]]
        why = r["reasons"][0][1] if r["reasons"] else "لا توجد مؤشرات تستدعي التصعيد حاليًا."
        rows.append(
            f'<div class="row"><div class="main"><b>{escape(b.name)}</b> {priority_badge(r["priority"])}'
            f'<small>{escape(b.address)}</small><small>{escape(why)}</small></div>'
            f'<div class="score"><b>{int(r["score"])} / 100</b><div class="meter" style="--c:{color}">'
            f'<div style="width:{int(r["score"])}%"></div></div></div></div>')
    panel(rows)
with right:
    st.subheader("توزيع الأولويات")
    groups = [(label, theme.PRIORITY_COLOR[k], sum(r["priority"] == k for r in results.values()))
              for k, label in (("high", "عالية"), ("medium", "متوسطة"), ("routine", "دورية"))]
    panel(['<div class="split">' + "".join(
        f'<div style="flex:{n};background:{c}"></div>' for _, c, n in groups if n) + '</div>'
        '<div class="legend">' + "".join(
        f'<span><i style="background:{c}"></i>{l}: <b>{n}</b></span>' for l, c, n in groups) + "</div>"])
    top = ranked[0]
    st.subheader("المبنى الأعلى أولوية")
    marks = {}
    for rep in results[top.id]["evidence"]["reports"]:
        if rep.status != "closed":
            color, n = marks.get(rep.floor, (theme.AMBER, 0))
            marks[rep.floor] = (theme.RED if rep.urgent else color, n + 1)
    html(tower_svg(top.floors, marks, height=280))
    st.caption(f"{top.name}: الأرقام تمثل البلاغات المفتوحة في كل دور.")

a, b_, c = st.columns(3, gap="large")
with a:
    st.subheader("آخر الأحداث الزلزالية")
    events = fetch(EarthquakeEvent, order=EarthquakeEvent.event_time.desc(), limit=4)
    for e in events:
        card(f"M{e.magnitude:.1f}", f"{e.place} — {e.event_time:%Y-%m-%d} ({e.source})", theme.CYAN)
    if not events:
        st.info("لا توجد أحداث مسجلة. حدّث من صفحة الزلازل.")
with b_:
    st.subheader("ملخص الطقس")
    since = date.today() - timedelta(days=7)
    for bld in ranked[:4]:
        rows = [w for w in fetch(WeatherRecord, WeatherRecord.building_id == bld.id,
                                 WeatherRecord.kind == "historical") if w.observed_at.date() >= since]
        if rows:
            hum = sum(w.humidity or 0 for w in rows) / len(rows)
            card(bld.name, f"آخر 7 أيام: أقصى حرارة {max(w.temp_max or 0 for w in rows):.0f}°، "
                 f"رطوبة {hum:.0f}%، مطر {sum(w.rain_mm or 0 for w in rows):.0f} مم ({rows[0].source})")
with c:
    st.subheader("آخر الأنشطة")
    names = {u.id: u.full_name for u in fetch(User)}
    for entry in fetch(AuditLog, order=AuditLog.id.desc(), limit=6):
        card(entry.action, f"{names.get(entry.user_id, 'النظام')} — {entry.created_at:%m-%d %H:%M}")
st.caption(config.DISCLAIMER)
