"""Is the evidence sufficient? Lists what is present, missing or conflicting."""
from datetime import date, timedelta


def assess(ev):
    """Returns (completeness 0..100, checks) where each check is (label, ok, hint)."""
    b = ev["building"]
    recent = date.today() - timedelta(days=365)
    good_images = [i for i in ev["images"] if (i.quality_score or 0) >= 60 and not i.painted_surface]
    checks = [
        ("البيانات الأساسية", bool(b.year_built) and b.structural_system != "غير معروف",
         "أضف سنة الإنشاء والنظام الإنشائي.", 15),
        ("فحص خلال آخر سنة", any(i.inspection_date >= recent for i in ev["inspections"]),
         "نفّذ معاينة حديثة.", 25),
        ("صور واضحة صالحة للتحليل", bool(good_images), "ارفع صورًا واضحة بإضاءة جيدة.", 20),
        ("قياسات أجهزة حقيقية", any(m.data_source != "SIMULATED" for m in ev["measurements"]),
         "سجّل قياسات NDT ميدانية (المحاكاة لا تُحتسب).", 20),
        ("موقع الصور محدد", bool(ev["images"]) and all(i.location or i.element_id for i in ev["images"]),
         "حدد مكان كل صورة أو العنصر المرتبط بها.", 10),
        ("سجل صيانة", bool(ev["maintenance"]), "وثّق أعمال الصيانة السابقة إن وجدت.", 10),
    ]
    score = sum(w for _, ok, _, w in checks if ok)
    return score, [(label, ok, hint) for label, ok, hint, _ in checks]


def conflicts(ev):
    """Contradictions worth an engineer's attention."""
    out = []
    approved = sorted((i for i in ev["inspections"] if i.status == "approved"),
                      key=lambda i: (i.inspection_date, i.id), reverse=True)
    pending = [d for d, _ in ev["detections"] if d.review != "rejected"]
    if approved and approved[0].severity == "none":
        after = [r for r in ev["reports"] if r.created_at.date() > approved[0].inspection_date]
        if after:
            out.append("آخر تقييم معتمد بلا ملاحظات لكن وردت بلاغات بعده.")
        if pending:
            out.append("تحليل الصور يشير إلى مؤشرات تلف رغم تقييم بلا ملاحظات.")
    if any(i.painted_surface for i in ev["images"]):
        out.append("توجد صور لأسطح مدهونة حديثًا ولا يمكن مقارنتها. هذا لا يعني وجود إخفاء متعمد.")
    return out
