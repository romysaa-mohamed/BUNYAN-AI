import json

import streamlit as st

import config
from authentication.permissions import require
from computer_vision.model import backend_name
from database.models import Building, Inspection
from database.operations import fetch
from ui import theme
from ui.components import card, table, tiles, title

user = require("view")
title("حالة النماذج وحدودها", "ما الذي دُرِّب على ماذا، وما الذي لم يُختبر بعد. اقرأها قبل الاعتماد على أي نتيجة.")

models_dir = config.BASE_DIR / "models"
have = {name: (models_dir / name).exists() for name in ("damage.pt", "unet_crack.pt", "crack_ml.joblib")}
real_ids = {b.id for b in fetch(Building) if not b.is_demo}
rated = {i.building_id for i in fetch(Inspection, Inspection.status == "approved") if i.building_id in real_ids}
tiles([("محرك الصور الحالي", backend_name(), theme.CYAN),
       ("مبانٍ حقيقية بتقييم مهندس", f"{len(rated)} / 40", theme.AMBER if len(rated) < 40 else theme.GREEN),
       ("مبانٍ حقيقية مسجلة", len(real_ids), theme.BLUE)])

yes, no = "موجود", "غير موجود"
rows = [
    {"المكوّن": "كشف الشروخ: OpenCV", "الطريقة": "خوارزمية تقليدية بلا تدريب", "تدرّب على": "—",
     "اختُبر على": "DeepCrack (أسطح، ليست مباني)", "الحالة": "يعمل",
     "الحد": "يفوّت معظم الشروخ الدقيقة (recall منخفض) ويلتقط ظلالًا."},
    {"المكوّن": "كشف الشروخ: تعلّم آلة بالبكسل", "الطريقة": "HistGradientBoosting", "تدرّب على": "DeepCrack",
     "اختُبر على": "DeepCrack (صور لم يرها)", "الحالة": f"النموذج {yes if have['crack_ml.joblib'] else no}",
     "الحد": "أغلب صور DeepCrack أسطح شبه أسفلتية، ولا يُعمَّم على مباني مصر دون اختبار."},
    {"المكوّن": "كشف الشروخ: U-Net", "الطريقة": "شبكة تقسيم عميقة", "تدرّب على": "داتا شروخ مجمّعة (Colab)",
     "اختُبر على": "جزء محجوز من نفس الداتا", "الحالة": f"الأوزان {yes if have['unet_crack.pt'] else no}",
     "الحد": "يُدرَّب خارج التطبيق. لا يوجد اختبار على صور مبانٍ مصرية بعد."},
    {"المكوّن": "أنواع التلف الأخرى: YOLO", "الطريقة": "YOLO segmentation", "تدرّب على": "شروخ بأقنعة + CODEBRIM (مربعات)",
     "اختُبر على": "جزء محجوز", "الحالة": f"الأوزان {yes if have['damage.pt'] else no}",
     "الحد": "تجريبي: نعرض المربعات فقط لأن دقة الأقنعة ضعيفة جدًا للتقشر والحديد. صور CODEBRIM لكباري."},
    {"المكوّن": "مقارنة الصور عبر الزمن", "الطريقة": "ORB + RANSAC ثم مقارنة الكشف", "تدرّب على": "—",
     "اختُبر على": "صور مولّدة فقط", "الحالة": "يعمل",
     "الحد": "لم يُجرَّب على صور حقيقية. يرفض الحكم إن لم تتطابق الصورتان."},
    {"المكوّن": "اتجاه قياسات الفحص", "الطريقة": "قواعد لكل عنصر", "تدرّب على": "—",
     "اختُبر على": "قياسات محاكاة", "الحالة": "يعمل", "الحد": "العتبات افتراضية وتحتاج مراجعة مهندس."},
    {"المكوّن": "شذوذ الاهتزاز", "الطريقة": "Isolation Forest + Autoencoder", "تدرّب على": "سجلات محاكاة فقط",
     "اختُبر على": "محاكاة (انظر evaluation/vibration_simulated.md)", "الحالة": "يعمل",
     "الحد": "لا توجد بيانات حساس حقيقية. النتيجة تعني «يختلف عن المرجع» وليس تلفًا."},
    {"المكوّن": "دمج الأدلة والأولوية", "الطريقة": "قواعد + أوزان موثوقية يضعها خبير", "تدرّب على": "— (الأوزان غير متعلَّمة)",
     "اختُبر على": "لم يُقارن بتقييم مهندسين", "الحالة": "يعمل",
     "الحد": "الدمج المتعلَّم يتطلب 40 مبنى حقيقيًا بتقييم معتمد على الأقل."},
    {"المكوّن": "الزلازل", "الطريقة": "قواعد مسافة ومقدار (USGS)", "تدرّب على": "—", "اختُبر على": "—",
     "الحالة": "يعمل", "الحد": "تنبيه معاينة بعد الحدث بدقائق، وليس إنذارًا مبكرًا ولا قياس ضرر."},
    {"المكوّن": "الطقس", "الطريقة": "قاعدة بسيطة (6 نقاط)", "تدرّب على": "—", "اختُبر على": "—",
     "الحالة": "يعمل", "الحد": "سياق فقط وغير مُتحقَّق منه."},
]
table(rows)

reports = config.BASE_DIR / "evaluation"
st.subheader("آخر نتائج التقييم المحفوظة")
files = sorted(reports.glob("result_*.json"))
if not files:
    st.info("لا توجد نتائج تقييم محفوظة بعد. شغّل scripts/evaluate_models.")
for f in files:
    r = json.loads(f.read_text())
    card(r.get("version", f.stem),
         f"صور الاختبار {r.get('n_images')} — IoU {r.get('iou_pooled')} — F1 {r.get('f1')} — "
         f"mAP@0.5 {r.get('map50', 'غير محسوب')} — معدل الإنذار الكاذب "
         f"{r.get('false_alarm_image_rate', 'غير مقاس')}", theme.BLUE)
st.caption("هذه أرقام على الداتا المذكورة فقط وليست ضمانًا لأداء النظام على مبانٍ أخرى أو كاميرات أو إضاءة مختلفة. "
           + config.DISCLAIMER)
