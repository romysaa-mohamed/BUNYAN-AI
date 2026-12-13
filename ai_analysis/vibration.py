"""Vibration anomaly detection (Sensor Engine).

Idea used in Structural Health Monitoring: damage lowers stiffness, which lowers natural frequencies and
changes the response. We (1) extract features from each acceleration record, (2) learn what the structure
looks like in a reference (baseline) period with an Isolation Forest, (3) score new records.
A transparent physical indicator (dominant-frequency shift in %) is reported next to the ML score.

Limits: an anomaly means "this record differs from the reference period". Temperature, occupancy, wind
or a moved sensor also change vibration. Needs real baseline data to be meaningful. A flag is NOT proof of damage.
"""
from __future__ import annotations
import numpy as np
from scipy import signal, stats

FEATURES = ["dom_freq", "rms", "peak", "kurtosis", "spec_centroid", "band_ratio"]


def simulate_record(state="healthy", fs=100, seconds=60, seed=None, f0=3.0):
    """SIMULATED single-degree-of-freedom response to random excitation (for demos/tests only)."""
    rng = np.random.default_rng(seed)
    shift = {"healthy": 0.0, "early": -0.06, "damaged": -0.16}[state]
    zeta = {"healthy": 0.02, "early": 0.03, "damaged": 0.05}[state]
    f = f0 * (1 + shift)
    wn = 2 * np.pi * f
    b, a = signal.bilinear([wn ** 2], [1, 2 * zeta * wn, wn ** 2], fs)     # 2nd-order resonator
    x = signal.lfilter(b, a, rng.normal(0, 1, fs * seconds))
    x = x / x.std() * 0.01 + rng.normal(0, 0.0015, x.size)                 # ~0.01 g RMS + sensor noise
    return x, fs


def record_features(x, fs):
    x = np.asarray(x, float) - np.mean(x)
    f, p = signal.welch(x, fs, nperseg=min(len(x), 1024))
    sel = (f > 0.5) & (f < fs / 2.5)
    f, p = f[sel], p[sel]
    dom = float(f[np.argmax(p)])
    centroid = float((f * p).sum() / p.sum())
    band = float(p[(f > dom * 0.8) & (f < dom * 1.2)].sum() / p.sum())
    return dict(dom_freq=dom, rms=float(np.sqrt(np.mean(x ** 2))), peak=float(np.abs(x).max()),
                kurtosis=float(stats.kurtosis(x)), spec_centroid=centroid, band_ratio=band)


def windows(x, fs, seconds=30):
    n = int(seconds * fs)
    return [x[i:i + n] for i in range(0, len(x) - n + 1, n)]


def fit_baseline(feature_rows, seed=0):
    """feature_rows: list of dicts from record_features() recorded in the reference period."""
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    X = np.array([[r[k] for k in FEATURES] for r in feature_rows])
    sc = StandardScaler().fit(X)
    iso = IsolationForest(n_estimators=300, contamination="auto", random_state=seed).fit(sc.transform(X))
    base = iso.score_samples(sc.transform(X))
    return {"scaler": sc, "iso": iso, "threshold": float(np.percentile(base, 3)),
            "ref_freq": float(np.mean([r["dom_freq"] for r in feature_rows])),
            "ref_freq_sd": float(np.std([r["dom_freq"] for r in feature_rows]) + 1e-6), "n_ref": len(feature_rows)}


def score(model, feats):
    """Returns dict(anomaly, ml_score, freq_shift_pct, freq_z, explanation)."""
    x = np.array([[feats[k] for k in FEATURES]])
    s = float(model["iso"].score_samples(model["scaler"].transform(x))[0])
    shift = (feats["dom_freq"] - model["ref_freq"]) / model["ref_freq"] * 100
    z = (feats["dom_freq"] - model["ref_freq"]) / model["ref_freq_sd"]
    anomaly = s < model["threshold"]
    why = []
    if anomaly:
        why.append("سجل الاهتزاز يختلف عن فترة المرجع حسب نموذج Isolation Forest.")
    if shift <= -5:
        why.append(f"التردد الأساسي انخفض {abs(shift):.1f}% عن فترة المرجع (انخفاض التردد مؤشر معروف على نقص الجساءة، "
                   "لكن الحرارة والأحمال قد تسببه أيضًا).")
    return {"anomaly": bool(anomaly), "ml_score": round(s, 3), "freq_shift_pct": round(float(shift), 2),
            "freq_z": round(float(z), 1), "explanation": why}
