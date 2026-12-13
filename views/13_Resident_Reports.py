import os

import streamlit as st

import config
from ai_analysis.evidence_analysis import save_analysis, similar_reports
from authentication.permissions import can, current_user, require
from computer_vision.service import store_image
from database.models import Building, Image, ResidentReport, User
from database.operations import add, fetch, get, image_file, log, notify, update
from ui import theme
from ui.components import badge, card, pick_building, title

user = current_user()
if not (can(user, "report") or can(user, "review_reports")):
    require("report")
reviewer = can(user, "review_reports")
title("بلاغات السكان" if reviewer else "بلاغاتي",
      "مراجعة وربط بسجل المبنى." if reviewer else "أبلغ عن مشكلة وتابع حالتها.")
st.error(config.SAFETY_TEXT, icon=":material/emergency:")
STATUS_COLOR = {"new": theme.AMBER, "review": theme.CYAN, "scheduled": theme.BLUE, "closed": theme.GREEN}


def new_report():
    b = pick_building(key="report_building")
    with st.form("report", clear_on_submit=True):
        c1, c2 = st.columns(2)
        kind = c1.selectbox("نوع المشكلة", config.REPORT_TYPES)
        floor = c2.number_input("الدور (0 = الأرضي)", -3, b.floors, 0)
        location = st.text_input("مكان المشكلة داخل المبنى", placeholder="مثال: العمود بجوار السلم")
        text = st.text_area("وصف المشكلة", max_chars=1500)
        file = st.file_uploader("صورة (اختياري)", type=["jpg", "jpeg", "png"])
        if not st.form_submit_button("إرسال البلاغ", type="primary"):
            return
    if len(text.strip()) < 10:
        st.error("اكتب وصفًا أوضح (10 حروف على الأقل).")
        return
    image_id = None
    if file:
        image, _, error = store_image(file.getvalue(), b.id, user.id, location=location.strip())
        if error:
            st.error(error)
            return
        image_id = image.id
    urgent = kind == "حديد تسليح ظاهر" or any(w in text for w in config.URGENT_WORDS)
    row = add(ResidentReport(building_id=b.id, reporter_id=user.id, report_type=kind,
                             description=text.strip(), floor=int(floor), location=location.strip(),
                             image_id=image_id, urgent=urgent))
    save_analysis(b.id)
    log(user.id, "بلاغ جديد", f"{b.code} #{row.id}")
    notify(f"{'بلاغ عاجل' if urgent else 'بلاغ جديد'} #{row.id}: {kind} - {b.name}")
    st.success(f"تم إرسال البلاغ رقم {row.id}.")
    if urgent:
        st.error("البلاغ يصف علامة قد تكون خطيرة. " + config.SAFETY_TEXT)


def show(reports):
    buildings = {x.id: x.name for x in fetch(Building)}
    names = {u.id: u.full_name for u in fetch(User)}
    everything = fetch(ResidentReport)
    if not reports:
        st.info("لا توجد بلاغات.")
    for r in reports:
        extra = badge(config.REPORT_STATUS[r.status], STATUS_COLOR[r.status])
        if r.urgent:
            extra += " " + badge("عاجل", theme.RED)
        by = f" — {names.get(r.reporter_id)}" if reviewer else ""
        card(f"#{r.id} {r.report_type} — {buildings.get(r.building_id)}",
             f"{r.description} | دور {r.floor} {r.location} | {r.created_at:%Y-%m-%d}{by}",
             theme.RED if r.urgent else STATUS_COLOR[r.status], extra)
        if r.engineer_reply:
            st.info(f"رد المهندس: {r.engineer_reply}")
        image = get(Image, r.image_id)
        if image and os.path.exists(image_file(image.path)):
            with st.expander("الصورة المرفقة"):
                st.image(image_file(image.annotated_path if reviewer and image.annotated_path
                                    else image.path), width=480)
        if reviewer:
            similar = similar_reports(r, everything)
            if similar:
                st.caption("بلاغات مشابهة: " + "، ".join(f"#{s.id}" for s in similar))
            with st.expander(f"تحديث البلاغ #{r.id}"):
                with st.form(f"update{r.id}"):
                    status = st.selectbox("الحالة", list(config.REPORT_STATUS),
                                          list(config.REPORT_STATUS).index(r.status),
                                          format_func=config.REPORT_STATUS.get)
                    reply = st.text_area("رد يظهر للساكن", r.engineer_reply)
                    visit = st.date_input("موعد المعاينة (عند تحديد موعد)", value=None)
                    if st.form_submit_button("حفظ"):
                        update(ResidentReport, r.id, status=status, engineer_reply=reply.strip())
                        save_analysis(r.building_id)
                        message = f"تحديث بلاغك #{r.id}: {config.REPORT_STATUS[status]}"
                        if status == "scheduled" and visit:
                            message += f" - موعد المعاينة {visit}"
                        notify(message, user_id=r.reporter_id)
                        log(user.id, "تحديث بلاغ", f"#{r.id} {status}")
                        st.rerun()


if reviewer:
    names_tabs = ["المراجعة", "بلاغ جديد"] if can(user, "report") else ["المراجعة"]
    tabs = st.tabs(names_tabs)
    with tabs[0]:
        wanted = st.multiselect("الحالة", list(config.REPORT_STATUS), ["new", "review", "scheduled"],
                                format_func=config.REPORT_STATUS.get)
        rows = fetch(ResidentReport, ResidentReport.status.in_(wanted),
                     order=ResidentReport.created_at.desc())
        show(sorted(rows, key=lambda r: not r.urgent))
    if len(tabs) > 1:
        with tabs[1]:
            new_report()
else:
    new_tab, mine_tab = st.tabs(["بلاغ جديد", "متابعة بلاغاتي"])
    with new_tab:
        new_report()
    with mine_tab:
        show(fetch(ResidentReport, ResidentReport.reporter_id == user.id,
                   order=ResidentReport.created_at.desc()))
