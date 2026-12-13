"""Transparent rule-based inspection priority. Every point has a stated reason."""
from datetime import date, timedelta

import config
from ai_analysis import trends
from earthquakes.earthquake_processor import relevant_events

HIGH, MEDIUM = 55, 25


def prioritize(ev):
    """Returns dict(priority, score, reasons=[(points, text)], notes=[...])."""
    b, reasons, notes, forced = ev["building"], [], [], False
    by_source = {}   # source -> [(points, text)]  (used by the fusion / explainability layer)
    today = date.today()

    def add(points, text, source="history"):
        reasons.append((points, text))
        by_source.setdefault(source, []).append((points, text))

    approved = sorted((i for i in ev["inspections"] if i.status == "approved"),
                      key=lambda i: (i.inspection_date, i.id), reverse=True)
    severity = approved[0].severity if approved else None
    if severity == "severe":
        add(45, "آخر تقييم هندسي معتمد سجّل ملاحظات خطيرة.", "engineer")
        forced = True
    elif severity == "moderate":
        add(25, "آخر تقييم هندسي معتمد سجّل ملاحظات متوسطة.", "engineer")

    active = [d for d, _ in ev["detections"] if d.review != "rejected"]
    if active:
        confirmed = sum(d.review == "confirmed" for d in active)
        points = min(30, 10 + 3 * len(active) + 5 * confirmed)
        add(points, f"مؤشرات تلف ظاهرة في الصور: {len(active)} (أكدها المهندس: {confirmed}).",
            "vision_confirmed" if confirmed else "vision_model")

    grown = [c for c in ev.get("comparisons", []) if c.verdict == "possible_growth" and c.review != "rejected"]
    if grown:
        confirmed = sum(c.review == "confirmed" for c in grown)
        add(15 if confirmed else 10,
            f"مقارنة صور لنفس العنصر عبر الزمن أظهرت تلفًا جديدًا أو زيادة في الشروخ: {len(grown)} "
            f"(أكدها المهندس: {confirmed}).", "vision_confirmed" if confirmed else "vision_model")

    open_reports = [r for r in ev["reports"] if r.status != "closed"]
    if len(open_reports) >= 2:
        add(18, f"بلاغات متكررة مفتوحة: {len(open_reports)}.", "resident")
    elif open_reports:
        add(8, "يوجد بلاغ مفتوح من السكان.", "resident")
    if any(r.urgent for r in open_reports):
        add(30, "بلاغ مفتوح يصف علامة خطر محتملة ويحتاج مراجعة عاجلة.", "resident")
        forced = True

    last = max((i.inspection_date for i in ev["inspections"]), default=None)
    if last is None:
        add(25, "لم تُسجل أي معاينة لهذا المبنى.", "history")
    elif last < today - timedelta(days=365):
        add(15, "لا توجد معاينة خلال آخر سنة.", "history")

    quakes = [(e, d) for e, d in relevant_events(b, ev["earthquakes"])
              if e.event_time.date() >= today - timedelta(days=180)
              and (last is None or e.event_time.date() >= last)]
    if quakes:
        e, d = quakes[0]
        add(20, f"حدث زلزالي M{e.magnitude:.1f} على بعد {d:.0f} كم يستدعي المتابعة (لا يثبت ضررًا).", "context")

    usable = [m for m in ev["measurements"] if b.is_demo or m.data_source != "SIMULATED"]
    if len(usable) < len(ev["measurements"]):
        notes.append("قياسات المحاكاة لا تدخل في حساب أولوية المباني الحقيقية.")
    names = {e.id: f"{e.element_type} (طابق {e.floor})" for e in ev.get("elements", [])}
    spent = {"ndt": 0, "sensor": 0}
    for r in trends.analyse(usable):   # per element + metric: latest vs previous, never one global average
        label = config.METRIC_LABELS.get(r["metric"], r["metric"])
        where = names.get(r["element_id"], "المبنى ككل")
        tag = " (بيانات محاكاة)" if r["source"] == "SIMULATED" else ""
        src = "sensor" if r["metric"].startswith("vibration") else "ndt"
        found = []
        if r["below_limit"]:
            found.append((12, f"{label} في {where} = {r['latest']:.2f} أقل من حد المراجعة {r['limit']}{tag}."))
        if r["dropping"]:
            found.append((8, f"{label} في {where} انخفض {abs(r['change']) * 100:.0f}% عن الفحص السابق "
                             f"({r['previous']:.2f} ← {r['latest']:.2f}){tag}."))
        for points, text in found:
            room = 30 - spent[src]
            if room > 0:
                add(min(points, room), text, src)
                spent[src] += min(points, room)

    if ev.get("weather"):
        rain = sum(w.rain_mm or 0 for w in ev["weather"] if w.kind == "historical"
                   and w.observed_at.date() >= today - timedelta(days=14) and (b.is_demo or "DEMO" not in w.source))
        if rain >= config.WEATHER_RAIN_MM_14D and (active or open_reports):
            add(6, f"أمطار {rain:.0f} مم خلال 14 يومًا مع وجود مؤشرات تلف: تابع التسرب والرطوبة "
                   "(سياق بيئي وليس دليلًا على ضرر).", "context")

    if b.year_built and today.year - b.year_built >= 40:
        add(10, f"عمر المبنى {today.year - b.year_built} سنة.", "history")

    if ev["maintenance"]:
        latest = max(m.done_on for m in ev["maintenance"])
        if last is None or last < latest:
            add(10, "أعمال ترميم لم يتبعها فحص.", "history")

    score = min(100, sum(p for p, _ in reasons))
    if forced or score >= HIGH:
        priority = "high"
    elif score >= MEDIUM:
        priority = "medium"
    else:
        priority = "routine"
    return {"priority": priority, "score": score,
            "reasons": sorted(reasons, reverse=True), "notes": notes, "by_source": by_source, "forced": forced}
