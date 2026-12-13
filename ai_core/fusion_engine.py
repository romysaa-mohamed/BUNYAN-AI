"""Fusion Engine: weigh every evidence source and explain the resulting inspection priority."""
from ai_analysis import evidence_analysis, fusion, prioritization

NAME = "Fusion Engine"


def analyze(building_id):
    return evidence_analysis.analyze(building_id)


def save(building_id):
    return evidence_analysis.save_analysis(building_id)


__all__ = ["NAME", "analyze", "save", "fusion", "prioritization"]
