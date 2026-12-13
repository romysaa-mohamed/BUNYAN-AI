[README.md](https://github.com/user-attachments/files/36294076/README.2.md)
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
[Features](#-features) · [How it works](#-how-it-works) · [Setup](#-setup) · [Accounts](#-users-and-accounts) · [Pages](#-app-pages) · [AI models](#-ai-models) · [Alerts](#-alerts) · [Structure](#-project-structure) · [Training](#-training-and-evaluation) · [Project report](#-project-report) · [Limitations](#-limitations)

---

## 👩‍💻 Team

| Name |
|---|
| **Romysaa Mohamed** |
| **Lana Mohamed** |

---

## 🎯 Problem and solution

More buildings need inspection than engineers have time for, and the evidence about them is scattered. BUNYAN AI collects photos, field measurements, vibration readings, residents' reports, earthquakes and weather in one place, then ranks buildings with a stated reason for every point.

### Workflow
1. Register the building and its structural elements.
2. Record inspections, photos and device readings; residents send reports.
3. The models analyze photos; the engineer confirms or rejects each result.
4. The system compares with earlier records and computes the priority.
5. The engineer reviews the dashboard and exports a PDF report.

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

## 🚦 Inspection priority

Transparent rules. The score is capped at 100.

| Evidence | Points |
|---|---|
| Approved assessment: severe / moderate | 45 / 25 |
| Damage seen in photos | up to 30 |
| New or growing damage between photos | 10 to 15 |
| One open report / repeated reports | 8 / 18 |
| Urgent report | 30 |
| Never inspected / not inspected for a year | 25 / 15 |
| Recent nearby earthquake | 20 |
| Low or dropping NDT and vibration readings | up to 30 each |
| Heavy rain with damage signs | 6 |
| Building 40 years or older | 10 |
| Repair not followed by inspection | 10 |

🔴 **High:** 55 or more, a severe assessment, or an urgent report. 🟠 **Medium:** 25 or more. 🟢 **Routine:** below 25.

### Evidence fusion
Each source is weighted by reliability: engineer 1.0, field NDT 0.9, field sensor 0.85, confirmed photo result 0.8, resident 0.5, unconfirmed model result 0.45, context 0.3, simulated readings 0.3. Agreement between independent sources adds 5 or 10 points. The weights are set by hand, not learned.

### Evidence quality
The system shows how complete the evidence is (recent inspection, clear photos, real measurements, building data, photo locations, maintenance history) and points out contradictions.

---

## 🔧 Field devices

| Device | Reading | Review below |
|---|---|---|
| Rebound Hammer | rebound number | 25 |
| UPV | pulse velocity (km/s) | 3.0 |
| Rebar Cover Meter | cover depth (mm) | 20 |
| GPR | anomaly depth (mm) | n/a |
| Accelerometer | frequency (Hz) | trend only |

Readings are imported from CSV or generated by a simulator, always labeled **SIMULATED**. Limits are indicative and need an engineer to set them.

---

## 🗄️ Database

SQLite with SQLAlchemy (PostgreSQL through `BUNYAN_DB_URL`, not tested).

| Group | Tables |
|---|---|
| Users | users, notifications, email_log, audit_logs |
| Buildings | buildings, structural_elements, maintenance_records, resident_reports |
| Inspection | inspections, images, ai_detection_results, image_comparisons, devices, measurements |
| Context and output | weather_records, earthquake_events, ai_prioritization, reports |

---

## 📄 PDF report contents
Building data, inspections, photos, image results, device readings, real and simulated data notice, weather, earthquakes, residents' reports, maintenance, evidence quality, missing data, evidence summary, priority reasons, engineer's notes and review result.

---

## 🔐 Security
- Passwords hashed with PBKDF2-HMAC-SHA256 (600,000 iterations).
- At least 8 characters with letters and digits.
- Account locks for 10 minutes after 5 failed attempts.
- Role-based access on every page, and an audit log.
- Public sign-up creates resident accounts only.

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

## ⚙️ Environment variables

| Variable | Purpose |
|---|---|
| `BUNYAN_NO_DEMO=1` | Start without demo data |
| `BUNYAN_DEMO_PASSWORD` | Set the demo accounts password |
| `BUNYAN_DATA_DIR` | Data folder |
| `BUNYAN_DB_URL` | Database connection |
| `BUNYAN_SMTP_HOST` `PORT` `USER` `PASSWORD` | Email server (names start with `BUNYAN_SMTP_`) |
| `BUNYAN_SMTP_FROM`, `BUNYAN_SMTP_SECURITY` | Sender and `starttls` or `ssl` |
| `BUNYAN_APP_URL` | Link added to alert emails |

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
├── reports/             # building inspection PDF reports (used by the app)
├── bunyan_report/       # project report and its PDF generator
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

## 📚 Datasets

| Dataset | Used for |
|---|---|
| DeepCrack | Training and testing the ML crack model |
| CrackSeg | Training and testing U-Net and YOLO cracks (384 train, 61 test) |
| CODEBRIM | YOLO damage types (boxes of bridge defects) |
| SDNET2018 | False-alarm test on crack-free walls |

Datasets are not included in this repository. Check each dataset's license before any commercial use. Training notebook: `notebooks/BUNYAN_train_v6.ipynb`.

---

## 📘 Project report

The project report is in [`bunyan_report/`](bunyan_report/): read [`BUNYAN_AI_Report.pdf`](bunyan_report/BUNYAN_AI_Report.pdf), or generate it again:

```bash
cd bunyan_report
python -m pip install -r requirements.txt
python generate_report.py
```

The text is in `generate_report.py`, the screenshots are in `assets/` and the fonts are in `fonts/`. The report does not update itself, so edit the script when results change.

---

## ⚠️ Limitations
- 🇪🇬 Not tested on photos of Egyptian buildings.
- 📉 Small crack test set from one source.
- 🧱 Damage types other than cracks are experimental.
- 👷 Weights and thresholds not reviewed by a structural engineer.
- 📳 No real sensor data.
- ☁️ Not deployed on a server, and no independent security test.

---

## 🔮 Future work
- Collect and test photos of Egyptian buildings.
- Structural engineer review of weights and thresholds.
- Independent test set for damage types.
- Real vibration sensors and server deployment.
- Choose the element when uploading a photo, delete records, change password, include images in backups.
