import os

import cv2
import streamlit as st

import config
from ai_analysis.evidence_analysis import save_analysis
from authentication.permissions import can, require
from computer_vision.model import backend_name
from computer_vision import temporal
from computer_vision.service import store_image
from database.models import AIDetectionResult, Image, ImageComparison, Inspection, StructuralElement
from database.operations import add, fetch, image_file, log, notify, update
from ui import theme
from ui.components import card, pick_building, title

user = require("view")
title("تحليل الصور", "مؤشرات التلف الظاهر، تنتظر دائمًا مراجعة المهندس.")
st.caption(f"محرك التحليل الحالي: {backend_name()}")
if "opencv-baseline" in backend_name():
    st.info("المحرك الحالي خوارزمية OpenCV أساسية وليست نموذجًا مدربًا: قد تلتقط ظلالًا أو فواصل "
            "على أنها شروخ، وقد تفوتها شروخ دقيقة. راجع requirements-models.txt وفولدر models.")
if "YOLO" in backend_name():
    st.caption("كشف أنواع التلف غير الشروخ تجريبي (مربعات تقريبية) ويحتاج مراجعة المهندس.")
b = pick_building()

if can(user, "analyze"):
    inspections = {i.id: i for i in fetch(Inspection, Inspection.building_id == b.id)}
    with st.form("upload", clear_on_submit=True):
        file = st.file_uploader("صورة العنصر الإنشائي", type=["jpg", "jpeg", "png"])
        c1, c2 = st.columns(2)
        inspection_id = c1.selectbox(
            "مرتبطة بفحص", [None, *inspections],
            format_func=lambda i: "بدون" if i is None else f"#{i} - {inspections[i].inspection_date}")
        location = c2.text_input("مكان الصورة داخل المبنى")
        painted = st.checkbox("السطح مدهون أو مرمم حديثًا")
        submitted = st.form_submit_button("تحليل الصورة", type="primary")
    if submitted:
        if not file:
            st.error("اختر صورة أولًا.")
        else:
            element = inspections[inspection_id].element_id if inspection_id else None
            row, found, error = store_image(file.getvalue(), b.id, user.id, painted=painted,
                                            inspection_id=inspection_id, element_id=element,
                                            location=location.strip())
            if error:
                st.error(error)
            else:
                save_analysis(b.id)
                log(user.id, "تحليل صورة", f"{b.code} img#{row.id}")
                notify(f"نتائج تحليل صورة جديدة لمبنى {b.name}: {len(found)} مؤشر.")
                st.success(f"اكتمل التحليل: {len(found)} مؤشر." if found else
                           "لم يُكتشف مؤشر. هذا لا يعني أن العنصر خالٍ من العيوب.")

images = fetch(Image, Image.building_id == b.id, order=Image.id.desc(), limit=8)
if not images:
    st.info("لا توجد صور لهذا المبنى بعد.")
REVIEW = {"pending": ("لم يراجع", theme.MUTED), "confirmed": ("مؤكد", theme.RED),
          "rejected": ("مرفوض", theme.GREEN)}
for img in images:
    st.divider()
    left, right = st.columns([1.5, 1], gap="large")
    with left:
        name = img.annotated_path or img.path
        if os.path.exists(image_file(name)):
            if img.annotated_path and st.checkbox("عرض الأصلية", key=f"orig{img.id}"):
                name = img.path
            st.image(image_file(name), width="stretch")
        else:
            st.warning("ملف الصورة غير موجود.")
    with right:
        card(f"صورة #{img.id}", f"{img.location or 'بدون مكان محدد'} — {img.taken_at:%Y-%m-%d} — "
             f"جودة {img.quality_score:.0f}/100")
        if img.quality_issues:
            st.warning(img.quality_issues)
        for n, d in enumerate(fetch(AIDetectionResult, AIDetectionResult.image_id == img.id,
                                    order=AIDetectionResult.id), 1):
            label, color = REVIEW[d.review]
            card(f"{n}. {config.DAMAGE_CLASSES[d.damage_type]}",
                 f"درجة المؤشر {d.confidence:.2f} — الموقع x={d.x}, y={d.y}, {d.w}×{d.h} — "
                 f"{d.model_version} — {label}", color)
            if can(user, "assess"):
                c1, c2 = st.columns(2)
                for col, value, text in ((c1, "confirmed", "تأكيد"), (c2, "rejected", "رفض")):
                    if col.button(text, key=f"{value}{d.id}", width="stretch"):
                        update(AIDetectionResult, d.id, review=value)
                        save_analysis(b.id)
                        log(user.id, "مراجعة كشف", f"#{d.id} {value}")
                        st.rerun()
