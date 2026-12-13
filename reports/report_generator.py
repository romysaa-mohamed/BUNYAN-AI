"""Arabic PDF reports (ReportLab + reshaping + bidi)."""
import io
from xml.sax.saxutils import escape

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import config
from ai_analysis.evidence_analysis import analyze
from database.models import AIPrioritization, StructuralElement, User, now
from database.operations import fetch, image_file
from earthquakes.earthquake_processor import relevant_events

pdfmetrics.registerFont(TTFont("Amiri", str(config.FONTS_DIR / "Amiri_400Regular.ttf")))
pdfmetrics.registerFont(TTFont("Amiri-Bold", str(config.FONTS_DIR / "Amiri_700Bold.ttf")))

WIDTH = A4[0] - 32 * mm
NAVY = colors.HexColor("#0E1A33")
BODY = ParagraphStyle("b", fontName="Amiri", fontSize=11, leading=18, alignment=2)
H1 = ParagraphStyle("h1", parent=BODY, fontName="Amiri-Bold", fontSize=19, leading=30, textColor=NAVY)
H2 = ParagraphStyle("h2", parent=H1, fontSize=14, leading=24, spaceBefore=10, keepWithNext=True)


def _wrap(text, style, width):
    """Wrap in logical order first, then reorder each line for right-to-left."""
    lines = []
    for raw in str(text).split("\n"):
        line = ""
        for word in raw.split():
            trial = f"{line} {word}".strip()
            shaped = arabic_reshaper.reshape(trial)
            if line and pdfmetrics.stringWidth(shaped, style.fontName, style.fontSize) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return [escape(get_display(arabic_reshaper.reshape(l), base_dir="R")) for l in lines]


def p(text, style=BODY, width=WIDTH):
    return Paragraph("<br/>".join(_wrap(text, style, width - 4)), style)


def table(headers, rows, ratios):
    """RTL table: first logical column is drawn on the right."""
    if not rows:
        return p("لا توجد بيانات مسجلة.")
    widths = [WIDTH * r for r in ratios]
    data = [[p(c, BODY, w - 12) for c, w in zip(row, widths)] for row in [headers, *rows]]
    t = Table([row[::-1] for row in data], colWidths=widths[::-1], repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C4DA")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE6F7")),
        ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def _picture(name, max_w, max_h=70 * mm):
    path = image_file(name)
    w, h = ImageReader(path).getSize()
    k = min(max_w / w, max_h / h)
    return RLImage(path, width=w * k, height=h * k)


