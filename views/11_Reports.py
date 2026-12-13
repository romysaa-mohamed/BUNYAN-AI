import streamlit as st

from authentication.permissions import require
from database.models import Inspection, Report, User
from database.operations import add, fetch, log, notify
from reports.report_generator import build_pdf
from ui.components import pick_building, table, title

user = require("export")
title("التقارير", "تقرير PDF عربي من 16 قسمًا، لمبنى كامل أو لعملية فحص.")
b = pick_building()
inspections = {i.id: i for i in fetch(Inspection, Inspection.building_id == b.id)}
chosen = st.selectbox("نطاق التقرير", [None, *inspections], format_func=lambda i:
                      "المبنى بالكامل" if i is None else f"فحص #{i} - {inspections[i].inspection_date}")

if st.button("إنشاء التقرير", type="primary"):
    with st.spinner("جارٍ إنشاء التقرير..."):
        pdf = build_pdf(b.id, chosen)
    add(Report(building_id=b.id, inspection_id=chosen, created_by=user.id))
    log(user.id, "إصدار تقرير", b.code)
    notify(f"صدر تقرير جديد لمبنى {b.name}.", user_id=user.id)
    st.session_state["pdf"] = (b.id, chosen, pdf)

saved = st.session_state.get("pdf")
if saved and saved[:2] == (b.id, chosen):
    st.download_button("تحميل PDF", saved[2], f"BUNYAN_{b.code}.pdf", "application/pdf")

st.subheader("التقارير الصادرة")
names = {u.id: u.full_name for u in fetch(User)}
table([{"#": r.id, "التاريخ": f"{r.created_at:%Y-%m-%d %H:%M}", "الفحص": str(r.inspection_id or "المبنى كله"),
        "أصدره": names.get(r.created_by)}
       for r in fetch(Report, Report.building_id == b.id, order=Report.id.desc())])