st.divider()
st.subheader("مقارنة عبر الزمن")
st.caption("قارن صورتين لنفس العنصر من نفس الزاوية تقريبًا. إن لم تتطابق الصورتان لن يُعلن أي تغير.")
choices = fetch(Image, Image.building_id == b.id, order=Image.id.desc(), limit=40)
if len(choices) < 2:
    st.info("تحتاج صورتين على الأقل لنفس المبنى.")
else:
    label = lambda i: f"#{i.id} - {i.taken_at:%Y-%m-%d} - {i.location or 'بدون مكان'}"
    by_id = {i.id: i for i in choices}
    c1, c2 = st.columns(2)
    older = c1.selectbox("الأقدم", list(by_id), format_func=lambda i: label(by_id[i]), index=min(1, len(by_id) - 1))
    newer = c2.selectbox("الأحدث", list(by_id), format_func=lambda i: label(by_id[i]), index=0)
    if st.button("قارن الصورتين"):
        if older == newer:
            st.error("اختر صورتين مختلفتين.")
        elif by_id[older].painted_surface or by_id[newer].painted_surface:
            st.warning("إحدى الصورتين لسطح مدهون أو مرمم حديثًا: المقارنة غير موثوقة.")
        else:
            a, c = cv2.imread(image_file(by_id[older].path)), cv2.imread(image_file(by_id[newer].path))
            if a is None or c is None:
                st.error("ملف إحدى الصورتين غير موجود.")
            else:
                res = temporal.compare(a, c)
                (st.warning if res["verdict"] != "no_visible_change" else st.success)(res["message"])
                st.caption(f"جودة المطابقة: {res['inliers']} نقطة، نسبة {res['inlier_ratio']}")
                if res["alignment_ok"]:
                    st.image(cv2.cvtColor(temporal.overlay(res["aligned"], res), cv2.COLOR_BGR2RGB),
                             caption="الصورة الأحدث بعد المحاذاة، والمناطق الجديدة داخل مربعات", width="stretch")
                    for kind, v in res["types"].items():
                        st.write(f"{config.DAMAGE_CLASSES[kind]}: طول قبل {v['length_before_px']} بكسل، "
                                 f"بعد {v['length_after_px']}، جديد {v['new_length_px']}")
                log(user.id, "مقارنة زمنية", f"{b.code} #{older} vs #{newer}: {res['verdict']}")
                if res["alignment_ok"] and can(user, "analyze"):
                    st.session_state["last_comparison"] = dict(
                        building_id=b.id, before_image_id=older, after_image_id=newer, verdict=res["verdict"],
                        new_length_px=sum(v["new_length_px"] for v in res["types"].values()),
                        growth_ratio=max(v["growth_ratio"] for v in res["types"].values()),
                        inlier_ratio=res["inlier_ratio"], model_version=res.get("model_version", ""))

    pending = st.session_state.get("last_comparison")
    if pending and pending["building_id"] == b.id and can(user, "analyze"):
        if st.button("حفظ هذه المقارنة كدليل (تنتظر مراجعة المهندس)"):
            add(ImageComparison(**pending))
            st.session_state.pop("last_comparison")
            save_analysis(b.id)
            st.success("تم الحفظ وتحديث أولوية المعاينة.")

    saved = fetch(ImageComparison, ImageComparison.building_id == b.id, order=ImageComparison.id.desc(), limit=20)
    for c in saved:
        label, color = REVIEW[c.review]
        what = "تلف جديد محتمل" if c.verdict == "possible_growth" else "لا تغير ظاهر"
        st.markdown(f"**مقارنة #{c.id}** (صورة #{c.before_image_id} ← #{c.after_image_id}): {what}، "
                    f"{label}")
        if can(user, "assess") and c.review == "pending" and c.verdict == "possible_growth":
            c1, c2, _ = st.columns([1, 1, 4])
            for col, value, text in ((c1, "confirmed", "تأكيد"), (c2, "rejected", "رفض")):
                if col.button(text, key=f"cmp{c.id}{value}"):
                    update(ImageComparison, c.id, review=value)
                    save_analysis(b.id)
                    st.rerun()

st.caption("درجة المؤشر تعبر عن ثقة الكشف داخل الصورة وليست احتمالًا لانهيار المبنى.")
