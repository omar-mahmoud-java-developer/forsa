# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Gap analysis: which requirements your master CV covers, with the CV lines that prove it."""

from __future__ import annotations

from .. import vocab


def cv_lines(cv: dict) -> list[tuple[str, str]]:
    """(where, text) for every claim-bearing line of a CV."""
    out = []
    if cv.get("headline"):
        out.append(("headline", cv["headline"]))
    if cv.get("summary"):
        out.append(("summary", cv["summary"]))
    for g, items in (cv.get("skill_groups") or {}).items():
        out.append((f"skills: {g}", ", ".join(items)))
    if cv.get("skills") and not cv.get("skill_groups"):
        out.append(("skills", ", ".join(cv["skills"])))
    for j in cv.get("experience", []):
        where = f"{j.get('title', '')} @ {j.get('company', '')}".strip(" @")
        out.append((where, j.get("title", "")))
        out += [(where, b) for b in j.get("bullets", [])]
    for p in cv.get("projects", []):
        out.append((f"project: {p.get('name', '')}", f"{p.get('name', '')} {', '.join(p.get('tech', []))}"))
        out += [(f"project: {p.get('name', '')}", b) for b in p.get("bullets", [])]
    for c in cv.get("certifications", []):
        out.append(("certifications", c))
    for e in cv.get("education", []):
        out.append(("education", e.get("text") or e.get("degree", "")))
    return out


def has_skill(cv: dict, skill: str) -> list[dict]:
    """Evidence lines for a skill in the CV (empty = you do not have it on paper)."""
    ev = []
    for where, text in cv_lines(cv):
        if vocab.contains(text, skill) or any(vocab.contains(text, a) for a, c in vocab.ALIASES.items()
                                              if c == skill and len(a) > 2):
            ev.append({"where": where, "text": text[:600]})
    return ev


def analyse(cv: dict, req: dict) -> dict:
    """Match report: coverage of required/preferred skills, evidence, gaps, and a 0-100 match number."""
    rows = []
    for kind in ("required", "preferred"):
        for s in req[kind]:
            ev = has_skill(cv, s)
            strength = "direct" if any(not e["where"].startswith("skills") for e in ev) else (
                "listed" if ev else "gap")
            rows.append({"skill": s, "kind": kind, "status": strength, "evidence": ev[:3]})
    req_rows = [r for r in rows if r["kind"] == "required"]
    pref_rows = [r for r in rows if r["kind"] == "preferred"]

    def cov(rs):
        if not rs:
            return 1.0
        return sum(1.0 if r["status"] == "direct" else 0.6 if r["status"] == "listed" else 0 for r in rs) / len(rs)

    score = round(100 * (0.8 * cov(req_rows) + 0.2 * cov(pref_rows))) if rows else 0
    return {
        "match": score,
        "no_requirements": not rows,
        "required_covered": sum(r["status"] != "gap" for r in req_rows), "required_total": len(req_rows),
        "preferred_covered": sum(r["status"] != "gap" for r in pref_rows), "preferred_total": len(pref_rows),
        "rows": rows,
        "gaps": [r["skill"] for r in rows if r["status"] == "gap"],
        "surface": [r["skill"] for r in rows if r["status"] == "listed"],
        "years_required": req.get("years"),
    }


def report_md(job: dict, req: dict, m: dict, years: float | None) -> str:
    lines = [f"# Match report: {job.get('title', '')} at {job.get('company', '')}", "",
             f"**Match: {m['match']}/100** · required {m['required_covered']}/{m['required_total']} · "
             f"preferred {m['preferred_covered']}/{m['preferred_total']}", ""]
    if m.get("no_requirements"):
        lines += ["No skills were found in the ad text (it may be empty or very short), so the match is 0, not a verdict.",
                  ""]
    if m["years_required"]:
        fit = "fits" if years is not None and years >= m["years_required"] else "check"
        lines.append(f"- Years asked: {m['years_required']}+ · your CV: {years if years is not None else '?'} ({fit})")
    lines += ["", "| Skill | Kind | Status | Evidence in your CV |", "|---|---|---|---|"]
    for r in m["rows"]:
        ev = r["evidence"][0]["where"] if r["evidence"] else "-"
        lines.append(f"| {r['skill']} | {r['kind']} | {r['status']} | {ev} |")
    lines += ["", "## Gaps (you lack these on paper)",
              "These are NOT added to your CV. Mention them only if they are true; otherwise prepare to discuss them.", ""]
    lines += [f"- {g}" for g in m["gaps"]] or ["- none"]
    lines += ["", "## Listed but not proven",
              "Your CV lists these skills but no job or project line shows them. If true, add a line to your master CV.", ""]
    lines += [f"- {s}" for s in m["surface"]] or ["- none"]
    return "\n".join(lines) + "\n"
