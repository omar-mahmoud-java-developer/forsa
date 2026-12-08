# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""From a master CV to a proposed profile.md and search settings. Only facts found in the CV are used; anything
the CV does not say is left empty for the user to fill in (never guessed)."""

from __future__ import annotations

import re

from .. import vocab
from .parser import total_years

_SENIORITY = re.compile(r"^(senior|sr\.?|junior|jr\.?|lead|principal|staff|mid(?:-level)?)\s+", re.I)


GENERIC = {"unit", "integration", "testing", "design", "data", "api", "apis", "cloud", "security", "development",
           "indexing", "backend", "frontend", "web", "software", "programming", "communication", "teamwork"}


def skill_years(cv: dict, skill: str) -> float:
    """Years in jobs whose title or bullets mention the skill, overlaps counted once (0 when no job mentions it)."""
    jobs = [j for j in cv.get("experience", [])
            if vocab.contains(" ".join([j.get("title", "")] + j.get("bullets", [])), skill)
            or vocab.contains(" ".join([j.get("title", "")] + j.get("bullets", [])), vocab.canon(skill))]
    return total_years({"experience": jobs})


def all_skills(cv: dict) -> list[str]:
    seen, out = set(), []
    for s in cv.get("skills", []) + cv.get("skills_found", []):
        k = vocab.canon(s)
        if k and k not in seen and k not in GENERIC and len(k) <= 40 and not re.search(r"\d+%|^\d", k):
            seen.add(k)
            out.append(k)
    return out


_GENERIC = {"software engineer", "software developer", "developer", "engineer", "programmer",
            "software development engineer", "web developer"}


def _main_skill(text: str) -> str:
    """First skill named in `text`, spelled as written there ("Java" from "Java Backend Engineer")."""
    for skill in vocab.find_skills(text):
        m = vocab.term_re(skill).search(text)
        if m:
            return m.group(0)
    return ""


def target_titles(cv: dict) -> list[str]:
    """Job titles to search for, all taken from the CV: the headline and the last three jobs.

    A generic title ("Software Engineer") is narrowed with the main skill the CV leads with ("Java Software
    Engineer"), so the search does not fill up with unrelated stacks. Nothing is added that the CV does not say."""
    titles = []
    head = re.split(r"\s*[|·•—–-]\s+", cv.get("headline", "") or "")[0].strip()
    if head and len(head) < 60 and not vocab.find_skills(head) == [head.lower()]:
        titles.append(head)
    for j in cv.get("experience", [])[:3]:
        if j.get("title") and len(j["title"]) < 60:
            titles.append(j["title"])
    main = _main_skill(" ".join(titles[:2]) or "")
    out, seen = [], set()
    for t in titles:
        for variant in (t, _SENIORITY.sub("", t)):
            if variant.lower() in _GENERIC and main:
                variant = f"{main} {variant}"
            k = variant.lower()
            if k not in seen and len(variant) > 2:
                seen.add(k)
                out.append(variant)
    return out[:5]


def languages(cv: dict) -> list[str]:
    out = []
    for item in cv.get("languages", []):
        word = re.split(r"[\s(:-]", item.strip(), maxsplit=1)[0].lower()
        if word in vocab.LANGUAGES:
            out.append(word.capitalize())
    return list(dict.fromkeys(out))


def suggest(cv: dict) -> dict:
    """{"profile": {...fields}, "skills": {skill: years}, "config": {...partial config}, "notes": [...]}"""
    c = cv.get("contact", {})
    years = total_years(cv)
    skills = all_skills(cv)
    recent = " ".join(sum((j.get("bullets", []) + [j.get("title", "")] for j in cv.get("experience", [])[:2]), []))
    weights: dict[str, int] = {}
    for s in skills:
        w = 3
        if vocab.contains(recent, s):
            w = 6
        if vocab.contains(cv.get("headline", ""), s):
            w = 8
        weights[s] = w
    top = sorted(weights, key=lambda k: -weights[k])[:25]
    skill_years_map = {s: skill_years(cv, s) for s in top}
    loc = c.get("location", "")
    langs = languages(cv)
    notes = []
    if not cv.get("experience"):
        notes.append("no work experience section was found: check master_cv.json")
    if not years:
        notes.append("years of experience could not be computed from dates: set years_experience yourself")
    if not loc:
        notes.append("no location found: set it in profile.md and search.locations")
    profile = {"name": c.get("name", ""), "email": c.get("email", ""), "phone": c.get("phone", ""), "location": loc,
               "linkedin_url": ("https://" + c["linkedin"]) if c.get("linkedin", "").startswith("linkedin") else
               c.get("linkedin", ""), "headline": cv.get("headline", ""),
               "years_experience": f"{years:g}" if years else "", "languages": ", ".join(langs)}
    cfg = {
        "search": {"titles": target_titles(cv), "keywords": top[:5],
                   "locations": ([{"name": loc}] if loc else []) + [{"name": "Remote"}],
                   "work_modes": ["remote", "hybrid", "onsite"],
                   "seniority": {"min_years": max(0, int(years) - 2), "max_years": int(years) + 3 if years else 99}},
        "scoring": {"skills": {s: weights[s] for s in top}},
    }
    return {"profile": profile, "skills": skill_years_map, "config": cfg, "summary": cv.get("summary", ""),
            "notes": notes}


def profile_md(s: dict, answers: dict[str, str] | None = None) -> str:
    """Render profile.md. Empty values stay empty (you fill them); skills only with years the CV supports."""
    p = s["profile"]
    keys = ["name", "email", "phone", "location", "linkedin_url", "headline", "years_experience", "languages",
            "notice_period", "salary_expectation", "work_authorization", "requires_sponsorship", "open_to_relocation"]
    lines = ["# Your profile: the ONLY source for application answers. Generated from your CV by `forsa init`;",
             "# check every line. Empty values are things your CV does not say: fill them in or leave them empty.", ""]
    lines += [f"{k}: {p.get(k, '')}".rstrip() for k in keys]
    lines += ["", "## Summary", s.get("summary", "") or "", "", "## Skills",
              "<!-- years per skill, counted from the jobs in your CV that mention it -->"]
    lines += [f"- {k}: {v:g}" for k, v in s["skills"].items() if v]
    lines += ["", "## Answers"] + [f"- {k}: {v}" for k, v in (answers or {}).items()]
    return "\n".join(lines) + "\n"


def apply_config(cfg: dict, patch: dict) -> dict:
    for section, values in patch.items():
        for k, v in values.items():
            cfg[section][k] = v
    return cfg
