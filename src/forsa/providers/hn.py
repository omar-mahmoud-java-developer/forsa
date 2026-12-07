# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Hacker News "Ask HN: Who is hiring?" (monthly thread) through the official Algolia HN API. Free, no key.

Each top-level comment is one job ad; by convention the first line is "Company | Role | Place | REMOTE | ..."."""

from __future__ import annotations

import re

from ..models import Job
from ..normalize import finish, html_to_text, iso_date, relevant
from . import http
from .base import Provider, register

SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ITEM = "https://hn.algolia.com/api/v1/items/{id}"
_URL = re.compile(r"https?://[^\s<>\"')]+")


def latest_thread(data: dict) -> dict | None:
    for h in (data or {}).get("hits", []):
        if "who is hiring" in (h.get("title") or "").lower():
            return h
    return None


def parse_comment(c: dict) -> Job | None:
    text = html_to_text(c.get("text") or "")
    if not text or c.get("parent_id") != c.get("story_id"):
        return None
    first = text.split("\n", 1)[0]
    parts = [p.strip() for p in first.split("|") if p.strip()]
    if len(parts) < 2:
        return None
    company, title = parts[0][:80], parts[1][:120]
    place = next((p for p in parts[2:] if not re.search(r"\$|€|£|\d+k|full.?time|part.?time|contract|intern", p, re.I)), "")
    urls = _URL.findall(c.get("text") or "")
    return finish(Job(id=f"hn-{c.get('id')}", source="hn", title=title, company=company, location=place[:80],
                      url=f"https://news.ycombinator.com/item?id={c.get('id')}", description=text,
                      posted_at=iso_date(c.get("created_at_i") or c.get("created_at")),
                      apply_url=urls[0] if urls else ""))


@register("hn")
class HackerNewsProvider(Provider):
    name = "hn"
    description = "Hacker News 'Who is hiring?' monthly thread (official API)"
    homepage = "https://news.ycombinator.com"
    terms = "Official public API (Algolia); read-only."
    probe_url = SEARCH + "?tags=story&hitsPerPage=1"

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def search(self, search_cfg: dict) -> list[Job]:
        found = http.get_json(SEARCH, self.name, {"tags": "story,author_whoishiring", "hitsPerPage": 5}, fetch=self.fetch)
        thread = latest_thread(found)
        if not thread:
            return []
        item = http.get_json(ITEM.format(id=thread["objectID"]), self.name, fetch=self.fetch)
        out = []
        for c in (item or {}).get("children", []):
            c.setdefault("story_id", item.get("id"))
            c.setdefault("parent_id", item.get("id"))
            j = parse_comment(c)
            if j and relevant(j, search_cfg):
                out.append(j)
        return out[: int(self.options.get("max", 200))]
