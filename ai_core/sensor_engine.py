"""Sensor Engine: data-quality checks and vibration anomaly detection (Isolation Forest + Autoencoder)."""
from ai_analysis import data_quality, vibration, vibration_ae

NAME = "Sensor Engine"
quality = data_quality
anomaly = vibration
autoencoder = vibration_ae

__all__ = ["NAME", "quality", "anomaly", "autoencoder"]
