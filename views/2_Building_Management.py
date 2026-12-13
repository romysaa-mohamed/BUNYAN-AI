import streamlit as st

from ai_analysis.evidence_analysis import save_analysis
from authentication.permissions import require
from database.models import Building, StructuralElement
from database.operations import add, count, fetch, log, update
from ui.components import pick_building, table, title

user = require("buildings")
title("إدارة المباني", "كل مبنى جديد يحصل على سجل رقمي خاص به.")

TYPES = ["سكني", "تجاري", "إداري", "تعليمي", "صحي", "صناعي", "مختلط"]
SYSTEMS = ["غير معروف", "هيكل خرساني", "حوائط حاملة", "هيكل معدني", "مختلط"]


def building_form(key, b=None):
    with st.form(key, clear_on_submit=b is None):
        c1, c2, c3 = st.columns(3)
        code = c1.text_input("Building ID", b.code if b else f"BLD-{count(Building) + 1:03d}")
        name = c2.text_input("اسم المبنى", b.name if b else "")
        address = c3.text_input("العنوان", b.address if b else "")
        lat = c1.number_input("Latitude", -90.0, 90.0, b.latitude if b else None, format="%.6f")
        lon = c2.number_input("Longitude", -180.0, 180.0, b.longitude if b else None, format="%.6f")
        year = c3.number_input("سنة الإنشاء (اختياري)", 1800, 2100, b.year_built if b else None, step=1)
        floors = c1.number_input("عدد الأدوار", 1, 200, b.floors if b else 4)
        kind = c2.selectbox("نوع المبنى", TYPES, TYPES.index(b.building_type) if b else 0)
        system = c3.selectbox("النظام الإنشائي", SYSTEMS, SYSTEMS.index(b.structural_system) if b else 0)
        units = c1.number_input("عدد الوحدات (اختياري)", 0, 5000, b.units if b else None, step=1)
        notes = st.text_area("معلومات إضافية", b.notes if b else "")
        if not st.form_submit_button("حفظ المبنى", type="primary"):
            return
    if not code.strip() or not name.strip() or lat is None or lon is None:
        st.error("الكود والاسم والإحداثيات مطلوبة.")
        return
    clash = fetch(Building, Building.code == code.strip())
    if clash and (b is None or clash[0].id != b.id):
        st.error("Building ID مستخدم بالفعل.")
        return
    values = dict(code=code.strip(), name=name.strip(), address=address.strip(), latitude=lat,
                  longitude=lon, year_built=int(year) if year else None, floors=int(floors),
                  building_type=kind, structural_system=system,
                  units=int(units) if units is not None else None, notes=notes.strip())
    saved = update(Building, b.id, **values) if b else add(Building(**values))
    save_analysis(saved.id)
    log(user.id, "تحديث مبنى" if b else "إضافة مبنى", saved.code)
    st.session_state["building_id"] = saved.id
    st.success(f"تم حفظ {saved.name}.")


list_tab, new_tab, edit_tab = st.tabs(["المباني المسجلة", "إضافة مبنى", "تعديل وعناصر إنشائية"])
with new_tab:
    building_form("new_building")
with list_tab:
    table([{"الكود": b.code, "الاسم": b.name, "العنوان": b.address, "الأدوار": b.floors,
            "سنة الإنشاء": str(b.year_built or "-"), "النظام": b.structural_system,
            "تجريبي": "نعم" if b.is_demo else "لا"}
           for b in fetch(Building, order=Building.code)])
with edit_tab:
    b = pick_building()
    building_form(f"edit_{b.id}", b)
    st.subheader("العناصر الإنشائية")
    table([{"#": e.id, "النوع": e.element_type, "الدور": e.floor, "الموقع": e.location}
           for e in fetch(StructuralElement, StructuralElement.building_id == b.id)])
    st.caption("تضاف العناصر أيضًا تلقائيًا عند إنشاء فحص جديد.")
