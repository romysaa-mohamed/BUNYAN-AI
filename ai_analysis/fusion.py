"""Multi-source fusion + explainability.

Takes the rule engine's reasons (grouped by evidence source) and produces, for every source:
raw points, a reliability factor (who/what produced the evidence, how old, real or simulated),
the effective contribution, and the data-quality label. It also rewards corroboration (independent
sources pointing the same way) and exposes disagreements.

IMPORTANT: reliability weights are expert-set defaults (config.SOURCE_RELIABILITY), NOT learned.
They must be reviewed by a structural engineer. A learned fusion model needs engineer-verified labels:
see scripts/fusion_ml.py. The rule engine stays as the baseline to compare against.
"""
from __future__ import annotations
from datetime import datetime, timedelta

import config
from ai_analysis.prioritization import HIGH, MEDIUM

LABELS = {"engineer": "تقييم المهندس المعتمد", "vision_confirmed": "تحليل الصور (أكده مهندس)",
          "vision_model": "تحليل الصور (نموذج فقط)", "ndt": "قياسات الفحص (NDT)", "sensor": "حساسات الاهتزاز",
          "resident": "بلاغات السكان", "context": "سياق (طقس/زلازل)", "history": "تاريخ المبنى والصيانة"}
INDEPENDENT = {"vision": ("vision_confirmed", "vision_model"), "ndt": ("ndt",), "sensor": ("sensor",),
               "resident": ("resident",), "engineer": ("engineer",)}


def _reliability(src, ev):
    """Returns (factor 0..1, quality label)."""
    R = config.SOURCE_RELIABILITY
    ms = ev["measurements"]
    if src in ("ndt", "sensor"):
        if ms and all(m.data_source == "SIMULATED" for m in ms):
            return 0.3, "محاكاة (ليست دليلًا ميدانيًا)"
        return (R["ndt_field"] if src == "ndt" else R["sensor_field"]), "ميداني"
    if src in ("vision_confirmed", "vision_model"):
        factor = R[src]
        newest = max((i.taken_at for i in ev["images"]), default=None)
        if newest and newest < datetime.now() - timedelta(days=365):
            return factor * 0.7, "صور أقدم من سنة"
        if any(i.painted_surface for i in ev["images"]):
            return factor * 0.8, "أسطح مدهونة: قد تخفي التلف"
        return factor, "مؤكد" if src == "vision_confirmed" else "غير مؤكد (نموذج)"
    if src in R:
        return R[src], "—"
    return 0.5, "—"


def fuse(result):
    ev = result["evidence"]
    rows = []
    for src, items in result["by_source"].items():
        raw = sum(p for p, _ in items)
        factor, quality = _reliability(src, ev)
        rows.append({"source": src, "label": LABELS.get(src, src), "raw": raw, "reliability": round(factor, 2),
                     "effective": round(raw * factor, 1), "quality": quality, "items": items})
    active = [g for g, members in INDEPENDENT.items()
              if sum(r["raw"] for r in rows if r["source"] in members) > 0]
    bonus, why = 0, ""
    if len(active) >= 3:
        bonus, why = 10, f"تعاضد: {len(active)} مصادر مستقلة تشير إلى قلق."
    elif len(active) == 2:
        bonus, why = 5, "تعاضد: مصدران مستقلان يشيران إلى قلق."
    score = min(100, round(sum(r["effective"] for r in rows) + bonus))
    priority = "high" if result.get("forced") or score >= HIGH else "medium" if score >= MEDIUM else "routine"
    present = {r["source"] for r in rows}
    missing = [LABELS[s] for s in ("vision_model", "ndt", "sensor") if s not in present and not any(
        r["source"].startswith("vision") for r in rows if s.startswith("vision"))]
    return {"fused_score": score, "fused_priority": priority, "rows": sorted(rows, key=lambda r: -r["effective"]),
            "bonus": bonus, "bonus_reason": why, "independent_sources": active,
            "agrees_with_rules": priority == result["priority"], "silent_sources": missing,
            "note": "أوزان الموثوقية افتراضية يحددها الخبير وليست متعلَّمة من بيانات؛ تُراجع هندسيًا."}
