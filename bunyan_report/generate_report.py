"""BUNYAN AI project report generator.

Usage:
    pip install -r requirements.txt
    python generate_report.py
"""
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image,
                                KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "assets"
FONTS = BASE / "fonts"
OUTPUT = BASE / "BUNYAN_AI_Report.pdf"

# ---------- Theme ----------
NAVY = colors.HexColor("#0F2338")
BLUE = colors.HexColor("#2F7FB8")
SKY = colors.HexColor("#6BA8CF")
PALE = colors.HexColor("#EEF5FA")
GREY = colors.HexColor("#5F6B78")
RULE = colors.HexColor("#D5DEE6")
AMBER = colors.HexColor("#C98A1B")
AMBER_PALE = colors.HexColor("#FDF5E6")

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
WIDTH = PAGE_W - 2 * MARGIN

for name, file in {
    "Body": "Carlito-Regular", "Body-Bold": "Carlito-Bold",
    "Body-Italic": "Carlito-Italic", "Body-BoldItalic": "Carlito-BoldItalic",
    "Head": "Poppins-Bold", "Head-Medium": "Poppins-Medium",
}.items():
    pdfmetrics.registerFont(TTFont(name, str(FONTS / f"{file}.ttf")))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold",
                              italic="Body-Italic", boldItalic="Body-BoldItalic")

body = ParagraphStyle("body", fontName="Body", fontSize=11.5, leading=16,
                      textColor=NAVY, spaceAfter=7)
h1 = ParagraphStyle("h1", parent=body, fontName="Head", fontSize=18,
                    leading=23, spaceAfter=3)
h2 = ParagraphStyle("h2", parent=body, fontName="Head-Medium", fontSize=12.5,
                    leading=17, textColor=BLUE, spaceBefore=8, spaceAfter=5)
caption = ParagraphStyle("caption", parent=body, fontSize=9.5, leading=12,
                         textColor=GREY, alignment=1, spaceBefore=4, spaceAfter=10)
cell = ParagraphStyle("cell", parent=body, fontSize=10.5, leading=13.5, spaceAfter=0)
cell_head = ParagraphStyle("cellhead", parent=cell, fontName="Body-Bold",
                           textColor=colors.white)


# ---------- Building blocks ----------
def heading(text):
    """Section title with a short accent bar underneath."""
    bar = Table([[""]], colWidths=[22 * mm], rowHeights=[1.2 * mm], hAlign="LEFT")
    bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BLUE)]))
    return [Paragraph(text, h1), bar, Spacer(1, 5 * mm)]


def table(rows, widths, highlight_row=None):
    data = [[Paragraph(str(v), cell_head if i == 0 else cell) for v in row]
            for i, row in enumerate(rows)]
    t = Table(data, colWidths=[w * WIDTH for w in widths], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
    ]
    if highlight_row:
        style.append(("BACKGROUND", (0, highlight_row), (-1, highlight_row),
                      colors.HexColor("#D6E9F5")))
    t.setStyle(TableStyle(style))
    return t


def callout(text, accent=AMBER, fill=AMBER_PALE):
    t = Table([[Paragraph(text, cell)]], colWidths=[WIDTH])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fill),
        ("LINEBEFORE", (0, 0), (0, -1), 3, accent),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
    ]))
    return t


def bullets(items):
    style = ParagraphStyle("bullet", parent=body, leftIndent=12,
                           bulletIndent=2, spaceAfter=4)
    return [Paragraph(i, style, bulletText="•") for i in items]


def figure(filename, text, width=WIDTH):
    path = ASSETS / filename
    w, h = ImageReader(str(path)).getSize()
    return KeepTogether([Image(str(path), width=width, height=width * h / w),
                         Paragraph(text, caption)])


def metric_cards(cards):
    value = ParagraphStyle("v", fontName="Head", fontSize=21, leading=26,
                           textColor=BLUE, alignment=1)
    label = ParagraphStyle("l", parent=cell, fontSize=9.5, leading=12,
                           textColor=GREY, alignment=1)
    gap = 3 * mm
    card_w = (WIDTH - gap * (len(cards) - 1)) / len(cards)
    row, widths, style = [], [], [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]
    for i, (v, l) in enumerate(cards):
        if i:
            row.append("")
            widths.append(gap)
        col = len(row)
        row.append([Paragraph(v, value), Paragraph(l, label)])
        widths.append(card_w)
        style += [("BACKGROUND", (col, 0), (col, 0), PALE),
                  ("LINEABOVE", (col, 0), (col, 0), 2.5, BLUE)]
    t = Table([row], colWidths=widths)
    t.setStyle(TableStyle(style))
    return t


