# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Rule-based CV parser: text -> master CV (a dict saved as master_cv.json).

It never invents anything: every value is a piece of the CV text. What it cannot place goes to `other`, and the
user confirms the result in `forsa init` or the dashboard. Works for any profession and most single- or two-column
CV layouts exported as text PDF or DOCX.
"""

from __future__ import annotations

import datetime as dt
import re

from .. import vocab

SECTIONS = {
    "summary": ("summary", "professional summary", "profile", "about", "about me", "objective", "career objective",
                "professional profile", "executive summary", "overview"),
    "skills": ("skills", "technical skills", "core skills", "core technical skills", "key skills", "competencies",
               "core competencies", "technologies", "tech stack", "tools", "skills & tools", "areas of expertise",
               "expertise"),
    "experience": ("experience", "work experience", "professional experience", "employment", "employment history",
                   "work history", "career history", "relevant experience", "positions"),
    "projects": ("projects", "selected projects", "key projects", "personal projects", "side projects", "portfolio"),
    "education": ("education", "education & certifications", "education and certifications", "academic background",
                  "qualifications", "education & training"),
    "certifications": ("certifications", "certificates", "licenses", "licenses & certifications", "courses",
                       "training", "certifications & courses"),
    "languages": ("languages", "language skills"),
    "awards": ("awards", "honors", "achievements", "honours"),
    "volunteering": ("volunteering", "volunteer experience", "volunteer"),
    "publications": ("publications",),
    "interests": ("interests", "hobbies"),
}
_HEADINGS = {h: k for k, hs in SECTIONS.items() for h in hs}
_BULLET = re.compile(r"^\s*([•●▪◦‣∙·\-–*■□➢►✓]|\d{1,2}[.)])\s+")
_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_DATE = rf"(?:{_MONTH}\.?\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}}-\d{{2}}|\d{{4}})"
_RANGE = re.compile(rf"({_DATE})\s*(?:-|–|—|to|until)\s*({_DATE}|present|current|now|today|ongoing)", re.I)
_SINGLE_YEAR = re.compile(r"\b(19[6-9]\d|20[0-4]\d)\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<![\w/])\+?\d[\d\s().-]{7,}\d")
LINKEDIN = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[A-Za-z0-9_%-]+/?", re.I)
GITHUB = re.compile(r"(?:https?://)?github\.com/[A-Za-z0-9_-]+/?", re.I)
URL = re.compile(r"(?:https?://|www\.)[^\s|,]+", re.I)
_SPLIT = re.compile(r"\s+\|\s+|\s+[—–]\s+|\s+·\s+|\t+")


def _heading(line: str) -> str | None:
    t = re.sub(r"[^\w&/ ]", "", line).strip().lower()
    t = " ".join(t.split())
    if not t or len(t) > 40:
        return None
    if t in _HEADINGS:
        return _HEADINGS[t]
    return None


def _month_index(s: str) -> int:
    m = re.match(_MONTH, s.lower())
    if not m:
        return 1
    return ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(m.group(0)[:3]) + 1


def parse_date(s: str, end: bool = False) -> tuple[int, int] | None:
    s = s.strip().lower()
    if s in ("present", "current", "now", "today", "ongoing"):
        d = dt.date.today()
        return d.year, d.month
    m = re.search(r"(\d{4})", s)
    if not m:
        return None
    year = int(m.group(1))
    if re.match(_MONTH, s):
        return year, _month_index(s)
    m2 = re.match(r"(\d{1,2})/(\d{4})", s) or re.match(r"\d{4}-(\d{2})", s)
    if m2:
        return year, int(m2.group(1))
    return year, 12 if end else 1


def _lines(text: str) -> list[str]:
    text = text.replace("\r", "").replace(" ", " ").replace("", "•")
    return [ln.rstrip() for ln in text.split("\n")]


def _join_wrapped(lines: list[str]) -> list[str]:
    """Undo PDF line wrapping: a line continues the previous one when the previous was cut near the full width
    without ending a sentence, or when it starts in lower case. Bullet markers always start a new item."""
    widths = sorted(len(ln) for ln in lines if ln.strip())
    full = widths[int(len(widths) * 0.9)] if widths else 100
    items: list[str] = []
    last = ""  # the previous PHYSICAL line (items may already hold several)
    for raw in lines:
        ln = raw.strip()
        if not ln:
            continue
        bullet = bool(_BULLET.match(ln))
        ln = _BULLET.sub("", ln)
        if items and not bullet:
            cut = len(last) >= 0.72 * full and not re.search(r"[.!?:;]$", last)
            labelled = re.match(r"^[A-Z][\w &/]{1,30}:\s", ln)  # "Cloud & DevOps: ..." starts a new item
            if not labelled and (cut or (ln[0].islower() and not re.search(r"[.!?]$", last)) or ln[0] in "(&,"):
                items[-1] = f"{items[-1]} {ln}"
                last = ln
                continue
        items.append(ln)
        last = ln
    return items


def _contact(head: list[str]) -> tuple[dict, str]:
    text = "\n".join(head)
    c: dict[str, str] = {}
    if m := EMAIL.search(text):
        c["email"] = m.group(0)
    if m := LINKEDIN.search(text):
        c["linkedin"] = m.group(0).rstrip("/")
    if m := GITHUB.search(text):
        c["github"] = m.group(0).rstrip("/")
    for m in PHONE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if 8 <= len(digits) <= 15 and not _RANGE.search(m.group(0)):
            c["phone"] = " ".join(m.group(0).split())
            break
    other = [u for u in URL.findall(text) if "linkedin" not in u.lower() and "github" not in u.lower()]
    if other:
        c["website"] = other[0]
    name, headline = "", ""
    for ln in head:
        parts = [p.strip() for p in re.split(r"\s*\|\s*|\s{3,}", ln) if p.strip()]
        for p in parts:
            if EMAIL.search(p) or LINKEDIN.search(p) or GITHUB.search(p) or URL.search(p):
                continue
            if PHONE.fullmatch(p) or (PHONE.search(p) and len(re.sub(r"\D", "", p)) >= 8 and len(p) < 25):
                continue
            if "location" not in c and re.fullmatch(r"[A-Z][\w .'-]+,\s*[A-Z][\w .'-]+", p) and len(p) < 50:
                c["location"] = p
                continue
            if not name and 1 < len(p.split()) <= 5 and not any(ch.isdigit() for ch in p):
                name = p.title() if p.isupper() else p
                continue
            if name and not headline and len(p) > 3:
                headline = ln.strip() if ln.strip() != name else p
                break
    c["name"] = name
    return c, headline


def _split_list(s: str) -> list[str]:
    """'Java, Spring (Boot, MVC) · SQL' -> ['Java', 'Spring (Boot, MVC)', 'SQL'] (commas inside brackets kept)."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if depth == 0 and (ch in ",;·•|" or (ch == "/" and cur.endswith(" "))):
            if cur.strip():
                out.append(cur.strip())
            cur = ""
            continue
        cur += ch
    if cur.strip():
        out.append(cur.strip())
    out = [re.sub(r"^(and|or|&)\s+", "", o.strip(" .")) for o in out]
    return [x for x in out if x and len(x) < 120]


