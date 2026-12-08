# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Job search through LinkedIn's public job listing (the one signed-out job pages use). Read-only.

The signed-in search ignores the `location` parameter and answers with jobs near the account, so searches go here.
Polite use only: a few pages, a pause before every request, and on "429 Too Many Requests" wait and give up early.
"""

from __future__ import annotations

import html
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

from .web import MAX_BYTES, open_public

BASE = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
PAGE_SIZE = 10
PAUSE = 6
DETAIL_PAUSE = 3
SLOW_PAUSE = 12
WAITS = (60, 180)  # seconds before the 1st and 2nd retry after a 429
MAX_RETRY_AFTER = 300
REMOTE = "remote"


def search_url(keywords: str, location: str, window_secs: int, start: int, geo_id: str = "") -> str:
    q: dict[str, str | int] = {"keywords": keywords, "start": start}
    place = location.strip()
    if place.lower() == REMOTE:
        q["f_WT"] = "2"
        place = "Worldwide"
    if geo_id:
        q["geoId"] = geo_id
    elif place:
        q["location"] = place
    if window_secs:
        q["f_TPR"] = f"r{window_secs}"
    return f"{BASE}?{urllib.parse.urlencode(q)}"


def _clean(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^<>]*>", " ", fragment)).split())


def _between(block: str, css_class: str, tag: str) -> str:
    start = block.find(f'class="{css_class}"')
    if start < 0:
        return ""
    start = block.find(">", start) + 1
    end = block.find(f"</{tag}>", start)
    return _clean(block[start:end]) if end >= 0 else ""


def parse_cards(page: str) -> list[dict]:
    """[{id, title, company, location}] from one page of the listing."""
    out = []
    for block in page.split("<li>"):
        m = re.search(r"urn:li:jobPosting:(\d+)", block)
        title = _between(block, "base-search-card__title", "h3")
        if m and title:
            out.append({"id": m.group(1), "title": title,
                        "company": _between(block, "base-search-card__subtitle", "h4"),
                        "location": _between(block, "job-search-card__location", "span")})
    return out


def detail_url(job_id: str) -> str:
    return DETAIL + urllib.parse.quote(str(job_id), safe="")


_BLOCK = re.compile(r"<\s*(br|/p|/li|/h[1-6]|/div|/ul|/ol)\b[^>]*>", re.I)


def parse_detail(page: str) -> dict:
    """{"description": text} from a public job page; line breaks kept, markup removed. Empty when not found."""
    start = page.find('class="show-more-less-html__markup')
    if start < 0:
        return {"description": ""}
    start = page.find(">", start) + 1
    end = page.find("description__job-criteria-list", start)
    end = page.rfind("</div>", start, end) if end >= 0 else page.find("</div>\n</div>", start)
    body = page[start:end if end > 0 else None]
    body = re.sub(r"<\s*li\b[^>]*>", "\n- ", body, flags=re.I)
    body = _BLOCK.sub("\n", body)
    lines = [" ".join(html.unescape(re.sub(r"<[^<>]*>", " ", ln)).split()) for ln in body.split("\n")]
    return {"description": "\n".join(ln for ln in lines if ln)}


def http_get(url: str, timeout: float = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with open_public(req, timeout=timeout) as resp:
        body = resp.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("LinkedIn response is too large")
    return body.decode("utf-8", "replace")


def _retry_after(ex: urllib.error.HTTPError, default: int) -> int:
    try:
        secs = int(str((ex.headers or {}).get("Retry-After") or "").strip())
    except ValueError:
        return default
    return min(max(secs, 1), MAX_RETRY_AFTER)


def search(keywords: str, location: str, window_secs: int, max_pages: int, geo_id: str = "",
           get: Callable[[str], str] | None = None, sleep: Callable[[float], None] = time.sleep,
           pause: float = PAUSE) -> list[dict]:
    """Cards of one search, up to `max_pages` pages of 10. Raises on HTTP errors."""
    get = get or http_get
    seen: set[str] = set()
    out: list[dict] = []
    limited = False
    for n in range(max(1, int(max_pages))):
        sleep(max(pause, SLOW_PAUSE) if limited else pause)
        url = search_url(keywords, location, window_secs, n * PAGE_SIZE, geo_id)
        for wait in (*WAITS, None):
            try:
                page = get(url)
                break
            except urllib.error.HTTPError as ex:
                if ex.code != 429 or wait is None:
                    raise
                limited = True
                sleep(_retry_after(ex, wait))
        cards = parse_cards(page)
        new = [c for c in cards if c["id"] not in seen]
        seen.update(c["id"] for c in new)
        out += new
        if not new or len(cards) < PAGE_SIZE:
            break
    return out