def architecture():
    """Left-to-right flow diagram of the system."""
    steps = [["Photos,", "readings,", "reports"],
             ["Vision, sensor", "and temporal", "engines"],
             ["Evidence", "fusion"],
             ["Inspection", "priority"],
             ["Dashboard", "and PDF"]]
    gap, height = 7 * mm, 22 * mm
    box = (WIDTH - gap * 4) / 5
    d = Drawing(WIDTH, height)
    for i, lines in enumerate(steps):
        x = i * (box + gap)
        strong = i == 3
        d.add(Rect(x, 0, box, height, rx=5, ry=5,
                   fillColor=NAVY if strong else PALE,
                   strokeColor=NAVY if strong else SKY))
        top = height / 2 + (len(lines) - 1) * 6 - 3
        for j, text in enumerate(lines):
            d.add(String(x + box / 2, top - j * 12, text, textAnchor="middle",
                         fontName="Body-Bold", fontSize=10,
                         fillColor=colors.white if strong else NAVY))
        if i < 4:
            mid, x0, x1 = height / 2, x + box + 3, x + box + gap - 3
            d.add(Line(x0, mid, x1, mid, strokeColor=BLUE, strokeWidth=1.5))
            d.add(Line(x1 - 4, mid + 3, x1, mid, strokeColor=BLUE, strokeWidth=1.5))
            d.add(Line(x1 - 4, mid - 3, x1, mid, strokeColor=BLUE, strokeWidth=1.5))
    return d


def comparison_chart(results):
    """Vector bar chart of IoU and F1 per model."""
    height, left, base = 62 * mm, 10 * mm, 8 * mm
    plot_w, plot_h = WIDTH - left, height - base - 9 * mm
    d = Drawing(WIDTH, height)
    for k in range(6):
        y = base + plot_h * k / 5
        d.add(Line(left, y, WIDTH, y, strokeColor=RULE, strokeWidth=0.5))
        d.add(String(left - 4, y - 3, f"{k / 5:.1f}", textAnchor="end",
                     fontName="Body", fontSize=9, fillColor=GREY))
    group, bar = plot_w / len(results), 13 * mm
    for i, (name, f1, iou) in enumerate(results):
        centre = left + group * (i + 0.5)
        for x, v, colour in ((centre - bar, iou, NAVY), (centre, f1, SKY)):
            d.add(Rect(x, base, bar, plot_h * v, fillColor=colour, strokeColor=None))
            d.add(String(x + bar / 2, base + plot_h * v + 3, f"{v:.2f}",
                         textAnchor="middle", fontName="Body-Bold",
                         fontSize=9, fillColor=NAVY))
        d.add(String(centre, 1 * mm, name, textAnchor="middle",
                     fontName="Body", fontSize=10, fillColor=NAVY))
    for x, text, colour in ((WIDTH - 32 * mm, "IoU", NAVY), (WIDTH - 15 * mm, "F1", SKY)):
        d.add(Rect(x, height - 8, 8, 8, fillColor=colour, strokeColor=None))
        d.add(String(x + 12, height - 7, text, fontName="Body", fontSize=10, fillColor=NAVY))
    return d


