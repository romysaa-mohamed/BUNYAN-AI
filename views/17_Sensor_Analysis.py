import numpy as np
import plotly.graph_objects as go
import streamlit as st
from scipy import signal

import config
from ai_analysis import vibration as vib
from ai_analysis import vibration_ae as vae
from authentication.permissions import can, require
from database.models import Inspection
from database.operations import fetch, log
from device_integration.simulator import save_readings
from ui import theme
from ui.components import chart, pick_building, simulated_banner, table, title, tiles

user = require("view")
title("محرك الحساسات: كشف شذوذ الاهتزاز", "يتعلم سلوك المبنى في فترة مرجعية ثم ينبّه عند اختلاف السجلات الجديدة.")
b = pick_building()
st.caption("انخفاض التردد الأساسي من المؤشرات المعروفة لنقص الجساءة، لكن الحرارة والأحمال وموضع الحساس تغيّره أيضًا. "
           "التنبيه معناه: يختلف عن المرجع، وليس: يوجد تلف.")

tab_sim, tab_csv = st.tabs(["محاكاة (لتجربة النظام)", "ملف حساس حقيقي (CSV)"])
records = []   # (label, signal, fs, source)
with tab_sim:
    simulated_banner()
    c = st.columns(4)
    ref_n = c[0].number_input("سجلات المرجع (دقيقتان لكل سجل)", 10, 60, 20)
    state = c[1].selectbox("حالة السجل الجديد", ["healthy", "early", "damaged"],
                           format_func=lambda s: {"healthy": "سليم", "early": "بداية تدهور", "damaged": "متدهور"}[s])
    n_new = c[2].number_input("عدد السجلات الجديدة", 1, 20, 5)
    seed = c[3].number_input("بذرة العشوائية", 0, 9999, 42)
    if st.button("شغّل التحليل على بيانات المحاكاة", type="primary"):
        ref = []
        for s in range(int(ref_n)):
            x, fs = vib.simulate_record("healthy", seed=int(seed) + s, seconds=120)
            ref += [vib.record_features(w, fs) for w in vib.windows(x, fs, 20)]
        new = [(f"سجل {i + 1}",) + vib.simulate_record(state, seed=int(seed) + 1000 + i, seconds=20) + ("SIMULATED",)
               for i in range(int(n_new))]
        st.session_state["vib"] = (ref, new)
with tab_csv:
    st.caption("ملف بعمود واحد باسم accel (تسارع) بمعدل أخذ عينات ثابت. المرجع: سجل في فترة يُعتقد أن المبنى فيها بحالته المعتادة.")
    fs_in = st.number_input("معدل العينات (Hz)", 10, 2000, 100)
    ref_file = st.file_uploader("سجل المرجع", type="csv", key="ref")
    new_file = st.file_uploader("سجل جديد للفحص", type="csv", key="new")
    if ref_file and new_file and st.button("حلّل الملفات"):
        try:
            import pandas as pd
            xr = pd.read_csv(ref_file)["accel"].to_numpy(float)
            xn = pd.read_csv(new_file)["accel"].to_numpy(float)
            ref = [vib.record_features(w, fs_in) for w in vib.windows(xr, fs_in, 20)]
            st.session_state["vib"] = (ref, [("سجل مرفوع", xn, fs_in, "IMPORTED")])
        except Exception as e:
            st.error(f"تعذرت قراءة الملفات: {e}")

if "vib" not in st.session_state:
    st.stop()
ref, new = st.session_state["vib"]
if len(ref) < 60:
    st.warning(f"عدد نوافذ المرجع {len(ref)} فقط. يفضل 100 نافذة أو أكثر لنتيجة موثوقة.")
model = vib.fit_baseline(ref)
auto = vae.fit(ref)
rows, scored = [], []
for label, x, fs, source in new:
    f = vib.record_features(x, fs)
    r = vib.score(model, f)
    a = vae.score(auto, f)
    r["ae"] = a
    scored.append((label, x, fs, source, f, r))
    rows.append({"السجل": label, "التردد الأساسي Hz": round(f["dom_freq"], 3), "تغير التردد %": r["freq_shift_pct"],
                 "درجة Isolation Forest": r["ml_score"], "Autoencoder (الخطأ/العتبة)": a["ratio"],
                 "تنبيه": "نعم" if (r["anomaly"] or a["anomaly"]) else "لا", "المصدر": source})
tiles([("نوافذ المرجع", model["n_ref"], theme.BLUE), ("تردد المرجع Hz", f"{model['ref_freq']:.2f}", theme.CYAN),
       ("سجلات منبَّهة (أي من النموذجين)", sum(s[5]["anomaly"] or s[5]["ae"]["anomaly"] for s in scored),
        theme.RED if any(s[5]["anomaly"] or s[5]["ae"]["anomaly"] for s in scored) else theme.GREEN)])
table(rows)
label, x, fs, source, f, r = scored[-1]
left, right = st.columns(2)
with left:
    t = np.arange(len(x)) / fs
    fig = go.Figure(go.Scatter(x=t, y=x, mode="lines", line=dict(color=theme.CYAN, width=1)))
    fig.update_layout(title=f"{label}: الإشارة الزمنية", xaxis_title="s", yaxis_title="g")
    chart(fig)
with right:
    freq, p = signal.welch(x - np.mean(x), fs, nperseg=min(len(x), 1024))
    fig = go.Figure(go.Scatter(x=freq, y=p, mode="lines", line=dict(color=theme.AMBER)))
    fig.add_vline(x=model["ref_freq"], line_dash="dash", line_color=theme.GREEN, annotation_text="تردد المرجع")
    fig.update_layout(title="طيف القدرة", xaxis_title="Hz", xaxis_range=[0, min(20, fs / 2)])
    chart(fig)
for text in r["explanation"]:
    st.warning(text)
if r["ae"]["anomaly"]:
    st.warning(f"الـ Autoencoder: السجل لا يُعاد بناؤه جيدًا مقارنة بالمرجع (الخطأ {r['ae']['ratio']}× العتبة).")
st.caption("النموذجان يتدربان على سجلات المرجع فقط. على بيانات المحاكاة معدل التنبيه الخاطئ بضع نسب مئوية "
           "(انظر evaluation/vibration_simulated.md)، وغير معروف على مبنى حقيقي.")

inspections = {i.id: i for i in fetch(Inspection, Inspection.building_id == b.id)}
if can(user, "inspect") and inspections:
    chosen = st.selectbox("حفظ التردد الأساسي كقياس في الفحص", list(inspections),
                          format_func=lambda i: f"#{i} - {inspections[i].inspection_date}")
    if st.button("حفظ في السجل الرقمي"):
        save_readings(inspections[chosen], "Accelerometer", [("vibration_freq", round(f["dom_freq"], 3), "Hz")], source)
        log(user.id, "حفظ قياس اهتزاز", f"{b.code} {source}")
        st.success(f"تم الحفظ بعلامة {source}.")
