"""Build ATS-friendly CV files (DOCX + PDF) from a JSON CV.

Usage: .venv/Scripts/python build_cv.py [cv/master.json] [output_basename]
Single column, standard section headings, no tables/images/text boxes,
contact details in the body (not the page header) so ATS parsers read them.
"""
import html
import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Cm, RGBColor

ROOT = Path(__file__).parent
FONT = "Calibri"


def para(doc, text="", size=10.5, bold=False, italic=False, align=None, after=2, before=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after, pf.space_before = Pt(after), Pt(before)
    if align:
        p.alignment = align
    if text:
        r = p.add_run(text)
        r.bold, r.italic, r.font.size, r.font.name = bold, italic, Pt(size), FONT
    return p


def heading(doc, text):
    p = para(doc, text.upper(), size=12, bold=True, before=8, after=3)
    p.runs[0].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)


def build_docx(cv, out):
    doc = Document()
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Cm(1.6)
        s.left_margin = s.right_margin = Cm(1.9)
    doc.styles["Normal"].font.name = FONT
    doc.styles["Normal"].font.size = Pt(10.5)

    para(doc, cv["name"].upper(), size=18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=1)
    para(doc, cv["headline"], size=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=1)
    para(doc, " | ".join(cv["contact"]), size=10, align=WD_ALIGN_PARAGRAPH.CENTER, after=4)

    heading(doc, "Professional Summary")
    para(doc, cv["summary"], after=2)

    heading(doc, "Core Competencies")
    for label, items in cv["competencies"]:
        p = para(doc, after=1)
        r = p.add_run(f"{label}: "); r.bold = True; r.font.size = Pt(10)
        r = p.add_run(items); r.font.size = Pt(10)

    heading(doc, "Professional Experience")
    for job in cv["experience"]:
        p = para(doc, before=5, after=0)
        r = p.add_run(job["title"]); r.bold = True; r.font.size = Pt(11)
        para(doc, f'{job["company"]} | {job["location"]} | {job["dates"]}', size=10.5, after=1)
        if job.get("note"):
            para(doc, job["note"], size=10, italic=True, after=1)
        for b in job["bullets"]:
            bp = doc.add_paragraph(style="List Bullet")
            bp.paragraph_format.space_after = Pt(1)
            r = bp.add_run(b); r.font.size = Pt(10.5)
    if cv.get("earlier_career"):
        p = para(doc, before=5)
        r = p.add_run("Earlier career: "); r.bold = True
        p.add_run(cv["earlier_career"])

    heading(doc, "Education & Certifications")
    for e in cv["education"]:
        bp = doc.add_paragraph(e, style="List Bullet"); bp.paragraph_format.space_after = Pt(1)
    p = para(doc, before=2)
    r = p.add_run("Certifications: "); r.bold = True
    p.add_run(cv["certifications"])

    if cv.get("publications"):
        heading(doc, "Publications")
        for pub in cv["publications"]:
            bp = doc.add_paragraph(pub, style="List Bullet"); bp.paragraph_format.space_after = Pt(1)
    doc.save(out)


