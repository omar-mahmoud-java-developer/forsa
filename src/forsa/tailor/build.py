# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Build the tailored CV from the master CV: reorder, select and mirror equivalent terms. Never adds a fact."""

from __future__ import annotations

import copy
import re

from .. import vocab


def relevance(text: str, keywords: list[str], required: list[str]) -> float:
    score = 0.0
    for i, k in enumerate(keywords):
        if vocab.contains(text, k):
            score += (3.0 if k in required else 1.5) + max(0, 1 - i * 0.05)
    if re.search(r"\d", text):
        score += 0.5  # measurable outcomes first among equals
    return score


def mirror_terms(text: str, job_text: str) -> tuple[str, list[str]]:
    """Use the job's spelling of the SAME thing (Postgres -> PostgreSQL) when the job uses another alias.
    Only exact alias pairs from the vocabulary are swapped, so the meaning never changes."""
    changes = []
    for alias, canon in vocab.ALIASES.items():
        if len(alias) < 3 or alias == canon:
            continue
        for a, b in ((alias, canon), (canon, alias)):
            if vocab.contains(text, a) and not vocab.contains(job_text, a) and vocab.contains(job_text, b):
                m = re.search(rf"(?<![A-Za-z0-9+#]){re.escape(b)}(?![A-Za-z0-9+#])", job_text, re.I)
                target = m.group(0) if m else b
                new = re.sub(rf"(?<![A-Za-z0-9+#]){re.escape(a)}(?![A-Za-z0-9+#])", target, text, flags=re.I)
                if new != text:
                    changes.append(f"{a} -> {target}")
                    text = new
    return text, changes


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text or "") if s.strip()]


def build(master: dict, req: dict, job_text: str, max_bullets: int = 6, max_projects: int = 3) -> tuple[dict, list[str]]:
    """Return (tailored CV, list of human-readable changes)."""
    cv = copy.deepcopy(master)
    cv.pop("raw_text", None)
    kw, required = req["keywords"], req["required"]
    changes: list[str] = []

    # summary: your opening sentence stays first (it says who you are); the rest by relevance (max 4 in all)
    sents = _sentences(master.get("summary", ""))
    if sents:
        ranked = sorted(range(1, len(sents)), key=lambda i: (-relevance(sents[i], kw, required), i))
        keep = [sents[0]] + [sents[i] for i in ranked[:3]]
        if keep != sents:
            changes.append("summary: kept your most relevant sentences first")
        cv["summary"] = " ".join(keep)

    # skills: what the job asks for first, inside each group and across groups
    def skill_rank(s: str) -> tuple:
        c = vocab.canon(s)
        if c in required:
            return (0, required.index(c))
        if c in kw:
            return (1, kw.index(c))
        return (2, 0)

    if cv.get("skill_groups"):
        groups = {g: sorted(items, key=skill_rank) for g, items in cv["skill_groups"].items()}
        order = sorted(groups, key=lambda g: min((skill_rank(s) for s in groups[g]), default=(3, 0)))
        cv["skill_groups"] = {g: groups[g] for g in order}
        cv["skills"] = [s for g in order for s in groups[g]]
    else:
        cv["skills"] = sorted(cv.get("skills", []), key=skill_rank)
    changes.append("skills: the ones this job asks for are listed first")

    # experience: keep jobs in date order (what recruiters and ATS expect); best bullets first in each job
    for j in cv.get("experience", []):
        bl = j.get("bullets", [])
        ranked = sorted(range(len(bl)), key=lambda i: (-relevance(bl[i], kw, required), i))
        new = [bl[i] for i in ranked[:max_bullets]]
        if new != bl:
            dropped = len(bl) - len(new)
            changes.append(f"{j.get('title', '')} @ {j.get('company', '')}: most relevant bullets first"
                           + (f", {dropped} least relevant left out" if dropped > 0 else ""))
        j["bullets"] = new

    # projects: most relevant first, at most N
    projects = cv.get("projects", [])
    if projects:
        def ptext(p):
            return " ".join([p.get("name", ""), " ".join(p.get("tech", []))] + p.get("bullets", []))
        ranked = sorted(range(len(projects)), key=lambda i: (-relevance(ptext(projects[i]), kw, required), i))
        cv["projects"] = [projects[i] for i in ranked[:max_projects]]
        if [p.get("name") for p in cv["projects"]] != [p.get("name") for p in projects]:
            changes.append("projects: most relevant first")

    # mirror the job's terminology where it names the same thing
    def mirror(s: str) -> str:
        new, ch = mirror_terms(s, job_text)
        changes.extend(f"term: {c}" for c in ch if f"term: {c}" not in changes)
        return new

    cv["summary"] = mirror(cv.get("summary", ""))
    for j in cv.get("experience", []):
        j["bullets"] = [mirror(b) for b in j["bullets"]]
    for p in cv.get("projects", []):
        p["bullets"] = [mirror(b) for b in p.get("bullets", [])]
    return cv, changes