def _skills(items: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    groups: dict[str, list[str]] = {}
    flat: list[str] = []
    for it in items:
        group, _, rest = it.partition(":") if ":" in it[:40] else ("", "", it)
        rest = re.sub(r"\b[A-Z][a-zA-Z]+\s+[—–-]\s+", "", rest)  # "Relational — PostgreSQL" -> "PostgreSQL"
        names = []
        for s in _split_list(rest):
            base = re.sub(r"\s*\(.*?\)", "", s).strip()
            inner = re.findall(r"\((.*?)\)", s)
            if base and len(base) < 50:
                names.append(base)
            for i in inner:
                names += [x for x in _split_list(i) if len(x) < 30]
        if group.strip():
            groups[group.strip()] = names
        flat += names
    return list(dict.fromkeys(flat)), groups


def _experience(items: list[str]) -> list[dict]:
    jobs: list[dict] = []
    for it in items:
        m = _RANGE.search(it)
        if m and len(it) < 200:
            head = (it[: m.start()] + it[m.end():]).strip(" |,–—-()")
            parts = [p.strip(" ,") for p in _SPLIT.split(head) if p.strip(" ,")]
            if len(parts) == 1 and " at " in parts[0]:
                parts = [p.strip() for p in parts[0].split(" at ", 1)]
            if len(parts) == 1 and "," in parts[0]:
                parts = [p.strip() for p in parts[0].split(",", 1)]
            if not parts and jobs and not jobs[-1]["start"]:
                jobs[-1].update(start=m.group(1), end=m.group(2))
                continue
            if len(parts) < 2 and jobs and not jobs[-1]["bullets"] and not jobs[-1]["start"]:
                jobs[-1].update(start=m.group(1), end=m.group(2))
                if parts:
                    jobs[-1]["location"] = parts[0]
                continue
            jobs.append({"title": parts[0] if parts else "", "company": parts[1] if len(parts) > 1 else "",
                         "location": parts[2] if len(parts) > 2 else "", "start": m.group(1), "end": m.group(2),
                         "bullets": []})
        elif not jobs or (len(it) < 90 and not re.search(r"[.!?]$", it) and _SPLIT.search(it) and not jobs[-1]["bullets"]
                          and jobs[-1]["start"]):
            parts = [p.strip() for p in _SPLIT.split(it) if p.strip()]
            jobs.append({"title": parts[0], "company": parts[1] if len(parts) > 1 else "",
                         "location": parts[2] if len(parts) > 2 else "", "start": "", "end": "", "bullets": []})
        else:
            jobs[-1]["bullets"].append(it)
    return [j for j in jobs if j["title"] or j["bullets"]]


def _projects(items: list[str]) -> list[dict]:
    out: list[dict] = []
    for it in items:
        is_head = len(it) < 130 and not re.search(r"[.!?]$", it) and (not out or out[-1]["bullets"] or _SPLIT.search(it))
        if is_head or not out:
            parts = [p.strip() for p in _SPLIT.split(it) if p.strip()]
            tech = []
            for br in re.findall(r"\(([^)]*)\)", it):
                tech += [x for x in _split_list(br) if len(x) < 30]
            out.append({"name": re.sub(r"\s*\(.*?\)", "", parts[0]).strip() if parts else it, "context":
                        ", ".join(re.sub(r"\s*\(.*?\)", "", p).strip() for p in parts[1:] if not p.startswith("(")),
                        "tech": tech, "bullets": []})
        else:
            out[-1]["bullets"].append(it)
    return out


def _education(items: list[str]) -> tuple[list[dict], list[str], list[str]]:
    edu, certs, langs = [], [], []
    for it in items:
        for seg in re.split(r"\s+·\s+(?=[A-Z][a-z]+:)|\s+(?=(?:Languages|Certifications|Certificates|Courses):)", it):
            seg = seg.strip()
            low = seg.lower()
            if low.startswith(("languages:", "language:")):
                langs += _split_list(seg.split(":", 1)[1])
            elif low.startswith(("certifications:", "certificates:", "courses:")):
                certs += _split_list(seg.split(":", 1)[1])
            elif seg:
                parts = [p.strip() for p in _SPLIT.split(seg) if p.strip()]
                years = _SINGLE_YEAR.findall(seg)
                edu.append({"degree": parts[0] if parts else seg, "school": parts[1] if len(parts) > 1 else "",
                            "location": parts[2] if len(parts) > 2 and not _SINGLE_YEAR.search(parts[2]) else "",
                            "year": years[-1] if years else "", "text": seg})
    return edu, certs, langs


def parse(text: str) -> dict:
    lines = _lines(text)
    sections: dict[str, list[str]] = {}
    head: list[str] = []
    current = None
    for ln in lines:
        h = _heading(ln)
        if h:
            current = h
            sections.setdefault(current, [])
            continue
        if current is None:
            if ln.strip():
                head.append(ln.strip())
        else:
            sections[current].append(ln)
    contact, headline = _contact(head[:6])
    cv: dict = {"contact": contact, "headline": headline, "summary": "", "skills": [], "skill_groups": {},
                "experience": [], "projects": [], "education": [], "certifications": [], "languages": [], "other": {}}
    for name, raw in sections.items():
        items = _join_wrapped(raw)
        if name == "summary":
            cv["summary"] = " ".join(items)
        elif name == "skills":
            cv["skills"], cv["skill_groups"] = _skills(items)
        elif name == "experience":
            cv["experience"] = _experience(items)
        elif name == "projects":
            cv["projects"] = _projects(items)
        elif name == "education":
            edu, certs, langs = _education(items)
            cv["education"], cv["certifications"], cv["languages"] = edu, cv["certifications"] + certs, langs
        elif name == "certifications":
            short = all(len(i) < 120 for i in items)
            cv["certifications"] += [c for it in items for c in _split_list(it)] if short else items
        elif name == "languages":
            cv["languages"] += [x for it in items for x in _split_list(it)]
        else:
            cv["other"][name] = items
    if not cv["summary"] and len(head) > 3:
        cv["summary"] = " ".join(h for h in head[3:] if len(h) > 60)
    # skills mentioned anywhere count too (the vocabulary finds them in bullets)
    found = vocab.find_skills(text, cv["skills"])
    cv["skills_found"] = [s for s in found if s not in {x.lower() for x in cv["skills"]}]
    cv["raw_text"] = text
    return cv


def total_years(cv: dict) -> float:
    """Years of experience from the date ranges, overlapping jobs counted once."""
    spans = []
    for j in cv.get("experience", []):
        a, b = parse_date(j.get("start", "")), parse_date(j.get("end", ""), end=True)
        if a and b:
            s, e = a[0] * 12 + a[1] - 1, b[0] * 12 + b[1]
            if e > s:
                spans.append((s, e))
    spans.sort()
    months, cur = 0, None
    for s, e in spans:
        if cur is None or s > cur[1]:
            if cur:
                months += cur[1] - cur[0]
            cur = [s, e]
        else:
            cur[1] = max(cur[1], e)
    if cur:
        months += cur[1] - cur[0]
    return round(months / 12, 1)
