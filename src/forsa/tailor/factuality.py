# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Factuality check: every claim in the tailored CV must trace back to the master CV.

A line passes when it is (after normalising spaces and equivalent terms) a line of the master CV, or when every
number, skill and capitalised name in it appears in the master CV. Employers, titles, dates, degrees and schools must
match an entry of the master CV exactly."""

from __future__ import annotations

import re

from .. import vocab
from .match import cv_lines


def _norm(s: str) -> str:
    s = s.lower()
    for alias, canon in vocab.ALIASES.items():
        if len(alias) > 2:
            s = re.sub(rf"(?<![a-z0-9+#]){re.escape(alias)}(?![a-z0-9+#])", canon, s)
    return " ".join(re.sub(r"[^\w%+#.]+", " ", s).split())


def _numbers(s: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,.]*\d|\d", s)}


def _names(s: str) -> set[str]:
    """Capitalised words that are not the first word of a sentence (likely names of things)."""
    out = set()
    for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b([A-Z][A-Za-z0-9+#.]{2,})", s):
        out.add(m.group(1).lower().rstrip("."))
    return out


class Checker:
    def __init__(self, master: dict):
        self.master = master
        raw = master.get("raw_text") or " ".join(t for _, t in cv_lines(master))
        self.text = _norm(raw)
        self.lines = {_norm(t) for _, t in cv_lines(master)}
        self.numbers = _numbers(raw)
        self.names = {w for w in re.findall(r"[a-z0-9+#.]+", raw.lower())}
        self.skills = set(vocab.find_skills(raw, master.get("skills", [])))
        self.skills |= {vocab.canon(s) for s in master.get("skills", [])}
        self.jobs = {(j.get("title", ""), j.get("company", ""), j.get("start", ""), j.get("end", ""))
                     for j in master.get("experience", [])}
        self.edu = {(e.get("degree", ""), e.get("school", ""), e.get("year", "")) for e in master.get("education", [])}

    def line(self, text: str) -> str | None:
        """None when the line is supported, else the reason it is not."""
        n = _norm(text)
        if not n or n in self.lines or n in self.text:
            return None
        bad_num = sorted(x for x in _numbers(text) if x not in self.numbers)
        if bad_num:
            return f"number(s) not in your CV: {', '.join(bad_num)}"
        bad_skill = sorted(s for s in vocab.find_skills(text) if s not in self.skills and _norm(s) not in self.text)
        if bad_skill:
            return f"skill(s) not in your CV: {', '.join(bad_skill)}"
        bad_name = sorted(w for w in _names(text) if w not in self.names and _norm(w) not in self.text)
        if bad_name:
            return f"name(s) not in your CV: {', '.join(bad_name)}"
        return None


def check(tailored: dict, master: dict) -> list[dict]:
    """List of problems: [{"where": ..., "text": ..., "why": ...}]. Empty = every claim is traceable."""
    c = Checker(master)
    problems = []

    def add(where, text, why):
        problems.append({"where": where, "text": text[:240], "why": why})

    for j in tailored.get("experience", []):
        key = (j.get("title", ""), j.get("company", ""), j.get("start", ""), j.get("end", ""))
        if key not in c.jobs:
            add("experience", " | ".join(key), "job title, employer or dates differ from your CV")
    for e in tailored.get("education", []):
        if (e.get("degree", ""), e.get("school", ""), e.get("year", "")) not in c.edu:
            add("education", e.get("degree", ""), "degree, school or year differs from your CV")
    if tailored.get("contact", {}) != master.get("contact", {}):
        add("contact", str(tailored.get("contact")), "contact details differ from your CV")
    master_skills = {vocab.canon(s) for s in master.get("skills", [])}
    for s in tailored.get("skills", []):
        if vocab.canon(s) not in master_skills:
            add("skills", s, "skill not listed in your CV")
    for where, text in cv_lines(tailored):
        if where.startswith("skills"):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            why = c.line(sentence)
            if why:
                add(where, sentence, why)
    for field in ("certifications", "languages"):
        if set(tailored.get(field, [])) - set(master.get(field, [])):
            add(field, ", ".join(set(tailored.get(field, [])) - set(master.get(field, []))), f"{field} not in your CV")
    return problems