def register_fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "Cal" in pdfmetrics.getRegisteredFontNames():
        return
    # Calibri on Windows; Carlito (metric-compatible) or Liberation Sans on Linux/macOS.
    candidates = [
        (Path(r"C:\Windows\Fonts"), ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf")),
        (Path("/usr/share/fonts/truetype/crosextra"), ("Carlito-Regular.ttf", "Carlito-Bold.ttf", "Carlito-Italic.ttf", "Carlito-BoldItalic.ttf")),
        (Path("/usr/share/fonts/truetype/liberation"), ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationSans-Italic.ttf", "LiberationSans-BoldItalic.ttf")),
        (Path("/Library/Fonts"), ("Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf", "Arial Bold Italic.ttf")),
    ]
    fonts, files = next(((d, f) for d, f in candidates if all((d / x).exists() for x in f)), (None, None))
    if not fonts:
        raise SystemExit("No Calibri/Carlito/Liberation Sans/Arial fonts found; install one or edit register_fonts().")
    for name, file in zip(("Cal", "Cal-B", "Cal-I", "Cal-BI"), files):
        pdfmetrics.registerFont(TTFont(name, str(fonts / file)))
    pdfmetrics.registerFontFamily("Cal", normal="Cal", bold="Cal-B", italic="Cal-I", boldItalic="Cal-BI")


def build_pdf(cv, pdf_path):
    """Text-based PDF (selectable, no ligatures/images) so ATS parsers read it cleanly."""
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, HRFlowable

    register_fonts()
    navy = HexColor("#1F3A5F")
    S = lambda name, **kw: ParagraphStyle(name, **{"fontName": "Cal", "fontSize": 10.5, "leading": 12.9, **kw})
    body, small = S("b"), S("s", fontSize=10, leading=12.5)
    name_s = S("n", fontName="Cal-B", fontSize=18, leading=22, alignment=TA_CENTER)
    head_s = S("h", fontName="Cal-B", fontSize=11, leading=14, alignment=TA_CENTER)
    cont_s = S("c", fontSize=10, alignment=TA_CENTER)
    sec_s = S("sec", fontName="Cal-B", fontSize=12, leading=15, textColor=navy, spaceBefore=8)
    title_s = S("t", fontName="Cal-B", fontSize=11, leading=14, spaceBefore=6)
    note_s = S("note", fontName="Cal-I", fontSize=10, leading=12.5)
    e = html.escape

    def bullets(items):
        return ListFlowable([ListItem(Paragraph(e(i), body), leftIndent=12, value="•") for i in items],
                            bulletType="bullet", start="•", leftIndent=12, bulletFontName="Cal")

    def section(t):
        return [Paragraph(t.upper(), sec_s), HRFlowable(width="100%", thickness=0.8, color=navy, spaceAfter=3)]

    f = [Paragraph(e(cv["name"].upper()), name_s), Paragraph(e(cv["headline"]), head_s),
         Paragraph(e(" | ".join(cv["contact"])), cont_s), Spacer(1, 4)]
    f += section("Professional Summary") + [Paragraph(e(cv["summary"]), body)]
    f += section("Core Competencies")
    f += [Paragraph(f"<b>{e(l)}:</b> {e(i)}", small) for l, i in cv["competencies"]]
    f += section("Professional Experience")
    for j in cv["experience"]:
        f.append(Paragraph(e(j["title"]), title_s))
        f.append(Paragraph(e(f'{j["company"]} | {j["location"]} | {j["dates"]}'), body))
        if j.get("note"):
            f.append(Paragraph(e(j["note"]), note_s))
        f.append(bullets(j["bullets"]))
    if cv.get("earlier_career"):
        f += [Spacer(1, 5), Paragraph(f"<b>Earlier career:</b> {e(cv['earlier_career'])}", body)]
    f += section("Education & Certifications") + [bullets(cv["education"]),
                                                   Paragraph(f"<b>Certifications:</b> {e(cv['certifications'])}", body)]
    if cv.get("publications"):
        f += section("Publications") + [bullets(cv["publications"])]
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=16*mm, rightMargin=16*mm,
                            topMargin=13*mm, bottomMargin=13*mm, title=f'{cv["name"]} CV', author=cv["name"])
    doc.build(f)


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "cv" / "master.json"
    cv = json.loads(src.read_text(encoding="utf-8"))
    base = sys.argv[2] if len(sys.argv) > 2 else cv["name"].replace(" ", "_") + "_CV"
    out_dir = ROOT / "output"; out_dir.mkdir(exist_ok=True)
    build_docx(cv, out_dir / f"{base}.docx")
    build_pdf(cv, out_dir / f"{base}.pdf")
    print("Built:", out_dir / f"{base}.docx", "and", out_dir / f"{base}.pdf")
