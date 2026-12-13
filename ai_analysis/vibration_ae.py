"""Autoencoder for vibration records (Sensor Engine, second detector next to the Isolation Forest).

Trained ONLY on records from the reference period: it learns to rebuild the six features of a normal
record through a narrow bottleneck; a record that does not rebuild well (large error) is unusual.
The alert threshold comes from windows the network did NOT train on (20% held out), so it is not
optimistic about the reference period.

Scikit-learn only (no GPU). On simulated data this shows the pipeline works; it says nothing about real
buildings until it is fitted on real baseline records. An alert means "differs from reference", not damage.
"""
from __future__ import annotations
import numpy as np

from ai_analysis.vibration import FEATURES


def _matrix(rows):
    return np.array([[r[k] for k in FEATURES] for r in rows], float)


def fit(feature_rows, seed=0, percentile=97):
    from sklearn.neural_network import MLPRegressor
    from sklearn.preprocessing import StandardScaler
    X = _matrix(feature_rows)
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(X))
    cut = max(1, int(0.8 * len(X)))
    train, held = X[idx[:cut]], X[idx[cut:]] if len(X) - cut >= 5 else X[idx[:cut]]
    sc = StandardScaler().fit(train)
    ae = MLPRegressor(hidden_layer_sizes=(8, 3, 8), activation="tanh", alpha=1e-3, max_iter=3000,
                      random_state=seed).fit(sc.transform(train), sc.transform(train))
    err = _errors(ae, sc, held)
    return {"scaler": sc, "ae": ae, "threshold": float(np.percentile(err, percentile)),
            "n_ref": len(X), "n_held_out": len(held)}


def _errors(ae, sc, X):
    Z = sc.transform(X)
    return np.mean((ae.predict(Z) - Z) ** 2, axis=1)


def score(model, feats):
    """Returns dict(anomaly, error, threshold, ratio). ratio = error / threshold (>1 means unusual)."""
    e = float(_errors(model["ae"], model["scaler"], _matrix([feats]))[0])
    return {"anomaly": bool(e > model["threshold"]), "error": round(e, 4),
            "threshold": round(model["threshold"], 4), "ratio": round(e / max(model["threshold"], 1e-9), 2)}
