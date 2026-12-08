# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Where hiring posts come from: Hacker News "Who is hiring" comments that give an email (free), LinkedIn post search
through the user's own signed-in MCP session (opt-in), and posts the user pastes."""

from __future__ import annotations

import re

from . import posts
from .normalize import html_to_text, iso_date
from .providers import http
from .providers.hn import ITEM, SEARCH, latest_thread


def from_hn(fetch=None, limit: int = 300) -> list[dict]:
    found = http.get_json(SEARCH, "hn", {"tags": "story,author_whoishiring", "hitsPerPage": 5}, fetch=fetch)
    thread = latest_thread(found)
    if not thread:
        return []
    item = http.get_json(ITEM.format(id=thread["objectID"]), "hn", fetch=fetch)
    out = []
    for c in (item or {}).get("children", [])[:limit]:
        text = html_to_text(c.get("text") or "")
        text = re.sub(r"\s*\[at\]\s*|\s+at\s+(?=[\w-]+\s*(?:\[dot\]|\.)\s*\w)", "@", text)
        text = re.sub(r"\s*\[dot\]\s*", ".", text)
        if not posts.emails_in(text):
            continue
        p = posts.make("hn", text, author=text.split("|", 1)[0].strip()[:80],
                       url=f"https://news.ycombinator.com/item?id={c.get('id')}",
                       posted_at=iso_date(c.get("created_at_i") or c.get("created_at")))
        p["hiring"] = True  # every top-level comment in the thread is a job ad
        out.append(p)
    return out


def parse_linkedin(result) -> list[dict]:
    """Posts from a `search_posts` result of the LinkedIn MCP server: blocks split on 'Feed post'."""
    secs = (result or {}).get("sections", {}) if isinstance(result, dict) else {}
    text = "\n".join(str(v) for v in secs.values())
    refs = [r for g in ((result or {}).get("references", {}) or {}).values() for r in g] if isinstance(result, dict) else []
    post_urls = [r.get("url", "") for r in refs if r.get("kind") == "feed_post"]
    people = {(r.get("text") or "").strip(): r.get("url", "") for r in refs if r.get("kind") == "person"}
    out = []
    for i, block in enumerate(b for b in re.split(r"(?:^|\n)Feed post\n", text) if b.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        author = re.sub(r"\s*•.*$", "", lines[0]) if lines else ""
        body = "\n".join(lines[1:]).replace("… more", "")
        url = post_urls[i] if i < len(post_urls) else ""
        if url.startswith("/"):
            url = "https://www.linkedin.com" + url
        prof = people.get(author, "")
        if prof.startswith("/"):
            prof = "https://www.linkedin.com" + prof
        out.append(posts.make("linkedin", body, author=author, author_url=prof, url=url))
    return out


def from_linkedin(provider, searches: list[str]) -> list[dict]:
    out: list[dict] = []
    if not hasattr(provider, "_open"):
        return out
    for kw in searches[:5]:
        res = provider._open().call("search_posts", keywords=kw, date_posted="past-week")
        out += parse_linkedin(res)
    return out
