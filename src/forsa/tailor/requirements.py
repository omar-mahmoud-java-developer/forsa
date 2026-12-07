# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Required vs preferred requirements and keywords from a job ad (rules only, any profession)."""

from __future__ import annotations

import re

from .. import vocab
from ..scoring import required_years

_REQ_HEAD = re.compile(r"(requirements|qualifications|must[- ]haves?|what you (?:bring|need|have)|you have|you bring|"
                       r"who you are|what we(?:'re| are) looking for|skills|experience|about you|your profile)", re.I)
_PREF_HEAD = re.compile(r"(nice[- ]to[- ]haves?|preferred|bonus|a plus|plus points|desired|good to have|"
                        r"would be great|extra credit)", re.I)
_OTHER_HEAD = re.compile(r"(benefits|perks|what we offer|about us|about the company|compensation|salary|why join|"
                         r"our offer|how to apply|equal opportunity)", re.I)
_PREF_INLINE = re.compile(r"(nice to have|is a plus|are a plus|preferred|bonus|ideally|advantageous|desirable)", re.I)
_REQ_INLINE = re.compile(r"(must|required|requirement|need to|you have|proven|strong|solid|\d\+? years)", re.I)


def _blocks(text: str) -> list[tuple[str, str]]:
    """(kind, line) for every line; kind = required / preferred / other / unknown by the heading above it."""
    kind, out = "unknown", []
    for raw in (text or "").splitlines():
        ln = raw.strip()
        if not ln:
            continue
        short = len(ln) < 70 and not re.search(r"[.]$", ln)
        if short and _PREF_HEAD.search(ln):
            kind = "preferred"
        elif short and _OTHER_HEAD.search(ln):
            kind = "other"
        elif short and _REQ_HEAD.search(ln):
            kind = "required"
        out.append((kind, ln))
    return out


def extract(text: str, title: str = "", extra_terms: list[str] | None = None) -> dict:
    """{"required": [...], "preferred": [...], "keywords": [...], "years": N|None, "languages": [...]}"""
    req: dict[str, int] = {}
    pref: dict[str, int] = {}
    for kind, ln in _blocks(text):
        found = vocab.find_skills(ln, extra_terms)
        if not found or kind == "other":
            continue
        inline_pref = _PREF_INLINE.search(ln)
        for s in found:
            if kind == "preferred" or (inline_pref and kind != "required"):
                pref.setdefault(s, len(pref))
            elif kind == "required" or _REQ_INLINE.search(ln) or kind == "unknown":
                req.setdefault(s, len(req))
    for s in vocab.find_skills(title, extra_terms):
        req.setdefault(s, -1)
    pref = {k: v for k, v in pref.items() if k not in req}
    langs = sorted({w.lower() for w in re.findall(r"[A-Z][a-z]+", text or "") if w.lower() in vocab.LANGUAGES})
    keywords = [k for k, _ in sorted(req.items(), key=lambda kv: kv[1])] + list(pref)
    return {"required": [k for k, _ in sorted(req.items(), key=lambda kv: kv[1])], "preferred": list(pref),
            "keywords": keywords, "years": required_years(text or ""), "languages": langs}
