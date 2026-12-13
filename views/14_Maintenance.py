from datetime import date

import streamlit as st

from ai_analysis.evidence_analysis import save_analysis
from authentication.permissions import can, require
from computer_vision.service import store_image
from database.models import Image, Inspection, MaintenanceRecord, StructuralElement
from database.operations import add, fetch, get, image_file, log
from ui import theme
from ui.components import card, pick_building, title

user = require("view")
title("متابعة الصيانة", "ماذا أُصلح، ومتى، وهل أعقبه فحص؟")
b = pick_building()
elements = {e.id: f"{e.element_type} - دور {e.floor}"
            for e in fetch(StructuralElement, StructuralElement.building_id == b.id)}
inspections = {i.id: i for i in fetch(Inspection, Inspection.building_id == b.id)}

if can(user, "maintain"):
    with st.expander("تسجيل أعمال صيانة"):
        with st.form("maintenance", clear_on_submit=True):
            c1, c2 = st.columns(2)
            kind = c1.text_input("نوع الصيانة")
            done = c2.date_input("التاريخ", date.today(), max_value=date.today())
            element = c1.selectbox("العنصر", [None, *elements],
                                   format_func=lambda i: elements.get(i, "غير محدد"))
            ref = c2.selectbox("مرجع الفحص", [None, *inspections], format_func=lambda i:
                               "بدون" if i is None else f"#{i} - {inspections[i].inspection_date}")
            responsible = st.text_input("المسؤول عن التنفيذ")
            text = st.text_area("الوصف")
            before = c1.file_uploader("صورة قبل", type=["jpg", "jpeg", "png"])
            after = c2.file_uploader("صورة بعد", type=["jpg", "jpeg", "png"])
            submitted = st.form_submit_button("حفظ", type="primary")
        if submitted:
            if not kind.strip():
                st.error("اكتب نوع الصيانة.")
            else:
                ids, errors = [], []
                for file, label in ((before, "قبل الصيانة"), (after, "بعد الصيانة")):
                    image_id = None
                    if file:
                        row, _, error = store_image(file.getvalue(), b.id, user.id, analyze=False,
                                                    element_id=element, location=label)
                        if error:
                            errors.append(f"{label}: {error}")
                        else:
                            image_id = row.id
                    ids.append(image_id)
                if errors:
                    st.error(" ".join(errors))
                else:
                    add(MaintenanceRecord(
                        building_id=b.id, element_id=element, inspection_id=ref,
                        maintenance_type=kind.strip(), description=text.strip(), done_on=done,
                        responsible=responsible.strip(), before_image_id=ids[0],
                        after_image_id=ids[1]))
                    save_analysis(b.id)
                    log(user.id, "صيانة", b.code)
                    st.success("تم التسجيل.")

records = fetch(MaintenanceRecord, MaintenanceRecord.building_id == b.id,
                order=MaintenanceRecord.done_on.desc())
if not records:
    st.info("لا توجد أعمال صيانة مسجلة.")
for m in records:
    followed = any(i.inspection_date >= m.done_on for i in inspections.values())
    card(f"#{m.id} {m.maintenance_type} — {m.done_on}",
         f"{m.description} | {elements.get(m.element_id, '')} | {m.responsible} | "
         + ("تبعها فحص" if followed else "لم يتبعها فحص بعد"),
         theme.GREEN if followed else theme.AMBER)
    cols = st.columns(2)
    for col, image_id, label in ((cols[0], m.before_image_id, "قبل"), (cols[1], m.after_image_id, "بعد")):
        image = get(Image, image_id)
        if image:
            col.image(image_file(image.path), caption=label, width="stretch")
