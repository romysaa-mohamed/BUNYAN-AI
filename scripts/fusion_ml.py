"""Learned fusion model - only meaningful with REAL, engineer-verified labels.

    python -m scripts.fusion_ml export     # writes evaluation/fusion_training_table.csv
    python -m scripts.fusion_ml train      # cross-validated Random Forest + feature importance

Label = severity of the latest APPROVED engineering inspection (none/minor -> 0, moderate/severe -> 1).
The engineer's own assessment is NOT used as an input feature (that would leak the label).
Refuses to train with fewer than 40 labelled buildings: with fewer, any accuracy number would be meaningless.
Inputs are raw points per evidence source from the transparent rule engine, so the model stays explainable.
"""
import sys

import pandas as pd

import config
from ai_analysis.evidence_analysis import analyze
from database.models import Building
from database.operations import fetch

OUT = config.BASE_DIR / "evaluation" / "fusion_training_table.csv"
SOURCES = ["vision_confirmed", "vision_model", "ndt", "sensor", "resident", "context", "history"]
MIN_ROWS = 40


def export():
    rows = []
    for b in fetch(Building):
        if b.is_demo:
            continue                      # demo/synthetic buildings must never train a model
        r = analyze(b.id)
        approved = sorted((i for i in r["evidence"]["inspections"] if i.status == "approved"),
                          key=lambda i: (i.inspection_date, i.id), reverse=True)
        if not approved or approved[0].severity is None:
            continue
        row = {"building": b.code, "label": int(approved[0].severity in ("moderate", "severe")),
               "age": (2026 - b.year_built) if b.year_built else None, "completeness": r["completeness"]}
        for s in SOURCES:
            row[s] = sum(p for p, _ in r["by_source"].get(s, []))
        rows.append(row)
    OUT.parent.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f"{len(rows)} labelled real buildings -> {OUT}")
    return len(rows)


def train():
    n = export()
    if n < MIN_ROWS:
        raise SystemExit(f"Only {n} labelled real buildings (need >= {MIN_ROWS}). Keep the rule engine as the decision baseline.")
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import StratifiedKFold, cross_validate
    df = pd.read_csv(OUT)
    X, y = df[SOURCES + ["age", "completeness"]].fillna(0), df["label"]
    rf = RandomForestClassifier(300, min_samples_leaf=2, class_weight="balanced", random_state=0)
    cv = cross_validate(rf, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=0), scoring=["precision", "recall", "roc_auc"])
    print({k: round(v.mean(), 3) for k, v in cv.items() if k.startswith("test_")})
    rf.fit(X, y)
    print(dict(sorted(zip(X.columns, rf.feature_importances_.round(3)), key=lambda t: -t[1])))


if __name__ == "__main__":
    {"export": export, "train": train}[sys.argv[1] if len(sys.argv) > 1 else "export"]()
