from datetime import date

import streamlit as st

import config
from ai_analysis.evidence_analysis import save_analysis
from authentication.permissions import can, require
from database.models import Inspection, StructuralElement, User, now
from database.operations import add, fetch, log, notify, update
from ui.components import pick_building, table, title

user = require("view")
title("إدارة الفحوص", "أنشئ فحصًا، سجّل ملاحظاتك، ثم اعتمد تقييمك بنفسك.")
b = pick_building()
names = {u.id: u.full_name for u in fetch(User)}
elements = {e.id: f"{e.element_type} - دور {e.floor} - {e.location}"
            for e in fetch(StructuralElement, StructuralElement.building_id == b.id)}

if can(user, "inspect"):
    with st.expander("فحص جديد", expanded=False):
        with st.form("new_inspection", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            day = c1.date_input("تاريخ الفحص", date.today(), max_value=date.today())
            kind = c2.selectbox("نوع الفحص", config.INSPECTION_TYPES)
            element_type = c3.selectbox("العنصر الإنشائي", config.ELEMENT_TYPES)
            floor = c1.number_input("رقم الدور (0 = الأرضي)", -3, b.floors, 0)
            location = c2.text_input("وصف مكان العنصر")
            notes = st.text_area("ملاحظات المهندس")
            if st.form_submit_button("إنشاء الفحص", type="primary"):
                element = add(StructuralElement(building_id=b.id, element_type=element_type,
                                                floor=int(floor), location=location.strip()))
                row = add(Inspection(building_id=b.id, element_id=element.id, inspector_id=user.id,
                                     inspection_date=day, inspection_type=kind, notes=notes.strip()))
                save_analysis(b.id)
                log(user.id, "فحص جديد", f"{b.code} #{row.id}")
                st.rerun()

inspections = fetch(Inspection, Inspection.building_id == b.id,
                    order=Inspection.inspection_date.desc())
table([{"Inspection ID": i.id, "التاريخ": str(i.inspection_date), "النوع": i.inspection_type,
        "المفتش": names.get(i.inspector_id), "العنصر": elements.get(i.element_id, "-"),
        "الحالة": "معتمد" if i.status == "approved" else "لم يكتمل",
        "التقييم": config.SEVERITIES.get(i.severity, "-")} for i in inspections])

mine = [i for i in inspections if i.status == "open" and i.inspector_id == user.id]
if can(user, "assess") and mine:
    st.subheader("اعتماد تقييمي الهندسي")
    by_id = {i.id: i for i in mine}
    chosen = st.selectbox("الفحص", list(by_id),
                          format_func=lambda i: f"#{i} - {by_id[i].inspection_date}")
    with st.form("approve"):
        severity = st.selectbox("خلاصة الحالة المرصودة", list(config.SEVERITIES), index=None,
                                format_func=config.SEVERITIES.get, placeholder="اختر...")
        text = st.text_area("التقييم الهندسي", by_id[chosen].assessment)
        confirm = st.checkbox("أقر بأنني نفذت هذا الفحص وهذا تقييمي الهندسي.")
        if st.form_submit_button("اعتماد التقييم", type="primary"):
            if not (severity and text.strip() and confirm):
                st.error("اختر الخلاصة واكتب التقييم ووافق على الإقرار.")
            else:
                update(Inspection, chosen, severity=severity, assessment=text.strip(),
                       status="approved", approved_at=now())
                save_analysis(b.id)
                log(user.id, "اعتماد تقييم", f"{b.code} #{chosen}")
                notify(f"تم اعتماد تقييم هندسي لمبنى {b.name}.", roles=("admin",))
                st.rerun()