# ---------- Page decorations ----------
def cover_page(c, _doc):
    c.saveState()
    c.setFillColor(NAVY)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    # Simple building motif
    for col, floors in enumerate((5, 9, 7)):
        for floor in range(floors):
            c.setFillColor(SKY if (col, floor) == (1, 2) else colors.HexColor("#1D3A57"))
            c.rect(PAGE_W - 75 * mm + col * 19 * mm, 62 * mm + floor * 11 * mm,
                   16 * mm, 8 * mm, fill=1, stroke=0)
    x = 22 * mm
    c.setFillColor(SKY)
    c.rect(x, PAGE_H - 62 * mm, 25 * mm, 1.6 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Head", 44)
    c.drawString(x, PAGE_H - 85 * mm, "BUNYAN AI")
    c.setFont("Head-Medium", 16)
    c.drawString(x, PAGE_H - 100 * mm, "An intelligent system for")
    c.drawString(x, PAGE_H - 109 * mm, "prioritizing building inspections")
    c.setFillColor(SKY)
    c.setFont("Body", 14)
    c.drawString(x, PAGE_H - 123 * mm, "Project report")
    c.setFillColor(colors.white)
    c.setFont("Body-Bold", 14)
    c.drawString(x, 40 * mm, "Romysaa Mohamed")
    c.drawString(x, 33 * mm, "Lana Mohamed")
    c.setFillColor(SKY)
    c.setFont("Body", 12)
    c.drawString(x, 22 * mm, "December 2026")
    c.restoreState()


def content_page(c, doc):
    c.saveState()
    c.setFont("Head", 9)
    c.setFillColor(NAVY)
    c.drawString(MARGIN, PAGE_H - 12 * mm, "BUNYAN AI")
    c.setFont("Body", 9.5)
    c.setFillColor(GREY)
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 12 * mm, "Project report")
    c.setStrokeColor(RULE)
    c.line(MARGIN, PAGE_H - 14.5 * mm, PAGE_W - MARGIN, PAGE_H - 14.5 * mm)
    c.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)
    c.drawString(MARGIN, 9 * mm, "December 2026")
    c.drawRightString(PAGE_W - MARGIN, 9 * mm, str(doc.page))
    c.restoreState()


