"""Simulated NDT readings. Always stored and displayed as SIMULATED DATA."""
import random

import config
from database.models import Device, Measurement
from database.operations import add, fetch

# metric -> {profile: (mean, standard deviation)}
PROFILES = {
    "rebound_number": {"سليم": (38, 3), "متوسط": (30, 4), "متدهور": (21, 3)},
    "pulse_velocity": {"سليم": (4.2, 0.2), "متوسط": (3.4, 0.25), "متدهور": (2.6, 0.25)},
    "cover_depth": {"سليم": (35, 4), "متوسط": (26, 4), "متدهور": (15, 3)},
    "anomaly_depth": {"سليم": (120, 15), "متوسط": (80, 15), "متدهور": (45, 10)},
    "vibration_freq": {"سليم": (3.0, 0.05), "متوسط": (2.8, 0.06), "متدهور": (2.5, 0.07)},
}


def simulate(device_type, profile, n=5, seed=None):
    rng = random.Random(seed)
    metric, unit = next(iter(config.DEVICES[device_type].items()))
    mean, sd = PROFILES[metric][profile]
    return [(metric, round(max(0.1, rng.gauss(mean, sd)), 2), unit) for _ in range(n)]


def device_for(device_type, simulated=True):
    serial = f"{'SIM' if simulated else 'FIELD'}-{device_type.replace(' ', '').upper()}"
    found = fetch(Device, Device.serial == serial)
    return found[0] if found else add(Device(device_type=device_type, serial=serial,
                                              is_simulated=simulated))


def save_readings(inspection, device_type, readings, source="SIMULATED"):
    device = device_for(device_type, simulated=source == "SIMULATED")
    for metric, value, unit in readings:
        add(Measurement(building_id=inspection.building_id, inspection_id=inspection.id,
                        element_id=inspection.element_id, device_id=device.id,
                        metric=metric, value=value, unit=unit, data_source=source))
    return len(readings)
