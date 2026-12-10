"""Prepare a tailored application for one logged job.

  prepare.py start <id>   -> creates applications/<id>_<company>_<title>/ with job.json and a copy of
                             cv/master.json as cv.json (to be tailored), plus an empty cover_letter.txt
  prepare.py build <id>   -> builds CV (DOCX+PDF) from cv.json and the cover letter (DOCX+PDF) from
                             cover_letter.txt, runs safety checks, records files in the log, status=prepared

Tailoring rules (enforced by check_facts): the tailored CV may reorder, re-word and drop content, but every
job (title, company, dates) must exist in the master CV, and no new employer, title or date may appear.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import applog
import build_cv

ROOT = Path(__file__).parent
MASTER = json.loads((ROOT / "cv" / "master.json").read_text(encoding="utf-8"))


def folder(jid):
    row = next((r for r in applog.rows() if r["id"] == str(jid)), None)
    if not row:
        raise SystemExit(f"No job {jid} in log")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", f'{row["company"]}_{row["title"]}')[:60].strip("-")
    return ROOT / "applications" / f"{jid}_{slug}", row


STOP = set("the and for with that this from your you our are will have has into across their they them about more than what when where which while who how all any can not but its it's".split())


IC_FAMILIES = ("ai_ic", "swe_ic", "security_ic", "data_ic", "platform_ic", "arch_ic")
# Competency order for hands-on roles: lead with what the role does day to day.
IC_ORDER = {
    "security_ic": ["Security & Compliance", "Cloud & DevOps", "Stack", "Architecture", "AI / ML", "Leadership"],
    "data_ic": ["Stack", "AI / ML", "Cloud & DevOps", "Architecture", "Security & Compliance", "Leadership"],
    "platform_ic": ["Cloud & DevOps", "Stack", "Architecture", "Security & Compliance", "AI / ML", "Leadership"],
    "arch_ic": ["Architecture", "AI / ML", "Cloud & DevOps", "Stack", "Security & Compliance", "Leadership"],
}
HANDS_ON = re.compile(r"\b(built|build|shipped|wrote|coded|implemented|re-?platformed|architected|designed|migrat\w*|load testing|automated tests|ci/cd|webhooks?|api|workers|django|react|fastapi|python|typescript|sql|aws|gcp|kubernetes|terraform|docker|models?|pipelines?)\b", re.I)
PEOPLE = re.compile(r"\b(hired|hiring|team of|reporting to|coaching|stakeholders?|led the company|go-to-market|pricing)\b", re.I)


def family(title):
    t = title.lower()
    lead = re.search(r"\b(manager|head|director|vp|chief|cto|team lead|engineering lead|strategist)\b", t)
    if re.search(r"technical (program|project)? ?manager|program(me)? manager", t):
        return "tpm"
    if not lead:
        if re.search(r"secur|appsec|detection|threat|incident response", t) and re.search(r"engineer|architect|analyst", t):
            return "security_ic"
        if re.search(r"\b(ai|ml|llm|genai|generative ai|machine learning|applied ai)\b.*(engineer|developer)|forward deployed", t):
            return "ai_ic"
        if re.search(r"data (engineer|scientist)|analytics engineer|data platform engineer|\bdata scien", t):
            return "data_ic"
        if re.search(r"platform engineer|cloud engineer|\bsre\b|site reliability|devops|infrastructure engineer", t):
            return "platform_ic"
        if re.search(r"architect", t):
            return "arch_ic"
        if re.search(r"(engineer|developer)\b", t):
            return "swe_ic"
    if re.search(r"technical (program|project)? ?manager|program manager", t):
        return "tpm"
    if re.search(r"\b(chief|cto|vp|vice president|head|founder)\b", t):
        return "exec"
    return "manager"


def tailor(cv, job):
    """Re-position the master CV for one job without changing facts:
    role-family headline/summary, competency groups and bullets reordered by overlap with the ad."""
    fam = family(job.get("title", ""))
    cv["headline"] = cv.get("headline_variants", {}).get(fam, cv["headline"])
    if fam in IC_FAMILIES:
        cv["summary"] = cv["summary_variants"].get(fam, cv["summary_variants"]["ic"])
    elif fam == "tpm":
        cv["summary"] = cv["summary_variants"]["tpm"]
    ad = set(re.findall(r"[a-z][a-z0-9+#./-]{2,}", (job.get("title", "") + " " + job.get("description", "")).lower())) - STOP
    overlap = lambda text: len(set(re.findall(r"[a-z][a-z0-9+#./-]{2,}", text.lower())) & ad)
    if fam in IC_FAMILIES:  # hands-on roles: lead with the stack, then build work before people work
        order = IC_ORDER.get(fam, ["Stack", "AI / ML", "Cloud & DevOps", "Architecture", "Security & Compliance", "Leadership"])
        cv["competencies"].sort(key=lambda c: order.index(c[0]) if c[0] in order else 99)
        score = lambda b: overlap(b) + 3 * len(set(m.lower() for m in HANDS_ON.findall(b))) - 4 * bool(PEOPLE.search(b))
        for j in cv["experience"]:
            j["bullets"] = sorted(j["bullets"], key=lambda b: -score(b))
    else:
        for j in cv["experience"]:
            first, rest = j["bullets"][:1], j["bullets"][1:]  # keep the scope bullet first
            j["bullets"] = first + sorted(rest, key=lambda b: -overlap(b))
    cv.pop("headline_variants", None); cv.pop("summary_variants", None)
    return cv, fam


def start(jid):
    d, row = folder(jid)
    d.mkdir(parents=True, exist_ok=True)
    src = ROOT / "jobs" / f"{jid}.json"
    job = json.loads(src.read_text(encoding="utf-8")) if src.exists() else row
    (d / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    if not (d / "cv.json").exists():
        cv, fam = tailor(json.loads(json.dumps(MASTER)), job)
        (d / "cv.json").write_text(json.dumps(cv, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Tailored as '{fam}': {cv['headline']}")
    (d / "cover_letter.txt").touch()
    print(d)


def check_facts(cv):
    """Block invented roles: each job's company/dates must match a master job; titles may only gain/lose wording."""
    master = {(j["company"], j["dates"]): j for j in MASTER["experience"]}
    problems = []
    for j in cv["experience"]:
        m = master.get((j["company"], j["dates"]))
        if not m:
            problems.append(f'Unknown job: {j["company"]} {j["dates"]}')
        elif j["title"] != m["title"]:
            problems.append(f'Title changed: "{m["title"]}" -> "{j["title"]}"')
    if cv["name"] != MASTER["name"] or cv["contact"] != MASTER["contact"]:
        problems.append("Name/contact differ from master")
    if cv["education"] != MASTER["education"]:
        problems.append("Education differs from master")
    return problems


