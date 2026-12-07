# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Write a CV as Markdown, DOCX and PDF with one clean, single-column, ATS-safe layout:
standard headings, real text (no images, tables, columns, headers/footers or text boxes), one font."""

from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape

HEADINGS = {"summary": "Summary", "skills": "Skills", "experience": "Experience", "projects": "Projects",
            "education": "Education", "certifications": "Certifications", "languages": "Languages"}


def contact_line(cv: dict) -> str:
    c = cv.get("contact", {})
    return " | ".join(x for x in (c.get("location"), c.get("phone"), c.get("email"), c.get("linkedin"),
                                  c.get("github"), c.get("website")) if x)


def dates(j: dict) -> str:
    return " – ".join(x for x in (j.get("start"), j.get("end")) if x)


def to_markdown(cv: dict) -> str:
    c = cv.get("contact", {})
    out = [f"# {c.get('name', '')}"]
    if cv.get("headline"):
        out.append(cv["headline"])
    out.append(contact_line(cv))
    if cv.get("summary"):
        out += ["", f"## {HEADINGS['summary']}", cv["summary"]]
    if cv.get("skill_groups"):
        out += ["", f"## {HEADINGS['skills']}"] + [f"- **{g}:** {', '.join(i)}" for g, i in cv["skill_groups"].items()]
    elif cv.get("skills"):
        out += ["", f"## {HEADINGS['skills']}", ", ".join(cv["skills"])]
    if cv.get("experience"):
        out += ["", f"## {HEADINGS['experience']}"]
        for j in cv["experience"]:
            head = " | ".join(x for x in (j.get("title"), j.get("company"), j.get("location"), dates(j)) if x)
            out += ["", f"### {head}"] + [f"- {b}" for b in j.get("bullets", [])]
    if cv.get("projects"):
        out += ["", f"## {HEADINGS['projects']}"]
        for p in cv["projects"]:
            tech = f" ({', '.join(p['tech'])})" if p.get("tech") else ""
            ctx = f" | {p['context']}" if p.get("context") else ""
            out += ["", f"### {p.get('name', '')}{tech}{ctx}"] + [f"- {b}" for b in p.get("bullets", [])]
    if cv.get("education"):
        out += ["", f"## {HEADINGS['education']}"] + [f"- {e.get('text') or e.get('degree', '')}" for e in cv["education"]]
    for key in ("certifications", "languages"):
        if cv.get(key):
            out += ["", f"## {HEADINGS[key]}", ", ".join(cv[key])]
    return "\n".join(out).strip() + "\n"


def to_text(cv: dict) -> str:
    md = to_markdown(cv)
    return re.sub(r"^#+\s*|\*\*", "", md, flags=re.M)


def _rtl(text: str) -> bool:
    return bool(re.search(r"[֐-ࣿ]", text or ""))


def to_docx(cv: dict) -> bytes:
    from docx import Document  # noqa: PLC0415
    from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: PLC0415
    from docx.oxml.ns import qn  # noqa: PLC0415
    from docx.shared import Pt  # noqa: PLC0415

    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    for sec in d.sections:
        sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Pt(54)

    def para(text: str, bold=False, size=None, style=None, space_after=2):
        p = d.add_paragraph(style=style)
        r = p.add_run(text)
        r.bold = bold
        if size:
            r.font.size = Pt(size)
        p.paragraph_format.space_after = Pt(space_after)
        if _rtl(text):
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p._p.get_or_add_pPr().append(p._p.makeelement(qn("w:bidi"), {}))
        return p

    def heading(text: str):
        p = para(text.upper(), bold=True, size=11.5, space_after=3)
        p.paragraph_format.space_before = Pt(8)

    c = cv.get("contact", {})
    para(c.get("name", ""), bold=True, size=18, space_after=1)
    if cv.get("headline"):
        para(cv["headline"], size=11)
    para(contact_line(cv), size=9.5, space_after=6)
    if cv.get("summary"):
        heading(HEADINGS["summary"])
        para(cv["summary"])
    if cv.get("skill_groups") or cv.get("skills"):
        heading(HEADINGS["skills"])
        if cv.get("skill_groups"):
            for g, items in cv["skill_groups"].items():
                p = para("")
                p.add_run(f"{g}: ").bold = True
                p.add_run(", ".join(items))
        else:
            para(", ".join(cv["skills"]))
    if cv.get("experience"):
        heading(HEADINGS["experience"])
        for j in cv["experience"]:
            p = para("", space_after=1)
            p.paragraph_format.space_before = Pt(4)
            p.add_run(j.get("title", "")).bold = True
            rest = " | ".join(x for x in (j.get("company"), j.get("location"), dates(j)) if x)
            if rest:
                p.add_run(f" | {rest}")
            for b in j.get("bullets", []):
                para(b, style="List Bullet", space_after=1)
    if cv.get("projects"):
        heading(HEADINGS["projects"])
        for pr in cv["projects"]:
            p = para("", space_after=1)
            p.add_run(pr.get("name", "")).bold = True
            extra = ", ".join(pr.get("tech", []))
            if extra:
                p.add_run(f" ({extra})")
            if pr.get("context"):
                p.add_run(f" | {pr['context']}")
            for b in pr.get("bullets", []):
                para(b, style="List Bullet", space_after=1)
    if cv.get("education"):
        heading(HEADINGS["education"])
        for e in cv["education"]:
            para(e.get("text") or e.get("degree", ""))
    for key in ("certifications", "languages"):
        if cv.get(key):
            heading(HEADINGS[key])
            para(", ".join(cv[key]))
    d.core_properties.title = f"{c.get('name', '')} CV"
    d.core_properties.author = c.get("name", "")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def to_pdf(cv: dict) -> bytes:
    from reportlab.lib.enums import TA_LEFT  # noqa: PLC0415
    from reportlab.lib.pagesizes import A4  # noqa: PLC0415
    from reportlab.lib.styles import ParagraphStyle  # noqa: PLC0415
    from reportlab.lib.units import mm  # noqa: PLC0415
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer  # noqa: PLC0415

    base = ParagraphStyle("b", fontName="Helvetica", fontSize=9.8, leading=12.6, alignment=TA_LEFT)
    name = ParagraphStyle("n", parent=base, fontName="Helvetica-Bold", fontSize=17, leading=21)
    sub = ParagraphStyle("s", parent=base, fontSize=10.5, leading=13)
    small = ParagraphStyle("c", parent=base, fontSize=9, leading=11.5)
    head = ParagraphStyle("h", parent=base, fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=8,
                          spaceAfter=3)
    role = ParagraphStyle("r", parent=base, spaceBefore=4, spaceAfter=1)
    e = escape
    c = cv.get("contact", {})
    story = [Paragraph(e(c.get("name", "")), name)]
    if cv.get("headline"):
        story.append(Paragraph(e(cv["headline"]), sub))
    story += [Paragraph(e(contact_line(cv)), small), Spacer(1, 4)]

    def bullets(items):
        return ListFlowable([ListItem(Paragraph(e(b), base), leftIndent=10, value="•") for b in items],
                            bulletType="bullet", start="•", leftIndent=10, bulletFontSize=8)

    if cv.get("summary"):
        story += [Paragraph(HEADINGS["summary"].upper(), head), Paragraph(e(cv["summary"]), base)]
    if cv.get("skill_groups"):
        story.append(Paragraph(HEADINGS["skills"].upper(), head))
        story += [Paragraph(f"<b>{e(g)}:</b> {e(', '.join(i))}", base) for g, i in cv["skill_groups"].items()]
    elif cv.get("skills"):
        story += [Paragraph(HEADINGS["skills"].upper(), head), Paragraph(e(", ".join(cv["skills"])), base)]
    if cv.get("experience"):
        story.append(Paragraph(HEADINGS["experience"].upper(), head))
        for j in cv["experience"]:
            rest = " | ".join(x for x in (j.get("company"), j.get("location"), dates(j)) if x)
            story.append(Paragraph(f"<b>{e(j.get('title', ''))}</b>" + (f" | {e(rest)}" if rest else ""), role))
            if j.get("bullets"):
                story.append(bullets(j["bullets"]))
    if cv.get("projects"):
        story.append(Paragraph(HEADINGS["projects"].upper(), head))
        for p in cv["projects"]:
            tech = f" ({e(', '.join(p['tech']))})" if p.get("tech") else ""
            ctx = f" | {e(p['context'])}" if p.get("context") else ""
            story.append(Paragraph(f"<b>{e(p.get('name', ''))}</b>{tech}{ctx}", role))
            if p.get("bullets"):
                story.append(bullets(p["bullets"]))
    if cv.get("education"):
        story.append(Paragraph(HEADINGS["education"].upper(), head))
        story += [Paragraph(e(x.get("text") or x.get("degree", "")), base) for x in cv["education"]]
    for key in ("certifications", "languages"):
        if cv.get(key):
            story += [Paragraph(HEADINGS[key].upper(), head), Paragraph(e(", ".join(cv[key])), base)]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm,
                            bottomMargin=15 * mm, title=f"{c.get('name', '')} CV", author=c.get("name", ""))
    doc.build(story)
    return buf.getvalue()


def ats_check(pdf: bytes, cv: dict, keywords: list[str]) -> dict:
    """Read the PDF back the way an ATS would (text extraction) and check what survived."""
    from pypdf import PdfReader  # noqa: PLC0415

    from .. import vocab  # noqa: PLC0415

    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
    low = " ".join(text.split()).lower()
    c = cv.get("contact", {})
    checks = {
        "email": bool(c.get("email")) and c["email"].lower() in low.replace(" ", ""),
        "phone": not c.get("phone") or re.sub(r"\D", "", c["phone"])[-6:] in re.sub(r"\D", "", low),
        "name": bool(c.get("name")) and c["name"].lower() in low,
        "headings": all(h.lower() in low for k, h in HEADINGS.items() if cv.get(k) or
                        (k == "skills" and cv.get("skill_groups"))),
    }
    found = [k for k in keywords if vocab.contains(text, k)]
    pages = len(PdfReader(io.BytesIO(pdf)).pages)
    ok = all(checks.values())
    return {"ok": ok, "checks": checks, "keywords_found": found, "keywords_missing": [k for k in keywords if k not in found],
            "pages": pages, "chars": len(text)}
