import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
from ai_analysis.evidence_analysis import save_analysis
from authentication.permissions import can, require
from database.models import Inspection, Measurement
from database.operations import fetch, log
from device_integration.data_import import parse_csv
from device_integration.simulator import save_readings, simulate
from ui import theme
from ui.components import chart, pick_building, simulated_banner, table, title

user = require("view")
title("أجهزة الفحص غير الإتلافي", "محاكاة، أو استيراد قراءات ميدانية من ملف CSV.")
b = pick_building()
inspections = {i.id: i for i in fetch(Inspection, Inspection.building_id == b.id)}

if can(user, "inspect"):
    if not inspections:
        st.info("أنشئ فحصًا أولًا لربط القراءات به.")
    else:
        chosen = st.selectbox("الفحص", list(inspections),
                              format_func=lambda i: f"#{i} - {inspections[i].inspection_date}")
        sim_tab, csv_tab = st.tabs(["محاكاة", "استيراد CSV"])
        with sim_tab:
            simulated_banner()
            with st.form("sim"):
                c1, c2, c3 = st.columns(3)
                device = c1.selectbox("الجهاز", list(config.DEVICES))
                profile = c2.selectbox("سيناريو المحاكاة", ["سليم", "متوسط", "متدهور"])
                n = c3.number_input("عدد القراءات", 1, 30, 5)
                if st.form_submit_button("توليد القراءات", type="primary"):
                    save_readings(inspections[chosen], device, simulate(device, profile, int(n)))
                    save_analysis(b.id)
                    log(user.id, "محاكاة قياسات", f"{b.code} {device}")
                    st.success("تم حفظ القراءات بعلامة SIMULATED.")
        with csv_tab:
            st.caption("الأعمدة: device_type,value — مثال: UPV,3.8")
            st.download_button("تحميل قالب CSV", "device_type,value\nUPV,3.8\nRebound Hammer,32\n",
                               "ndt_template.csv", "text/csv")
            file = st.file_uploader("ملف القراءات", type="csv")
            if file and st.button("استيراد", type="primary"):
                groups, errors = parse_csv(file)
                total = sum(save_readings(inspections[chosen], d, r, "IMPORTED")
                            for d, r in groups.items())
                for e in errors[:10]:
                    st.warning(e)
                if total:
                    save_analysis(b.id)
                    log(user.id, "استيراد قياسات", f"{b.code} {total}")
                    st.success(f"تم استيراد {total} قراءة.")

rows = fetch(Measurement, Measurement.building_id == b.id, order=Measurement.id)
if not rows:
    st.info("لا توجد قراءات لهذا المبنى.")
    st.stop()
if any(r.data_source == "SIMULATED" for r in rows):
    simulated_banner()
df = pd.DataFrame([{"metric": r.metric, "value": r.value, "unit": r.unit, "source": r.data_source,
                    "inspection": r.inspection_id, "time": r.timestamp} for r in rows])
columns = st.columns(min(3, df.metric.nunique()))
for index, (metric, group) in enumerate(df.groupby("metric")):
    with columns[index % len(columns)]:
        st.subheader(f"{config.METRIC_LABELS[metric]} ({group.unit.iloc[0]})")
        fig = go.Figure(go.Box(y=group.value, boxpoints="all", name="", marker_color=theme.CYAN))
        limit = config.NDT_REVIEW_BELOW.get(metric)
        if limit:
            fig.add_hline(y=limit, line_dash="dash", line_color=theme.AMBER,
                          annotation_text="حد المراجعة", annotation_position="top left")
        chart(fig, height=280)
table(df.rename(columns={"metric": "المقياس", "value": "القيمة", "unit": "الوحدة",
                         "source": "Data Source", "inspection": "الفحص",
                         "time": "Timestamp"}).to_dict("records"))
st.caption("حدود المراجعة قيم استرشادية. Rebound Hammer لا يقيس مقاومة الخرسانة مباشرة، "
           "وتفسير القراءات مسؤولية المهندس.")