def build_letter(text, cv, docx_path, pdf_path):
    from docx import Document
    from docx.shared import Pt, Cm
    paras = [p.strip() for p in text.strip().split("\n\n") if p.strip()]
    doc = Document()
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Cm(2); s.left_margin = s.right_margin = Cm(2.2)
    doc.styles["Normal"].font.name = "Calibri"; doc.styles["Normal"].font.size = Pt(11)
    h = doc.add_paragraph(); r = h.add_run(cv["name"]); r.bold = True; r.font.size = Pt(14)
    doc.add_paragraph(" | ".join(cv["contact"]))
    for p in paras:
        doc.add_paragraph(p).paragraph_format.space_after = Pt(8)
    doc.save(docx_path)

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    import html
    build_cv.register_fonts()
    body = ParagraphStyle("b", fontName="Cal", fontSize=11, leading=15, spaceAfter=8)
    f = [Paragraph(f"<b>{html.escape(cv['name'])}</b>", ParagraphStyle("n", fontName="Cal", fontSize=14, leading=18)),
         Paragraph(html.escape(" | ".join(cv["contact"])), ParagraphStyle("c", fontName="Cal", fontSize=10, leading=13)),
         Spacer(1, 10)] + [Paragraph(html.escape(p).replace("\n", "<br/>"), body) for p in paras]
    SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=22*mm, rightMargin=22*mm, topMargin=20*mm,
                      bottomMargin=20*mm, title=f'{cv["name"]} Cover Letter', author=cv["name"]).build(f)


def build(jid):
    d, row = folder(jid)
    cv = json.loads((d / "cv.json").read_text(encoding="utf-8"))
    problems = check_facts(cv)
    if problems:
        raise SystemExit("REFUSING TO BUILD (tailored CV changed facts):\n  " + "\n  ".join(problems))
    base = MASTER["name"].replace(" ", "_")
    build_cv.build_docx(cv, d / f"{base}_CV.docx")
    build_cv.build_pdf(cv, d / f"{base}_CV.pdf")
    files = {"cv_file": str(d / f"{base}_CV.pdf")}
    letter = (d / "cover_letter.txt").read_text(encoding="utf-8").strip()
    if letter:
        build_letter(letter, cv, d / f"{base}_Cover_Letter.docx", d / f"{base}_Cover_Letter.pdf")
        files["cover_letter_file"] = str(d / f"{base}_Cover_Letter.pdf")
    from pypdf import PdfReader
    pages = len(PdfReader(files["cv_file"]).pages)
    applog.update(jid, status="prepared", **files)
    print(f"Prepared {jid}: CV {pages} page(s)" + (", cover letter" if letter else ", no cover letter") + f"\n  {d}")


if __name__ == "__main__":
    cmd, jid = sys.argv[1], sys.argv[2]
    {"start": start, "build": build}[cmd](jid)
