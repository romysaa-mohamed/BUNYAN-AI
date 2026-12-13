"""Import readings from a CSV file with columns: device_type,value."""
import math

import pandas as pd

import config


def parse_csv(file):
    """Returns ({device_type: [(metric, value, unit)]}, errors)."""
    try:
        df = pd.read_csv(file)
    except Exception:
        return {}, ["تعذر قراءة الملف كـ CSV."]
    df.columns = [str(c).strip().lower() for c in df.columns]
    if not {"device_type", "value"} <= set(df.columns):
        return {}, ["الأعمدة المطلوبة: device_type و value."]
    out, errors = {}, []
    for i, row in enumerate(df.itertuples(index=False), start=2):
        device = str(row.device_type).strip()
        try:
            value = float(row.value)
        except (TypeError, ValueError):
            value = math.nan
        if device not in config.DEVICES:
            errors.append(f"سطر {i}: جهاز غير معروف ({device}).")
        elif not math.isfinite(value) or value <= 0:
            errors.append(f"سطر {i}: قيمة غير صالحة.")
        else:
            metric, unit = next(iter(config.DEVICES[device].items()))
            out.setdefault(device, []).append((metric, value, unit))
    return out, errors
