# Vibration anomaly detectors (SIMULATED data only)

Reference: 20 healthy simulated records (120 s each, 20 s windows) per run; 5 independent runs, 40 new records per state. Rate = share of new records flagged.

| Detector | Healthy flagged (false alarms) | Early degradation flagged | Damaged flagged |
|---|---|---|---|
| Isolation Forest | 4% | 16% | 48% |
| Autoencoder (8-3-8) | 7% | 56% | 100% |

These records come from a simple one-degree-of-freedom simulator written by us: the separation here is partly a property of the simulator. Real buildings add temperature, occupancy, wind and sensor placement effects. Do not quote these numbers as field accuracy.