def build_pdf(building_id, inspection_id=None):
    """Full report of a building, or focused on one inspection. Returns bytes."""
    result = analyze(building_id)
    ev = result["evidence"]
    b = ev["building"]
    names = {u.id: u.full_name for u in fetch(User)}
    elements = {e.id: f"{e.element_type} (دور {e.floor}) {e.location}"
                for e in fetch(StructuralElement, StructuralElement.building_id == building_id)}
    inspections = [i for i in ev["inspections"] if inspection_id in (None, i.id)]
    images = [i for i in ev["images"] if inspection_id in (None, i.inspection_id)]
    image_ids = {i.id for i in images}
    detections = [d for d, _ in ev["detections"] if d.image_id in image_ids]
    measurements = [m for m in ev["measurements"] if inspection_id in (None, m.inspection_id)]

    story = [p("BUNYAN AI - تقرير فحص مبنى", H1),
             p(f"تاريخ الإصدار: {now():%Y-%m-%d %H:%M} (UTC)"),
             p(config.DISCLAIMER)]
    if b.is_demo:
        story.append(p("تنبيه: هذا المبنى من البيانات التجريبية وليس مبنى حقيقيًا.", H2))

    def section(title, *flowables):
        story.extend([p(title, H2), *flowables])

    section("1. بيانات المبنى", table(["البند", "القيمة"], [
        ["الكود", b.code], ["الاسم", b.name], ["العنوان", b.address or "غير مسجل"],
        ["الإحداثيات", f"{b.latitude:.5f}, {b.longitude:.5f}"],
        ["سنة الإنشاء", b.year_built or "غير معروفة"], ["عدد الأدوار", b.floors],
        ["النوع", b.building_type], ["النظام الإنشائي", b.structural_system]], [0.3, 0.7]))
    section("2. بيانات عمليات الفحص", table(
        ["التاريخ", "النوع", "المفتش", "العنصر", "الحالة"],
        [[i.inspection_date, i.inspection_type, names.get(i.inspector_id, ""),
          elements.get(i.element_id, "-"), "معتمد" if i.status == "approved" else "مفتوح"]
         for i in inspections], [0.15, 0.18, 0.22, 0.31, 0.14]))
    pics = [_picture(i.annotated_path or i.path, WIDTH / 2 - 8) for i in images[-6:]]
    if pics:
        grid = [pics[k:k + 2] for k in range(0, len(pics), 2)]
        grid[-1] += [""] * (2 - len(grid[-1]))
        section("3. صور المبنى", Table(grid, colWidths=[WIDTH / 2] * 2))
    else:
        section("3. صور المبنى", p("لا توجد صور."))
    section("4. نتائج تحليل الصور", table(
        ["النوع", "درجة المؤشر", "مراجعة المهندس", "النموذج", "التاريخ"],
        [[config.DAMAGE_CLASSES[d.damage_type], f"{d.confidence:.2f}",
          {"pending": "لم تتم", "confirmed": "مؤكد", "rejected": "مرفوض"}[d.review],
          d.model_version, f"{d.created_at:%Y-%m-%d}"] for d in detections],
        [0.2, 0.15, 0.2, 0.28, 0.17]),
        p("درجة المؤشر تخص اكتشاف الفئة في الصورة وليست احتمال انهيار."))
    section("5. قراءات أجهزة الفحص", table(
        ["المقياس", "القيمة", "الوحدة", "المصدر", "التاريخ"],
        [[config.METRIC_LABELS[m.metric], m.value, m.unit, m.data_source, f"{m.timestamp:%Y-%m-%d}"]
         for m in measurements], [0.28, 0.14, 0.12, 0.24, 0.22]))
    simulated = sum(m.data_source == "SIMULATED" for m in measurements)
    section("6. البيانات الحقيقية والمحاكاة", p(
        f"قياسات محاكاة (SIMULATED DATA): {simulated}. قياسات ميدانية أو مستوردة: "
        f"{len(measurements) - simulated}. البيانات المحاكاة لا تمثل نتائج فحص حقيقية."))
    past = sorted((w for w in ev["weather"] if w.kind == "historical"),
                  key=lambda w: w.observed_at)[-10:]
    section("7. بيانات الطقس (أحداث سابقة فقط)", table(
        ["اليوم", "العظمى", "الصغرى", "الرطوبة %", "المطر مم", "المصدر"],
        [[f"{w.observed_at:%Y-%m-%d}", w.temp_max, w.temp_min, w.humidity, w.rain_mm, w.source]
         for w in past], [0.2, 0.14, 0.14, 0.17, 0.15, 0.2]))
    section("8. الأحداث الزلزالية المرتبطة بالموقع", table(
        ["التاريخ", "القوة", "المسافة كم", "العمق كم", "المصدر"],
        [[f"{e.event_time:%Y-%m-%d}", e.magnitude, f"{d:.0f}", e.depth_km, e.source]
         for e, d in relevant_events(b, ev["earthquakes"])[:10]], [0.24, 0.14, 0.2, 0.18, 0.24]),
        p("قرب الحدث الزلزالي لا يثبت حدوث تلف إنشائي."))
    section("9. بلاغات السكان", table(
        ["التاريخ", "النوع", "الوصف", "الحالة"],
        [[f"{r.created_at:%Y-%m-%d}", r.report_type, r.description,
          config.REPORT_STATUS[r.status]] for r in ev["reports"]], [0.15, 0.18, 0.51, 0.16]))
    section("10. سجل الصيانة", table(
        ["التاريخ", "النوع", "الوصف", "المسؤول"],
        [[m.done_on, m.maintenance_type, m.description, m.responsible] for m in ev["maintenance"]],
        [0.16, 0.2, 0.44, 0.2]))
    section("11. جودة الأدلة", p(f"اكتمال الأدلة: {result['completeness']}%"),
            table(["البند", "الحالة"], [[l, "متوفر" if ok else "ناقص"]
                                        for l, ok, _ in result["checks"]], [0.7, 0.3]))
    section("12. البيانات الناقصة", *[p(f"- {m}") for m in result["missing"] or ["لا يوجد."]])
    section("13. ملخص تحليل الأدلة", p(
        f"{config.PRIORITIES[result['priority']]} - الدرجة {result['score']} من 100. "
        "حساب قائم على قواعد معلنة."), *[p(f"- {c}") for c in result["conflicts"]])
    history = fetch(AIPrioritization, AIPrioritization.building_id == building_id,
                    order=AIPrioritization.id.desc(), limit=1)
    if history:
        story.append(p(f"آخر تحليل محفوظ: {history[0].created_at:%Y-%m-%d}"))
    section("14. أسباب أولوية المعاينة",
            *[p(f"- {text} (+{points})") for points, text in result["reasons"]] or [p("لا توجد.")])
    section("15. ملاحظات المهندس",
            *[p(f"- {i.inspection_date}: {i.notes}") for i in inspections if i.notes]
            or [p("لا توجد ملاحظات.")])
    approved = [i for i in inspections if i.status == "approved"]
    section("16. نتيجة المراجعة الهندسية", *[
        p(f"- {i.inspection_date}: {config.SEVERITIES[i.severity]}. {i.assessment} "
          f"(المعتمد: {names.get(i.inspector_id, '')})") for i in approved]
        or [p("لم يُعتمد تقييم هندسي بعد.")])
    story.append(Spacer(1, 18))
    story.append(p("توقيع المهندس المسؤول: ______________________"))

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                      topMargin=14 * mm, bottomMargin=14 * mm,
                      title=f"BUNYAN {b.code}").build(story)
    return buffer.getvalue()
