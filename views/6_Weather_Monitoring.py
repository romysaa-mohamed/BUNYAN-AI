import plotly.graph_objects as go
import requests
import streamlit as st

from authentication.permissions import require
from database.models import WeatherRecord
from database.operations import fetch, log
from ui import theme
from ui.components import chart, pick_building, tiles, title
from weather.weather_api import fetch_weather
from weather.weather_processor import parse, save, summarize

user = require("view")
title("متابعة الطقس", "الأحداث السابقة والتوقعات معروضة منفصلة.")
b = pick_building()

if st.button("تحديث من Open-Meteo", type="primary"):
    try:
        with st.spinner("جارٍ جلب البيانات..."):
            n = save(b.id, parse(fetch_weather(b.latitude, b.longitude)))
        log(user.id, "تحديث الطقس", b.code)
        st.success(f"تم حفظ {n} سجل.")
    except (requests.RequestException, ValueError, KeyError):
        st.error("تعذر الاتصال بخدمة الطقس. تأكد من الإنترنت ثم أعد المحاولة.")

records = fetch(WeatherRecord, WeatherRecord.building_id == b.id, order=WeatherRecord.observed_at)
if not records:
    st.info("لا توجد بيانات طقس. اضغط زر التحديث.")
    st.stop()
if any(r.source == "DEMO" for r in records):
    st.warning("المعروض بيانات طقس تجريبية (DEMO). اضغط التحديث لجلب البيانات الحقيقية.")

current = [r for r in records if r.kind == "current"]
past = [r for r in records if r.kind == "historical"]
future = [r for r in records if r.kind == "forecast"]
now_row = current[-1] if current else (past[-1] if past else None)
if now_row:
    st.subheader("الطقس الحالي" if current else "آخر يوم مسجل")
    tiles([("الحرارة °C", f"{now_row.temp_max:.0f}", theme.AMBER),
           ("الرطوبة %", f"{now_row.humidity or 0:.0f}", theme.CYAN),
           ("المطر مم", f"{now_row.rain_mm or 0:.1f}", theme.BLUE),
           ("الرياح كم/س", f"{now_row.wind_kmh or 0:.0f}", theme.GREEN)])
for note in summarize(records):
    st.info(note)


def series(field, label, color, kind="line"):
    st.subheader(label)
    fig = go.Figure()
    for rows, name, dash, alpha in ((past, "تاريخي", "solid", 1.0), (future, "توقعات", "dot", .45)):
        x, y = [r.observed_at for r in rows], [getattr(r, field) for r in rows]
        if kind == "bar":
            fig.add_bar(x=x, y=y, name=name, marker_color=color, opacity=alpha)
        else:
            fig.add_scatter(x=x, y=y, name=name, line=dict(color=color, width=2, dash=dash))
    chart(fig, height=250, legend=True)


c1, c2 = st.columns(2)
with c1:
    series("temp_max", "درجة الحرارة العظمى °C", theme.AMBER)
    series("rain_mm", "الأمطار (مم)", theme.BLUE, "bar")
with c2:
    series("humidity", "الرطوبة %", theme.CYAN)
    series("wind_kmh", "أقصى سرعة رياح (كم/س)", theme.GREEN)
st.caption("بيانات الطقس وحدها لا تثبت حدوث ضرر.")
