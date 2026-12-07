# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Cover letter and outreach DRAFTS (never sent). Rules-only by default; an LLM may write them when configured,
and its text must pass the same factuality rules (numbers, skills, names from your CV) or the template is used."""

from __future__ import annotations

import re

from .. import llm as llmmod
from ..templating import load, render
from .factuality import Checker


def _evidence(m: dict, n: int = 3) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for r in m["rows"]:
        if r["status"] == "direct" and r["evidence"]:
            ev = next((e for e in r["evidence"] if not e["where"].startswith(("skills", "headline", "summary"))),
                      r["evidence"][0])
            if all(ev["text"] != t for _, t in out):
                out.append((r["skill"], ev["text"]))
        if len(out) >= n:
            break
    return out


def template_letter(master: dict, job: dict, m: dict) -> str:
    c = master.get("contact", {})
    ev = _evidence(m)
    skills = ", ".join(s for s, _ in ev) or ", ".join(master.get("skills", [])[:3])
    lines = [f"Dear {job.get('company') or 'hiring'} team,", "",
             f"I am applying for the {job.get('title', 'open')} role. My background matches what you ask for in "
             f"{skills}.", ""]
    if ev:
        lines.append("From my CV:")
        lines += [f"- {t}" for _, t in ev]
        lines.append("")
    if m.get("gaps"):
        lines.append(f"I would be glad to talk about how I would ramp up on {', '.join(m['gaps'][:2])}.")
        lines.append("")
    lines += ["Thank you for your time.", "", c.get("name", ""), c.get("email", "")]
    return "\n".join(lines).strip() + "\n"


def drafts(root, master: dict, job: dict, m: dict, llm=None) -> tuple[str, str]:
    letter = template_letter(master, job, m)
    if llm is not None and getattr(llm, "enabled", False):
        prompt = load(root, "prompts/cover.md")
        prompt = prompt.replace("{profile}", llmmod.fence(master.get("raw_text", "")[:6000], "cv")).replace(
            "{job}", llmmod.fence(f"{job['title']} at {job['company']}\n{(job.get('description') or '')[:3000]}", "job"))
        try:
            text = llm.complete(prompt)
        except llmmod.LLMError:
            text = None
        if text and not llmmod.validate_text(text, 300) and _traceable(text, master):
            letter = text.strip() + "\n"
    ev = _evidence(m, 1)
    first = "there"
    try:
        note = render(load(root, "outreach.md"), {"first_name": first, "role": job.get("title", ""),
                                                  "company": job.get("company", ""),
                                                  "headline": re.split(r"\s+[|·]\s+", master.get("headline", ""))[0]})
    except Exception:  # noqa: BLE001 - a user's template may need other placeholders
        note = f"Hi, I saw the {job.get('title', '')} role at {job.get('company', '')} and would like to connect."
    if ev:
        note += f"\n\n(A point you could mention, from your CV: {ev[0][1]})"
    header = "<!-- DRAFT: Forsa never sends this. Copy it yourself if you want to use it. -->\n"
    return header + letter, header + note.strip() + "\n"


def _traceable(text: str, master: dict) -> bool:
    c = Checker(master)
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) > 3]
    return all(c.line(s) is None or not re.search(r"\d|[A-Z][a-z]+[A-Z]|\b[A-Z]{2,}\b", s) for s in sentences)


def rephrase_bullets(tailored: dict, master: dict, req: dict, job: dict, llm) -> list[str]:
    """Optional: let the LLM reword the top bullet of each job to use the ad's terms. A rewording is kept only
    when the factuality checker accepts it; otherwise the original stays."""
    c = Checker(master)
    changes = []
    for j in tailored.get("experience", []):
        if not j.get("bullets"):
            continue
        orig = j["bullets"][0]
        prompt = ("Reword this CV bullet so it uses the job's wording where it means the same thing. Do NOT add any "
                  "fact, number, tool, title or outcome that is not in the bullet. Answer with the bullet only.\n"
                  f"Job keywords: {', '.join(req['keywords'][:12])}\n" + llmmod.fence(orig, "cv"))
        try:
            new = (llm.complete(prompt, max_tokens=200) or "").strip().lstrip("-• ").strip()
        except llmmod.LLMError:
            break
        if new and new != orig and not llmmod.validate_text(new, 60) and c.line(new) is None:
            j["bullets"][0] = new
            changes.append(f"reworded (checked): {orig[:50]}...")
    return changes
