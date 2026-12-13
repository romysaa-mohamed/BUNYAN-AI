<div align="center">

# 🏗️ BUNYAN AI

### Building Intelligence for a Safer Future

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B?logo=streamlit&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-U--Net-EE4C2C?logo=pytorch&logoColor=white)
![YOLO11](https://img.shields.io/badge/YOLO11-damage-00BFFF)
![Tests](https://img.shields.io/badge/tests-98%20passed-2ea44f)
![Status](https://img.shields.io/badge/status-prototype-orange)

</div>

BUNYAN AI helps engineers decide **which building to inspect first**. It finds visible damage in photos, combines it with other evidence, and explains every point of the inspection priority.

> [!WARNING]
> The system does **not** certify that a building is safe and does **not** predict collapse. A qualified structural engineer makes the final decision.

---

## 📑 Contents
[Features](#-features) · [How it works](#-how-it-works) · [Setup](#-setup) · [Accounts](#-users-and-accounts) · [Pages](#-app-pages) · [AI models](#-ai-models) · [Alerts](#-alerts) · [Structure](#-project-structure) · [Training](#-training-and-evaluation) · [Limitations](#-limitations)

---

## ✨ Features

| | Feature | What it does |
|---|---|---|
| 📷 | **Photo analysis** | Detects cracks and other damage, the engineer confirms or rejects |
| 🕒 | **Comparison over time** | Compares two photos of the same element |
| 📋 | **Inspections** | Field inspections, device readings and maintenance |
| 🙋 | **Residents' reports** | Residents report problems with photos |
| ⚖️ | **Explainable priority** | Combines evidence with clear rules |
| 🌦️ | **Weather and earthquakes** | Open-Meteo and USGS data |
| 📳 | **Vibration analysis** | Isolation Forest and autoencoder (simulated data) |
| 🏢 | **Digital twin** | Schematic 3D view |
| 📄 | **Reports** | PDF reports with Arabic support |

---

## 🔄 How it works

```mermaid
flowchart LR
    A[📷 Photos] --> V[Vision Engine]
    B[📳 Sensors] --> S[Sensor Engine]
    C[🕒 History] --> T[Temporal Engine]
    V --> F[⚖️ Fusion Engine]
    S --> F
    T --> F
    D[📋 Inspections and reports] --> F
    E[🌦️ Weather and earthquakes] --> F
    F --> P[🚦 Inspection priority]
    P --> R[📄 Dashboard and PDF]
```

---

## 🚀 Setup

> [!IMPORTANT]
> Use **Python 3.13**. Python 3.15 is too new for some libraries.

**Windows**
```bat
py -3.13 -m venv venv
venv\Scripts\activate
python -m pip install -r requirements-models.txt
streamlit run app.py
```

**Linux / macOS**
```bash
python3.13 -m venv venv
source venv/bin/activate
python -m pip install -r requirements-models.txt
streamlit run app.py
```

Then open <http://localhost:8501>.

> [!IMPORTANT]
> The trained weights `unet_crack.pt` and `damage.pt` are too large for the repository. Download them from the **Releases** page and put them in the `models/` folder.

> [!TIP]
> The Image Analysis page shows the active engine. With the trained models it reads **U-Net + YOLO**. Without the model libraries the app falls back to the ML and OpenCV methods.

---

## 👥 Users and accounts

| Role | Can do |
|---|---|
| 🏠 **Resident** | Send reports and read notifications |
| 👷 **Engineer** | View buildings, inspect, analyze photos, assess, maintain, export |
| 🛠️ **Admin** | Manage users and buildings, review reports, export |

The first run creates demo accounts `admin`, `engineer` and `resident`. Their random passwords are written to `data/demo_credentials.txt`.

**Real use without demo data:** delete `data/bunyan.db`, set `BUNYAN_NO_DEMO=1`, then run:
```bash
python manage.py create-admin myadmin
```

---

## 🖥️ App pages

| Group | Pages |
|---|---|
| 📊 Overview | Dashboard · Map Analytics · Notifications |
| 🏢 Buildings | Building Management · Building History · Digital Twin |
| 🔍 Inspection | Inspection Management · Image Analysis · Device Inspection · Maintenance · Resident Reports |
| 🧠 Analysis | AI Analysis · Sensor Analysis · Model Status |
| 🌍 Environment | Weather Monitoring · Earthquake Monitoring |
| ⚙️ System | Reports · User Management |

---

## 🧠 AI models

| File | Model | Used for |
|---|---|---|
| `models/unet_crack.pt` | U-Net (ResNet-34) | 🔴 Cracks |
| `models/damage.pt` | YOLO11s | 🟠 Spalling, exposed bars, corrosion stain, efflorescence |
| `models/crack_ml.joblib` | HistGradientBoosting | ⚪ Fallback for cracks |

### 📈 Crack detection (61 CrackSeg test images)

| Model | Precision | Recall | F1 | IoU |
|---|---|---|---|---|
| 🥇 **U-Net** | 0.805 | 0.772 | **0.788** | **0.650** |
| ML | 0.855 | 0.622 | 0.720 | 0.563 |
| YOLO11 | 0.631 | 0.827 | 0.716 | 0.557 |
| OpenCV | 0.898 | 0.547 | 0.680 | 0.515 |

🎯 **False-alarm rate (U-Net):** 4.0%, 12 of 300 crack-free wall images from SDNET2018.

### 🧪 Other damage (validation set)

| Class | Box mAP50 | Mask mAP50 |
|---|---|---|
| Spalling | 0.50 | 0.004 |
| Exposed bars | 0.57 | 0.002 |
| Corrosion stain | 0.45 | 0.08 |
| Efflorescence | 0.29 | 0.21 |

> [!NOTE]
> Mask accuracy is very weak for some classes, so the app shows **boxes only**. This part is experimental.

---

## 🔔 Alerts

**Earthquakes.** Run this continuously or on a schedule:
```bash
python -m scripts.poll_earthquakes --every 300
```
An alert is sent for events in the last 72 hours near a real building:

| Magnitude | Distance |
|---|---|
| 5.5 or more | within 600 km |
| 4.5 or more | within 300 km |
| 3.0 or more | within 100 km |

It is a request to inspect, not an evacuation order or an early warning.

**Email.** Set `BUNYAN_SMTP_HOST`, `BUNYAN_SMTP_PORT`, `BUNYAN_SMTP_USER` and `BUNYAN_SMTP_PASSWORD`. Without them, messages are saved in `data/outbox/`.

---

## 🗂️ Project structure

```text
BUNYAN_AI/
├── app.py               # entry point
├── config.py            # settings and thresholds
├── views/               # app pages
├── ai_core/             # Vision, Temporal, Sensor, Fusion engines
├── ai_analysis/         # fusion, priority, trends, vibration
├── computer_vision/     # models, training, detection
├── database/            # SQLite + SQLAlchemy
├── authentication/      # login and roles
├── weather/  earthquakes/  device_integration/
├── reports/             # PDF generator
├── models/              # trained weights
├── evaluation/          # results
├── scripts/             # data preparation and evaluation
└── tests/
```

---

## 🏋️ Training and evaluation

Training was run on Google Colab (Tesla T4): 30 epochs for U-Net and 50 for YOLO11, with CrackSeg (cracks) and CODEBRIM (damage types).

```bash
python -m scripts.evaluate_models --model unet --weights models/unet_crack.pt
python -m pytest -q      # 98 passed, 1 skipped
```

---

## ⚠️ Limitations
- 🇪🇬 Not tested on photos of Egyptian buildings.
- 📉 Small crack test set from one source.
- 🧱 Damage types other than cracks are experimental.
- 👷 Weights and thresholds not reviewed by a structural engineer.
- 📳 No real sensor data.
- ☁️ Not deployed on a server, and no independent security test.
