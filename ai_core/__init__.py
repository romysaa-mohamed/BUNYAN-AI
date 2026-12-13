"""BUNYAN AI CORE: four independent engines behind one registry.

    vision_engine    what damage is visible in ONE photo (crack / spalling)
    temporal_engine  what CHANGED over time (same-element photos, measurement trends)
    sensor_engine    are device readings and vibration plausible or anomalous
    fusion_engine    combine every evidence source into an explainable inspection priority

Each engine is a thin, stable facade over the implementation modules, so pages and tests depend on
these names and the internals can change. Nothing here certifies structural safety.
"""
ENGINES = {
    "vision": "ai_core.vision_engine",
    "temporal": "ai_core.temporal_engine",
    "sensor": "ai_core.sensor_engine",
    "fusion": "ai_core.fusion_engine",
}
