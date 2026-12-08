# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Hiring posts ("we're hiring, send your CV to jobs@example.com"): find, score, draft an email with a tailored CV, and
send it ONLY when the user clicks send and has set safety.send_emails to true.

One function (`skip_reason`) decides both which posts get a draft and why the others did not (the audit), so the two
can never disagree."""

from __future__ import annotations

import datetime as dt
import hashlib
import re

from .models import Job
from .normalize import html_to_text

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
NOT_A_PERSON = re.compile(r"no-?reply|\.(png|jpe?g|gif|webp)$|@sentry|@users\.noreply", re.I)
HIRING = re.compile(r"\bhiring\b|we(?:'re| are) looking for|join (?:our|the) team|open (?:role|position)|vacanc|"
                    r"send (?:your|us your) (?:cv|resume)|apply (?:by|via) (?:email|mail)|share your (?:cv|resume)|"
                    r"\bjob opening\b|\bopportunity\b.{0,40}\b(?:engineer|developer|manager|analyst|designer)", re.I)
OPEN_TO_WORK = re.compile(r"open to work|#opentowork|i(?:'m| am) looking for (?:a |my next )?(?:new )?(?:role|job|"
                          r"opportunit)|seeking (?:a )?new (?:role|opportunit)", re.I)
CLOSED = re.compile(r"position (?:is )?closed|no longer (?:hiring|accepting)|vacancy (?:is )?closed|"
                    r"\b(?:has been|was|is now|already) filled\b|\bposition filled\b", re.I)
LOCALS = re.compile(r"only local|local candidates only|citizens only|must be (?:a )?(?:us |uk |eu )?citizen|"
                    r"residents only|security clearance", re.I)
REPEAT_DAYS = 7
SAME_POST = 0.75


def emails_in(text: str) -> list[str]:
    out: list[str] = []
    for m in EMAIL.finditer(text or ""):
        e = m.group(0).strip(".").lower()
        if e not in out and not NOT_A_PERSON.search(e):
            out.append(e)
    return out


def post_id(author: str, text: str) -> str:
    return "post-" + hashlib.sha256(f"{author}|{' '.join(text.split())[:300]}".encode()).hexdigest()[:12]


def make(source: str, text: str, author: str = "", author_url: str = "", url: str = "", posted_at: str = "") -> dict:
    text = html_to_text(text) if "<" in text else " ".join(text.split("\r"))
    return {"id": post_id(author, text), "source": source, "author": author.strip()[:120],
            "author_url": author_url if author_url.startswith("https://") else "", "url": url if url.startswith(
                "https://") else "", "text": text.strip()[:6000], "emails": emails_in(text), "posted_at": posted_at,
            "hiring": bool(HIRING.search(text)) and not OPEN_TO_WORK.search(text)}


_ROLE = re.compile(r"(?i:hiring|looking for|seeking)\s*:?\s+(?:(?i:an?)\s+)?(?:(?i:experienced)\s+)?"
                   r"([A-Z][\w+#/-]*(?:\.[\w+#/-]+)*(?:\s+[A-Z][\w+#/-]*(?:\.[\w+#/-]+)*){0,4})")


_NOT_ROLE = {"we", "i", "our", "the", "this", "now", "immediately", "urgently", "for", "in", "at", "and", "update"}


def role(post: dict) -> str:
    """The role a post hires for ("Backend Python Developer"), or "" when the post does not name one."""
    for m in _ROLE.finditer(post["text"]):
        if m.group(1).split()[0].lower() not in _NOT_ROLE:
            return m.group(1)[:80]
    return ""


def as_job(post: dict) -> Job:
    """A post seen as a job, so the normal scorer and the CV tailoring work on it."""
    first = next((ln for ln in post["text"].splitlines() if ln.strip()), "")
    title = role(post) or (first if len(first) <= 70 else first[:70].rsplit(" ", 1)[0] + "…")
    return Job(post["id"], "post:" + post["source"], title or "Hiring post", post.get("author", ""), "",
               post.get("url", ""), post["text"], posted_at=post.get("posted_at", ""))


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", (text or "").lower()))


def overlap(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


def skip_reason(post: dict, cfg: dict, sent: list[dict], now: dt.datetime | None = None) -> str | None:
    """Why this post gets no email draft, or None when it should get one.

    `sent` is the list of emails already sent: dicts with address, text and at (ISO)."""
    now = now or dt.datetime.now(dt.UTC)
    pc = cfg["posts"]
    if not post["emails"]:
        return "no email address in the post"
    if not post["hiring"]:
        return "not a hiring post"
    text = post["text"]
    if CLOSED.search(text):
        return "the post says the position is closed"
    if LOCALS.search(text):
        return "open to locals only"
    for kw in cfg["search"]["excluded_keywords"]:
        if kw and re.search(rf"(?<![A-Za-z0-9]){re.escape(kw)}(?![A-Za-z0-9])", text, re.I):
            return f"excluded keyword ({kw})"
    if (post.get("score") or 0) < int(pc["min_score"]):
        return f"score {post.get('score', 0)} is below posts.min_score {pc['min_score']}"
    to = post["emails"][0]
    for s in sent:
        if s["address"] != to:
            continue
        if overlap(s.get("text", ""), text) >= SAME_POST:
            return f"already emailed {to} about the same post"
        when = dt.datetime.fromisoformat(s["at"].replace("Z", "+00:00"))
        if (now - when).days < REPEAT_DAYS:
            return f"emailed {to} less than {REPEAT_DAYS} days ago"
    return None


def audit(posts: list[dict], cfg: dict, sent: list[dict]) -> dict:
    reasons: dict[str, int] = {}
    ok = 0
    for p in posts:
        why = skip_reason(p, cfg, sent)
        if why is None:
            ok += 1
        else:
            key = re.sub(r"\S+@\S+", "<address>", re.sub(r"\d+", "N", why))
            reasons[key] = reasons.get(key, 0) + 1
    return {"total": len(posts), "draftable": ok, "reasons": dict(sorted(reasons.items(), key=lambda kv: -kv[1]))}
