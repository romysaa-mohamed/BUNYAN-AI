"""Central settings: paths, labels and indicative thresholds."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("BUNYAN_DATA_DIR", BASE_DIR / "data"))
IMAGES_DIR = DATA_DIR / "images"
BACKUP_DIR = DATA_DIR / "backups"
DB_URL = os.getenv("BUNYAN_DB_URL", f"sqlite:///{DATA_DIR / 'bunyan.db'}")
MODEL_PATH = BASE_DIR / "models" / "damage.pt"            # trained YOLO11 damage weights
UNET_PATH = BASE_DIR / "models" / "unet_crack.pt"       # trained U-Net crack weights
UNET_THRESHOLD = 0.5   # the threshold used in the evaluation
YOLO_CONF = 0.25
ML_MODEL_PATH = BASE_DIR / "models" / "crack_ml.joblib"   # learned crack segmenter (trained on DeepCrack)
ML_THRESHOLD = 0.65
REPORTS_DIR_NAME = "evaluation"
FONTS_DIR = BASE_DIR / "assets" / "fonts"
SEED_DEMO = os.getenv("BUNYAN_NO_DEMO", "0") != "1"

ROLES = {"resident": "ساكن", "engineer": "مهندس / مفتش", "admin": "مسؤول النظام"}
PRIORITIES = {"high": "أولوية معاينة عالية", "medium": "أولوية معاينة متوسطة", "routine": "متابعة دورية"}
REPORT_STATUS = {"new": "جديد", "review": "قيد المراجعة", "scheduled": "محدد له معاينة", "closed": "مغلق"}
REPORT_TYPES = ["شرخ جديد", "تسرب مياه", "سقوط محارة", "تقشر خرسانة", "حديد تسليح ظاهر", "تغير ملحوظ في عنصر", "أخرى"]
ELEMENT_TYPES = ["عمود", "كمرة", "بلاطة", "جدار", "أساس", "سلم", "بلكونة", "عنصر آخر"]
INSPECTION_TYPES = ["دورية", "بناءً على بلاغ", "بعد زلزال", "بعد ترميم", "تفصيلية"]
SEVERITIES = {"none": "لا توجد ملاحظات ظاهرة", "minor": "ملاحظات بسيطة", "moderate": "ملاحظات متوسطة", "severe": "ملاحظات خطيرة"}
DAMAGE_CLASSES = {"crack": "مؤشر شرخ", "spalling": "تقشر خرسانة", "exposed_bars": "حديد تسليح ظاهر",
                  "corrosion_stain": "بقع صدأ", "efflorescence": "تزهر أملاح", "surface": "تلف سطحي"}

METRIC_LABELS = {"rebound_number": "رقم الارتداد", "pulse_velocity": "سرعة النبضة",
                 "cover_depth": "الغطاء الخرساني", "anomaly_depth": "عمق الشذوذ",
                "vibration_freq": "التردد الأساسي للاهتزاز"}

# Device -> (metrics: name -> unit)
DEVICES = {
    "Rebound Hammer": {"rebound_number": "R"},
    "UPV": {"pulse_velocity": "km/s"},
    "Rebar Cover Meter": {"cover_depth": "mm"},
    "GPR": {"anomaly_depth": "mm"},
    "Accelerometer": {"vibration_freq": "Hz"},
}
# Indicative review thresholds only. A qualified engineer must set project values.
NDT_REVIEW_BELOW = {"rebound_number": 25.0, "pulse_velocity": 3.0, "cover_depth": 20.0}

# (minimum magnitude, maximum distance km) -> a follow-up inspection is suggested
QUAKE_RULES = [(5.5, 600), (4.5, 300), (3.0, 100)]
# Only events this recent trigger an "inspect now" notification (older ones just appear in the log)
QUAKE_NOTIFY_WITHIN_HOURS = 72
URGENT_WORDS = ["انهيار", "سقوط سقف", "ميل", "هبوط", "حديد ظاهر", "حديد التسليح ظاهر", "تشقق كبير", "بيقع"]
SAFETY_TEXT = ("عند وجود خطر فوري (سقوط أجزاء، ميل، شروخ تتسع بسرعة، أصوات تكسير) غادر المكان "
               "وتواصل مع الجهات المختصة فورًا، ولا تنتظر نتيجة التطبيق.")
DISCLAIMER = ("BUNYAN AI لا يصدر شهادة أمان إنشائي ولا يتنبأ بالانهيار. التقييم النهائي مسؤولية "
              "مهندس إنشائي مختص.")

# Fusion: how much each evidence source is trusted (0..1). Field evidence > model output > context.
SOURCE_RELIABILITY = {"engineer": 1.0, "ndt_field": 0.9, "sensor_field": 0.85, "vision_confirmed": 0.8,
                      "resident": 0.5, "vision_model": 0.45, "context": 0.3, "history": 0.9}
# Weather context (heuristic, NOT validated): heavy rain in the last 14 days raises moisture concern
WEATHER_RAIN_MM_14D = 60.0
# NDT trend: relative change between the latest and the previous reading of the SAME element that is flagged
NDT_TREND_DROP = {"rebound_number": 0.10, "pulse_velocity": 0.08, "cover_depth": 0.15, "vibration_freq": 0.05}
