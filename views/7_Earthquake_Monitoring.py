from datetime import date, timedelta

import requests
import streamlit as st

import config
from authentication.permissions import require
from database.models import Building, EarthquakeEvent
from database.operations import fetch, log
from earthquakes.earthquake_processor import haversine_km, needs_follow_up
from earthquakes.monitor import refresh
from ui import theme
from ui.components import card, table, title
from ui.maps import draw_map

user = require("view")
title("متابعة الزلازل", "الحدث لا يعني ضررًا. يعني فقط أن جمع أدلة جديدة قد يكون مطلوبًا.")
buildings = fetch(Building)
if not buildings:
    st.info("أضف مبنى أولًا.")
    st.stop()

c1, c2, c3 = st.columns(3)
days = c1.selectbox("الفترة", [30, 90, 365], 1, format_func=lambda d: f"آخر {d} يوم")
min_mag = c2.number_input("أقل قوة", 1.0, 8.0, 2.5, 0.5)
radius = c3.number_input("نطاق البحث (كم)", 50, 2000, 600, 50)

if st.button("تحديث من USGS", type="primary"):
    try:
        with st.spinner("جارٍ جلب الأحداث..."):
            new, affected = refresh(buildings, days, min_mag, radius)
        log(user.id, "تحديث الزلازل", f"{len(new)} new")
        st.success(f"أحداث جديدة: {len(new)}. إشعارات معاينة للمهندسين: {len(affected)}.")
    except (requests.RequestException, ValueError, KeyError):
        st.error("تعذر الاتصال بخدمة USGS. تأكد من الإنترنت ثم أعد المحاولة.")

since = date.today() - timedelta(days=days)
events = [e for e in fetch(EarthquakeEvent, order=EarthquakeEvent.event_time.desc())
          if e.event_time.date() >= since and e.magnitude >= min_mag]
if any(e.source == "DEMO" for e in events):
    st.warning("القائمة تتضمن حدثًا تجريبيًا (DEMO) وليس حدثًا وقع فعلًا.")
draw_map(buildings, events=events, key="quake_map")

follow = []
for e in events:
    for b in buildings:
        d = haversine_km(b.latitude, b.longitude, e.latitude, e.longitude)
        if needs_follow_up(e.magnitude, d):
            follow.append((e, b, d))
st.subheader("مبانٍ يُقترح متابعتها")
for e, b, d in follow[:12]:
    card(b.name, f"M{e.magnitude:.1f} على بعد {d:.0f} كم يوم {e.event_time:%Y-%m-%d}. "
         "المطلوب: صور حديثة ومراجعة البلاغات بعد الحدث.", theme.AMBER)
if not follow:
    st.info("لا توجد أحداث تنطبق عليها قاعدة المتابعة في هذه الفترة.")
st.caption("قاعدة المتابعة: " + "، ".join(f"M≥{m} خلال {d} كم" for m, d in config.QUAKE_RULES))

st.subheader("سجل الأحداث")
table([{"Event ID": e.event_id, "القوة": e.magnitude, "العمق كم": e.depth_km,
        "الوقت (UTC)": f"{e.event_time:%Y-%m-%d %H:%M}", "المكان": e.place, "Lat": e.latitude,
        "Lon": e.longitude, "المصدر": e.source,
        "آخر تحديث": f"{e.updated_at:%Y-%m-%d}" if e.updated_at else "-"} for e in events])
with st.expander("الفرق بين الخطر والحدث وقابلية التضرر"):
    st.markdown("- **Seismic Hazard**: الخطر الزلزالي طويل المدى للمنطقة (لا يحسبه التطبيق).\n"
                "- **Earthquake Event**: حدث وقع بالفعل، وهو المعروض هنا.\n"
                "- **Building Vulnerability**: قابلية المبنى للتضرر، وتحتاج دراسة هندسية.")