# ---------- Content ----------
def build_story():
    s = [NextPageTemplate("content"), PageBreak()]

    s += heading("Executive summary")
    s += [Paragraph(
        "BUNYAN AI is a prototype that ranks buildings by inspection priority. It does "
        "not judge whether a building is safe. U-Net and YOLO11 are trained and "
        "integrated. The system has not been tested on real Egyptian buildings or "
        "compared with engineers’ assessments.", body), Spacer(1, 2 * mm),
        metric_cards([("0.65", "U-Net IoU<br/>on 61 test images"),
                      ("0.79", "U-Net F1<br/>on 61 test images"),
                      ("4.0%", "False alarms: 12 of 300<br/>crack-free wall images"),
                      ("98", "Automated tests passed<br/>(1 skipped)")]),
        Spacer(1, 4 * mm)]
    s += heading("Problem and goal")
    s += [Paragraph(
        "More buildings need inspection than engineers have time for. The goal is to "
        "help an engineer decide which building to inspect first, by combining photos, "
        "measurements, vibration, residents’ reports, earthquakes and weather into a "
        "priority score where every point is explained.", body),
        callout("<b>Scope:</b> the system does not predict collapse or certify safety. "
                "A qualified structural engineer makes the final decision."),
        Spacer(1, 7 * mm)]
    s += heading("System architecture")
    s += [architecture(), PageBreak()]

    shot = WIDTH * 0.94
    s += heading("System screens")
    s += [Paragraph("The application interface is in Arabic. The screens show demo data.", body),
          figure("dashboard.png", "Figure 1. Dashboard: buildings ranked by inspection priority", shot),
          figure("evidence.png", "Figure 2. Evidence analysis: a stated reason for every point", shot),
          PageBreak(),
          figure("image_analysis.png", "Figure 3. Image analysis page", shot),
          figure("digital_twin.png", "Figure 4. Schematic digital twin", shot),
          PageBreak()]

    s += heading("Crack detection results")
    s += [Paragraph("All models were tested on the same 61 CrackSeg images, which were "
                    "not used in training (384 training images).", body),
          table([["Model", "Precision", "Recall", "F1", "IoU"],
                 ["<b>U-Net</b>", "0.805", "0.772", "<b>0.788</b>", "<b>0.650</b>"],
                 ["ML (HistGradientBoosting)", "0.855", "0.622", "0.720", "0.563"],
                 ["YOLO11", "0.631", "0.827", "0.716", "0.557"],
                 ["OpenCV", "0.898", "0.547", "0.680", "0.515"]],
                [0.40, 0.16, 0.16, 0.14, 0.14], highlight_row=1),
          Spacer(1, 3 * mm),
          Paragraph("In an earlier test on 237 DeepCrack images, the ML model reached IoU "
                    "0.65 against 0.265 for OpenCV. Numbers from different datasets are "
                    "not directly comparable.", body),
          comparison_chart([("U-Net", 0.788, 0.650), ("ML", 0.720, 0.563),
                            ("YOLO11", 0.716, 0.557), ("OpenCV", 0.680, 0.515)]),
          Paragraph("Figure 5. Model comparison on 61 test images", caption),
          figure("unet_example.png",
                 "Figure 6. U-Net example on a computer-generated image: input and result"),
          CondPageBreak(90 * mm)]

    s += heading("False-alarm rate")
    s += [Paragraph("U-Net reported a crack in 12 of 300 crack-free wall images from "
                    "SDNET2018 (4.0%). These are close-up images from a university in the "
                    "USA, so the rate may differ for Egyptian buildings.", body),
          Spacer(1, 3 * mm)]
    s += heading("Other damage types (YOLO11)")
    s += [Paragraph("Validation-set results, not an independent test set.", body),
          table([["Class", "Box mAP50", "Mask mAP50"],
                 ["Crack", "0.35", "0.32"], ["Spalling", "0.50", "0.004"],
                 ["Exposed bars", "0.57", "0.002"], ["Corrosion stain", "0.45", "0.08"],
                 ["Efflorescence", "0.29", "0.21"]], [0.5, 0.25, 0.25]),
          Spacer(1, 3 * mm),
          callout("Mask accuracy is very weak for some classes, so the application shows "
                  "boxes only and treats these results as experimental. U-Net is used "
                  "for cracks."),
          Spacer(1, 6 * mm), CondPageBreak(75 * mm)]

    s += heading("Other components")
    s += [table([["Component", "Status"],
                 ["Evidence fusion and priority", "Rules with expert-set weights, not learned"],
                 ["Photo comparison over time", "Automated tests on generated images only"],
                 ["Vibration: Isolation Forest",
                  "Simulation only: false alert 4%, early damage 16%, damaged 48%"],
                 ["Vibration: Autoencoder",
                  "Simulation only: false alert 7%, early damage 56%, damaged 100%"],
                 ["Digital twin", "Schematic, not BIM"]], [0.34, 0.66]),
          Spacer(1, 6 * mm), CondPageBreak(80 * mm)]

    s += heading("Earthquake and email alerts")
    s += [Paragraph("After a nearby earthquake, engineers receive an in-app and email "
                    "request to inspect. It is not an evacuation order or an early warning.", body)]
    s += bullets(["<b>Source:</b> USGS, available minutes after the event.",
                  "<b>Rule</b> (events in the last 72 hours):"])
    s += [table([["Magnitude", "Distance"], ["5.5 or higher", "within 600 km"],
                 ["4.5 or higher", "within 300 km"], ["3.0 or higher", "within 100 km"]],
                [0.5, 0.5]),
          Spacer(1, 3 * mm),
          Paragraph("Requires <font face='Courier'>scripts.poll_earthquakes</font> to run "
                    "continuously. Email was tested with a fake server only.", body),
          Spacer(1, 5 * mm), CondPageBreak(75 * mm)]

    s += heading("Limitations")
    s += bullets([
        "Not tested on photos of Egyptian buildings.",
        "Small crack test set from a single source.",
        "Damage types other than cracks use approximate boxes from bridge images.",
        "Fusion weights and thresholds need review by a structural engineer.",
        "No real sensor data or inspection device connection.",
        "Not deployed on a server; PostgreSQL is untested."])
    s += [Spacer(1, 5 * mm), CondPageBreak(80 * mm)]

    s += heading("Next steps")
    s += [table([["Step", "Outcome"],
                 ["Test on at least 50 Egyptian building photos",
                  "Local detection and false-alarm rates"],
                 ["Engineer review and rating of 40 buildings",
                  "Calibrated weights and a learned fusion comparison"],
                 ["Better damage data with an independent test set",
                  "Reliable YOLO evaluation"],
                 ["Server deployment and email setup", "Real alerts"],
                 ["Real accelerometer readings", "Vibration detector for a real building"],
                 ["Legal review of the alert text", "Responsible use"]], [0.52, 0.48])]
    return s


def main():
    doc = BaseDocTemplate(str(OUTPUT), pagesize=A4,
                          title="BUNYAN AI - Project report",
                          author="Romysaa Mohamed, Lana Mohamed")
    frame = Frame(MARGIN, 18 * mm, WIDTH, PAGE_H - 38 * mm,
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame], onPage=cover_page),
        PageTemplate(id="content", frames=[frame], onPage=content_page),
    ])
    doc.build(build_story())
    print(f"Created: {OUTPUT}")


if __name__ == "__main__":
    main()
