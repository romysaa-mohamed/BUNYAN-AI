import streamlit as st

import config
import plotly.graph_objects as go

from ai_analysis import trends
from ai_analysis.evidence_analysis import analyze, save_analysis
from ai_analysis.fusion import fuse
from ai_analysis.prioritization import HIGH, MEDIUM
from authentication.permissions import require
from database.models import AIPrioritization
from database.operations import fetch, log
from ui import theme
from ui.components import (card, chart, escape, html, meter, pick_building, priority_badge, table, tiles,
                           title)

user = require("view")
title("محرك تحليل الأدلة", "لا توجد صناديق سوداء: كل نقطة لها سبب معلن.")
b = pick_building()
if st.button("إعادة التحليل وحفظ النتيجة", type="primary"):
    save_analysis(b.id)
    log(user.id, "تحليل أدلة", b.code)
    st.toast("تم حفظ التحليل.")

r = analyze(b.id)
color = theme.PRIORITY_COLOR[r["priority"]]
html(f'<div class="card accent" style="--c:{color}">{priority_badge(r["priority"])}'
     f'<div style="font-size:3rem;font-weight:900;color:{color}">{r["score"]}'
     '<span style="font-size:1rem;color:#93A3B3"> من 100</span></div></div>')
meter(r["score"], color)
ev = r["evidence"]
st.write("")
tiles([("صور", len(ev["images"]), theme.CYAN), ("مؤشرات تلف", len(ev["detections"]), theme.RED),
       ("قياسات", len(ev["measurements"]), theme.BLUE), ("بلاغات", len(ev["reports"]), theme.AMBER),
       ("فحوص", len(ev["inspections"]), theme.GREEN)])

left, right = st.columns([1.3, 1], gap="large")
with left:
    st.subheader("أسباب النتيجة")
    for points, text in r["reasons"]:
        html(f'<div class="reason"><i>+{points}</i><span>{escape(text)}</span></div>')
    if not r["reasons"]:
        st.info("لا توجد مؤشرات تستدعي التصعيد. هذا ليس حكمًا بالأمان.")
    for note in r["notes"]:
        st.caption(note)
    if r["conflicts"]:
        st.subheader("تعارضات تحتاج انتباه")
        for c in r["conflicts"]:
            st.warning(c)
with right:
    st.subheader(f"اكتمال الأدلة {r['completeness']}%")
    meter(r["completeness"])
    st.write("")
    for label, ok, hint in r["checks"]:
        card(label, "متوفر" if ok else hint, theme.GREEN if ok else theme.AMBER)

st.subheader("دمج المصادر وتفسير النتيجة (Explainable AI)")
fz = fuse(r)
c1, c2, c3 = st.columns(3)
c1.metric("درجة الدمج", fz["fused_score"], help="النقاط بعد ضرب كل مصدر في موثوقيته + مكافأة التعاضد")
c2.metric("أولوية الدمج", config.PRIORITIES[fz["fused_priority"]])
c3.metric("اتفاق مع محرك القواعد", "نعم" if fz["agrees_with_rules"] else "لا — راجع الأسباب")
if fz["rows"]:
    fig = go.Figure()
    fig.add_bar(y=[x["label"] for x in fz["rows"]], x=[x["raw"] for x in fz["rows"]], orientation="h",
                name="نقاط خام", marker_color=theme.BLUE)
    fig.add_bar(y=[x["label"] for x in fz["rows"]], x=[x["effective"] for x in fz["rows"]], orientation="h",
                name="بعد الموثوقية", marker_color=theme.CYAN)
    fig.update_layout(barmode="group", height=60 + 70 * len(fz["rows"]), yaxis=dict(autorange="reversed"))
    chart(fig, legend=True)
    table([{"المصدر": x["label"], "نقاط خام": x["raw"], "الموثوقية": x["reliability"],
            "المساهمة الفعلية": x["effective"], "جودة الدليل": x["quality"]} for x in fz["rows"]])
if fz["bonus_reason"]:
    st.info(f"{fz['bonus_reason']} (+{fz['bonus']})")
st.caption(fz["note"])

tr = trends.analyse([m for m in ev["measurements"] if b.is_demo or m.data_source != "SIMULATED"])
if tr:
    st.subheader("اتجاه القياسات لكل عنصر (الأحدث مقابل السابق)")
    names = {e.id: f"{e.element_type} (طابق {e.floor})" for e in ev["elements"]}
    table([{"العنصر": names.get(x["element_id"], "المبنى ككل"), "القياس": config.METRIC_LABELS.get(x["metric"], x["metric"]),
            "الأحدث": round(x["latest"], 2), "السابق": "—" if x["previous"] is None else round(x["previous"], 2),
            "التغير": "—" if x["change"] is None else f"{x['change'] * 100:+.0f}%",
            "ملاحظة": "تحت حد المراجعة" if x["below_limit"] else "انخفاض ملحوظ" if x["dropping"] else ""} for x in tr])

st.subheader("تاريخ التحليلات")
table([{"التاريخ": f"{h.created_at:%Y-%m-%d %H:%M}", "الأولوية": config.PRIORITIES[h.priority], "الدرجة": h.score,
        "اكتمال الأدلة %": h.completeness}
       for h in fetch(AIPrioritization, AIPrioritization.building_id == b.id,
                      order=AIPrioritization.id.desc(), limit=15)])
st.caption(f"التصنيف: عالية من {HIGH} نقطة أو عند علامة خطر، متوسطة من {MEDIUM}. "
           "التصنيف أولوية مراجعة وليس حكمًا على سلامة المبنى.")
