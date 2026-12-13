"""Compare the two vibration detectors on SIMULATED records. Writes evaluation/vibration_simulated.md.

    python -m scripts.evaluate_vibration
The numbers describe the simulator, not any real building. Real use needs real baseline records.
"""
import numpy as np

import config
from ai_analysis import vibration as vib, vibration_ae as ae


def run(seeds=5, n_ref=20, n_test=40):
    out = {m: {s: [] for s in ("healthy", "early", "damaged")} for m in ("isolation_forest", "autoencoder")}
    for seed in range(seeds):
        ref = []
        for i in range(n_ref):
            x, fs = vib.simulate_record("healthy", seed=seed * 10_000 + i, seconds=120)
            ref += [vib.record_features(w, fs) for w in vib.windows(x, fs, 20)]
        iso, auto = vib.fit_baseline(ref), ae.fit(ref)
        for state in out["autoencoder"]:
            for j in range(n_test):
                x, fs = vib.simulate_record(state, seed=seed * 10_000 + 5_000 + j, seconds=20)
                f = vib.record_features(x, fs)
                out["isolation_forest"][state].append(vib.score(iso, f)["anomaly"])
                out["autoencoder"][state].append(ae.score(auto, f)["anomaly"])
    return {m: {s: float(np.mean(v)) for s, v in d.items()} for m, d in out.items()}


def main():
    r = run()
    lines = ["# Vibration anomaly detectors (SIMULATED data only)", "",
             "Reference: 20 healthy simulated records (120 s each, 20 s windows) per run; 5 independent runs, "
             "40 new records per state. Rate = share of new records flagged.", "",
             "| Detector | Healthy flagged (false alarms) | Early degradation flagged | Damaged flagged |",
             "|---|---|---|---|"]
    for m, name in (("isolation_forest", "Isolation Forest"), ("autoencoder", "Autoencoder (8-3-8)")):
        lines.append(f"| {name} | {r[m]['healthy']:.0%} | {r[m]['early']:.0%} | {r[m]['damaged']:.0%} |")
    lines += ["", "These records come from a simple one-degree-of-freedom simulator written by us: the "
              "separation here is partly a property of the simulator. Real buildings add temperature, "
              "occupancy, wind and sensor placement effects. Do not quote these numbers as field accuracy."]
    path = config.BASE_DIR / "evaluation" / "vibration_simulated.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
