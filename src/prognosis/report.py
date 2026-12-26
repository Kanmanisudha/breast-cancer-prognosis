"""Generate a one-page demonstration prognosis report in memory."""
from datetime import datetime, timezone
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

INK = '#17332F'
TEAL = '#0F766E'
MUTED = '#526762'
LIGHT = '#EAF4F1'
LINE = '#D6E3DF'
RED = '#B45339'


def make_report(result, clinical, source='Demonstration profile', generated=None):
    stream = BytesIO()
    pdf = canvas.Canvas(stream, pagesize=A4)
    pdf.setTitle('Breast Cancer Prognosis - Demonstration Report')
    width, height = A4
    generated = generated or datetime.now(timezone.utc)

    def text(x, y, value, size=10, color=INK, bold=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont('Helvetica-Bold' if bold else 'Helvetica', size)
        pdf.drawString(x, y, str(value).encode('ascii', 'replace').decode('ascii'))

    def line(x1, y1, x2, y2, color=LINE):
        pdf.setStrokeColor(HexColor(color))
        pdf.line(x1, y1, x2, y2)

    pdf.setFillColor(HexColor(TEAL))
    pdf.rect(0, height - 12, width, 12, fill=1, stroke=0)
    text(44, 790, 'Breast Cancer Prognosis', 22, bold=True)
    text(44, 768, 'Multimodal AI | Demonstration report', 11, MUTED)
    text(44, 747, 'Generated ' + generated.strftime('%Y-%m-%d UTC'), 9, MUTED)
    line(44, 734, width - 44, 734)
    text(44, 713, 'Submitted profile', 12, bold=True)
    text(44, 695, f"Age {clinical['age_years']}  |  Recorded sex {clinical['sex']}  |  Stage {clinical['stage']}", 10)
    text(44, 679, source, 9, MUTED)

    for i, point in enumerate(result['horizons']):
        x = 44 + i * 260
        pdf.setFillColor(HexColor(LIGHT))
        pdf.roundRect(x, 611, 248, 54, 7, fill=1, stroke=0)
        years = round(point['days'] / 365.25)
        text(x + 12, 645, f'{years}-year PFI event risk', 10, MUTED)
        text(x + 12, 622, f"{point['pfi_event_risk']:.1%}", 19, TEAL, True)

    text(44, 590, 'PFI-free probability', 12, bold=True)
    x0, y0, w, h = 86, 435, 455, 139
    maximum = max(p['days'] for p in result['curve'])
    for percent in (0, 50, 100):
        y = y0 + h * percent / 100
        line(x0, y, x0 + w, y)
        text(45, y - 3, f'{percent}%', 8, MUTED)
    for year in range(6):
        day = year * 365.25
        if day <= maximum:
            x = x0 + w * day / maximum
            text(x - 4, y0 - 14, str(year), 8, MUTED)
    path = pdf.beginPath()
    for i, point in enumerate(result['curve']):
        x = x0 + w * point['days'] / maximum
        y = y0 + h * point['pfi_free_probability']
        (path.moveTo if i == 0 else path.lineTo)(x, y)
    pdf.setStrokeColor(HexColor(TEAL))
    pdf.setLineWidth(2)
    pdf.drawPath(path)
    text(223, 408, 'Years since diagnosis', 8, MUTED)

    text(44, 383, 'Factors influencing the model score', 12, bold=True)
    text(44, 367, 'Contributions to log relative hazard versus the training reference.', 9, MUTED)
    text(44, 348, 'Factor', 9, MUTED, True)
    text(345, 348, 'Direction', 9, MUTED, True)
    text(468, 348, 'Contribution', 9, MUTED, True)
    for i, factor in enumerate(result['explanation']['factors']):
        y = 329 - 18 * i
        value = factor['contribution']
        text(44, y, factor['feature'], 10)
        text(345, y, 'Higher' if value > 0 else 'Lower' if value < 0 else 'Neutral', 9,
             RED if value > 0 else TEAL)
        text(468, y, f'{value:+.3f}', 9)
        line(44, y - 5, width - 44, y - 5)
    text(44, 200, 'Interpretation and limitations', 11, bold=True)
    text(44, 183, 'PFI is a composite outcome. Contributions describe model associations and do not establish causation.', 8, MUTED)
    text(44, 169, 'Individual uncertainty intervals are unavailable. The evaluation was exploratory.', 8, MUTED)
    text(44, 155, 'This prototype has not been independently validated for clinical use.', 8, MUTED)
    if result.get('quality_notes'):
        text(44, 141, result['quality_notes'][0], 8, RED)
    line(44, 62, width - 44, 62)
    text(44, 45, f"Model package {result['package_version']} | Demonstration only", 8, MUTED)
    text(width - 78, 45, 'Page 1', 8, MUTED)
    pdf.showPage()
    pdf.save()
    return stream.getvalue()
