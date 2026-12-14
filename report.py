"""Build a private PDF from the exact saved result, without reparsing the file."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Table,
    TableStyle,
)

pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))
pdfmetrics.registerFont(TTFont("VeraBold", "VeraBd.ttf"))
BLUE = "#4743D9"
INK = "#19233B"


def page(canvas, doc):
    canvas.setFillColor(HexColor(BLUE))
    canvas.setFont("VeraBold", 12)
    canvas.drawString(46, 796, "AI Resume Analyzer")
    canvas.setFont("Vera", 9)
    canvas.drawRightString(549, 796, "RESUME REVIEW    /    " + str(doc.page).zfill(2))
    canvas.setStrokeColor(HexColor("#DCE1F2"))
    canvas.line(46, 782, 549, 782)
    canvas.setFillColor(HexColor("#47536B"))
    canvas.drawString(
        46,
        32,
        "Estimated compatibility only. This score cannot guarantee a pass in an employer's ATS.",
    )


def make_report(record, name):
    out = BytesIO()
    doc = SimpleDocTemplate(
        out,
        pagesize=A4,
        title="AI Resume Analyzer",
        leftMargin=40,
        rightMargin=40,
        topMargin=70,
        bottomMargin=52,
    )
    story = []

    def line(value, size=10, bold=False, color=INK):
        style = ParagraphStyle(
            "line",
            fontName="VeraBold" if bold else "Vera",
            fontSize=size,
            leading=size * 1.45,
            spaceBefore=9 if bold else 3,
            textColor=HexColor(color),
            keepWithNext=bold,
        )
        story.append(Paragraph(escape(value), style))

    def table(rows, widths):
        item = Table(rows, colWidths=widths, repeatRows=1, spaceBefore=8, spaceAfter=6)
        item.setStyle(
            TableStyle(
                [
                    ("FONT", (0, 0), (-1, -1), "Vera", 9),
                    ("FONT", (0, 0), (-1, 0), "VeraBold", 9),
                    ("TEXTCOLOR", (0, 0), (-1, -1), HexColor(INK)),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [HexColor("#F4F6FC"), HexColor("#FFFFFF")],
                    ),
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor("#E6E8FF")),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("LEADING", (0, 0), (-1, -1), 14),
                ]
            )
        )
        story.append(item)

    r = record.result
    skills = r["skills"]
    line(record.role, 19, True)
    line(f"{name}   /   {record.filename}   /   {record.created:%d %b %Y} UTC")
    line(f"ATS estimate    {record.score} / 100", 17, True, BLUE)
    table(
        [["Score breakdown", "Points", "Available"]]
        + [[f["name"], f["points"], f["weight"]] for f in r["factors"]],
        [303, 100, 100],
    )
    line("Skills", 14, True, BLUE)
    for title, key in [
        ("Requested", "required"),
        ("Preferred", "preferred"),
        ("Matching", "matching"),
        ("Missing", "missing"),
    ]:
        line(title + "  -  " + (", ".join(skills[key]) or "None detected"))
    line(
        "Partial  -  "
        + (
            ", ".join(f"{k} (related: {v})" for k, v in skills["partial"].items())
            or "None"
        )
    )
    for group, names in skills["detected"].items():
        line(group + "  -  " + ", ".join(names))
    line("Recommendations", 14, True, BLUE)
    for priority, tips in r["tips"].items():
        if tips:
            line(priority, 10, True)
            for tip in tips:
                line("- " + tip)
    story.append(PageBreak())
    line(f"Keyword coverage    {r['coverage']}%", 15, True, BLUE)
    table(
        [["Keyword", "Job mentions", "Resume mentions"]]
        + [[k["term"], k["job"], k["count"]] for k in r["keywords"]],
        [283, 105, 115],
    )
    line("Resume sections", 14, True, BLUE)
    table([["Section", "Status"]] + list(r["sections"].items()), [300, 203])
    line("Readability checks", 14, True, BLUE)
    for label, ok in r["checks"].items():
        line(("Pass" if ok else "Review") + "   /   " + label)
    doc.build(story, onFirstPage=page, onLaterPages=page)
    out.seek(0)
    return out
