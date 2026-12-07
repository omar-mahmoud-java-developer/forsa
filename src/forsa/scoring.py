# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Explainable 0-100 fit score. Six factors, each 0..1, times a weight from config (defaults add to 100):

  title 25 · skills 35 · seniority 15 · location 15 · recency 5 · language 5

Every value comes from config.json (search.*, scoring.*) and profile.md (skills, years, languages): nothing about a
particular person or stack is in this file. The breakdown (points, max and reason per factor) is stored with the job.
"""

from __future__ import annotations

import re

from . import vocab
from .models import Job
from .normalize import days_old

_YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-|–|to)?\s*(?:\d{1,2})?\s*\+?\s*(?:years?|yrs)", re.I)
DEFAULT_WEIGHTS = {"title": 25, "skills": 35, "seniority": 15, "location": 15, "recency": 5, "language": 5}
_SENIOR_TITLE = re.compile(r"\b(principal|staff|head of|director|vp|vice president|chief|architect)\b", re.I)
_JUNIOR_TITLE = re.compile(r"\b(intern|internship|junior|graduate|trainee|entry.level|werkstudent)\b", re.I)
_STOP = {"and", "the", "for", "with", "of", "in", "a", "an", "to", "m", "f", "d", "w"}
_LANG_REQ = re.compile(r"(fluent|native|business[- ]level|proficien\w*|excellent|strong|good)\s+(?:command of\s+)?"
                       r"(?:written and spoken\s+)?([A-Z][a-z]+)|([A-Z][a-z]+)\s+(?:is\s+)?(?:required|mandatory|a must)"
                       r"|([A-Z][a-z]+)\s+\((?:C1|C2|B2|native|fluent)\)", re.I)
_NON_EN = {"german": (" und ", " wir ", " sie ", " mit ", " für ", " der ", " die ", " das "),
           "french": (" et ", " nous ", " vous ", " avec ", " pour ", " les ", " des "),
           "spanish": (" y ", " nosotros ", " con ", " para ", " los ", " las ", " del "),
           "dutch": (" en ", " wij ", " met ", " voor ", " het ", " een ", " van "),
           "portuguese": (" e ", " nós ", " com ", " para ", " os ", " das ", " uma ")}


def _contains(text: str, term: str) -> bool:
    return vocab.contains(text, term)


def required_years(description: str) -> int | None:
    """Highest plausible "N years" requirement in a description, or None."""
    found = [int(m.group(1)) for m in _YEARS.finditer(description or "") if int(m.group(1)) <= 20]
    return max(found) if found else None


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9+#.]+", s.lower()) if w not in _STOP and len(w) > 1}


def _title(job: Job, titles: list[str]) -> tuple[float, str]:
    if not titles:
        return 0.5, "no target titles set"
    if any(_contains(job.title, t) for t in titles):
        return 1.0, "title matches a target title"
    jw = _words(job.title)
    best, which = 0.0, ""
    for t in titles:
        tw = _words(t)
        if tw:
            r = len(jw & tw) / len(tw)
            if r > best:
                best, which = r, t
    if best >= 0.5:
        return 0.6 * best, f"title is close to '{which}'"
    return 0.0, "title does not match your target titles"


def user_skills(cfg: dict, profile=None) -> dict[str, float]:
    """Skill -> weight: scoring.skills from config, plus every profile skill (weight 1 unless configured)."""
    out = {vocab.canon(k): float(v) for k, v in cfg["scoring"]["skills"].items()}
    if profile is not None:
        for k in profile.skills:
            out.setdefault(vocab.canon(k), 1.0)
    return out


def _skills(text: str, mine: dict[str, float]) -> tuple[float, str, list[str], list[str]]:
    wanted = vocab.find_skills(text, list(mine))
    have = [s for s in wanted if s in mine]
    missing = [s for s in wanted if s not in mine]
    if not wanted:
        return 0.4, "the ad names no skills we recognise", [], []
    # share of the named skills you have, plus a small bonus for your most important skills (weight >= 6)
    ratio = len(have) / max(len(wanted), 2)
    ratio += min(0.2, 0.1 * sum(1 for s in have if mine[s] >= 6))
    reason = f"you have {len(have)} of {len(wanted)} skills named" + (f" ({', '.join(have[:6])})" if have else "")
    if missing:
        reason += f"; missing: {', '.join(missing[:6])}"
    return min(1.0, ratio), reason, have, missing


def _seniority(job: Job, cfg: dict, profile) -> tuple[float, str, int | None]:
    need = required_years(job.description)
    sen = cfg["search"]["seniority"]
    mine = profile.years if profile is not None and profile.years is not None else None
    cap = sen["max_years"] if mine is None else max(mine, 0) + 1
    title_pen = ""
    if _SENIOR_TITLE.search(job.title) and (mine is None or mine < 8) and sen["max_years"] < 10:
        title_pen = "title looks more senior than your range"
    if _JUNIOR_TITLE.search(job.title) and (sen["min_years"] >= 3 or (mine is not None and mine >= 3)):
        title_pen = "title looks junior for you"
    if need is None:
        score, why = 0.7, "no years requirement stated"
    elif need <= cap:
        score, why = 1.0, f"asks {need}+ years: fits"
    elif need <= cap + 2:
        score, why = 0.5, f"asks {need}+ years: a stretch"
    else:
        score, why = 0.0, f"asks {need}+ years: too senior"
    if need is not None and need < sen["min_years"] - 2:
        score, why = min(score, 0.5), f"asks only {need} years: may be too junior"
    if title_pen:
        score, why = min(score, 0.3), f"{why}; {title_pen}"
    return score, why, need


_LOCALS_ONLY = re.compile(
    r"security clearance|\bactive (?:sc|dv)\b|\b(?:sc|dv)[- ]clear|ts/sci|must be (?:a )?(?:us|u\.s\.|uk|eu) citizen|"
    r"citizenship (?:is )?required|green card holders?|only (?:candidates|applicants) (?:based|located|residing) in|"
    r"no (?:visa )?sponsorship|must (?:already )?(?:be based|reside|live) in", re.I)
_ANYWHERE = re.compile(r"\b(anywhere|worldwide|global|world ?wide|any location)\b", re.I)


def _location(job: Job, cfg: dict) -> tuple[float, str]:
    s = cfg["search"]
    modes = [m.lower() for m in s["work_modes"]]
    mode = (job.work_mode or "").lower()
    if mode and modes and mode not in modes:
        return 0.0, f"{mode} is not a work mode you want"
    terms = [str(x.get("name", x)) if isinstance(x, dict) else str(x) for x in s["locations"]]
    parts = [p.strip().lower() for t in terms for p in t.split(",") if p.strip() and p.strip().lower() != "remote"]
    loc = (job.location or "").lower()
    in_mine = any(p in loc for p in parts)
    m = _LOCALS_ONLY.search(f"{job.title}\n{job.description or ''}")
    if m and not in_mine:
        return 0.1, f"open to locals only ('{m.group(0)}')"
    if mode == "remote" and "remote" in modes:
        rest = re.sub(r"\b(remote|fully|100%|work from home|wfh)\b|[-–(),/|]", " ", loc).strip()
        restricted = bool(re.search(r"[a-z]{2,}", rest)) and not _ANYWHERE.search(loc)
        if restricted and terms and not in_mine:
            return 0.3, f"remote, but only for people in {job.location}"
        return 1.0, "remote, as you want"
    for t in terms:
        parts = [p.strip().lower() for p in t.split(",") if p.strip() and p.strip().lower() != "remote"]
        if parts and any(p in loc for p in parts):
            return 1.0, f"in {t}"
    if not loc:
        return 0.5, "location not stated"
    if not terms:
        return 0.7, "no target locations set"
    return 0.15, f"{job.location} is outside your locations"


def _recency(job: Job) -> tuple[float, str]:
    d = days_old(job.posted_at)
    if d is None:
        return 0.6, "posting date unknown"
    for limit, val in ((3, 1.0), (7, 0.8), (14, 0.6), (30, 0.3)):
        if d <= limit:
            return val, f"posted {d} day(s) ago"
    return 0.1, f"posted {d} days ago (old)"


def _language(job: Job, profile) -> tuple[float, str]:
    spoken = {x.strip().lower() for x in re.split(r"[,;/]", profile.get("languages", "") if profile else "") if x.strip()}
    if not spoken:
        spoken = {"english"}
    text = f" {job.description.lower()} "
    for lang, marks in _NON_EN.items():
        if sum(text.count(m) for m in marks) >= 8 and text.count(" the ") < 3 and lang not in spoken:
            return 0.0, f"the ad is written in {lang.capitalize()}"
    needed = set()
    for m in _LANG_REQ.finditer(job.description or ""):
        word = next((g for g in m.groups()[1:] if g), "").lower()
        if word in vocab.LANGUAGES:
            needed.add(word)
    lacking = sorted(needed - spoken)
    if lacking:
        return 0.0, f"requires {', '.join(x.capitalize() for x in lacking)}"
    return 1.0, "language fits" if needed else "no language requirement found"


def score_job(job: Job, cfg: dict, profile=None) -> Job:
    s, sc = cfg["search"], cfg["scoring"]
    text = f"{job.title}\n{job.description or ''}"
    for co in s["excluded_companies"]:
        if co and co.lower() in (job.company or "").lower():
            return _done(job, 0, f"excluded company ({co})", cfg, {})
    for kw in s["excluded_keywords"]:
        if _contains(text, kw):
            return _done(job, 0, f"excluded keyword ({kw})", cfg, {})

    weights = {**DEFAULT_WEIGHTS, **sc.get("weights", {})}
    mine = user_skills(cfg, profile)
    t, t_why = _title(job, s["titles"])
    k, k_why, have, missing = _skills(text, mine)
    kw_hits = [kw for kw in s["keywords"] if _contains(text, kw)]
    if kw_hits and k < 1:
        k = min(1.0, k + 0.05 * len(kw_hits))
        k_why += f"; keywords: {', '.join(kw_hits[:4])}"
    y, y_why, need = _seniority(job, cfg, profile)
    loc, loc_why = _location(job, cfg)
    r, r_why = _recency(job)
    lang, lang_why = _language(job, profile)
    parts = {"title": (t, t_why), "skills": (k, k_why), "seniority": (y, y_why), "location": (loc, loc_why),
             "recency": (r, r_why), "language": (lang, lang_why)}
    total_w = sum(weights.values()) or 1
    breakdown = {name: {"points": round(v * weights[name] * 100 / total_w, 1),
                        "max": round(weights[name] * 100 / total_w, 1), "reason": why}
                 for name, (v, why) in parts.items()}
    pts = round(sum(b["points"] for b in breakdown.values()))
    # hard limits: a language you do not speak, a work mode you do not want, a job only for locals
    if lang == 0:
        pts = min(pts, 40)
    if loc <= 0.1:
        pts = min(pts, 45)
    elif loc <= 0.3:
        pts = min(pts, 60)
    job.extra.update(years_required=need, breakdown=breakdown, skills_have=have, skills_missing=missing)
    strong = [b["reason"] for name, b in breakdown.items() if b["points"] >= 0.8 * b["max"] and name != "recency"]
    weak = [b["reason"] for b in breakdown.values() if b["points"] <= 0.3 * b["max"]]
    why = "; ".join(strong[:3]) + (" | weak: " + "; ".join(weak[:3]) if weak else "")
    return _done(job, pts, why, cfg, breakdown)


def _done(job: Job, pts: int, why: str, cfg: dict, breakdown: dict) -> Job:
    t = cfg["scoring"]["thresholds"]
    job.score = max(0, min(100, int(pts)))
    job.why = why
    if not breakdown:
        job.extra["breakdown"] = {}
    job.tier = "best" if job.score >= t["best"] else "stretch" if job.score >= t["stretch"] else "skip"
    return job
