# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Add any job by URL (reads schema.org JobPosting data or the page text) or by pasted text."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request

from .models import Job
from .normalize import finish, html_to_text, iso_date
from .reach.web import open_public, public_url

_LD = re.compile(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
_OG = re.compile(r'<meta[^>]+property=["\']og:(title|site_name|description)["\'][^>]+content=["\']([^"\']*)', re.I)


def _postings(obj):
    if isinstance(obj, list):
        for x in obj:
            yield from _postings(x)
    elif isinstance(obj, dict):
        t = obj.get("@type")
        if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
            yield obj
        for k in ("@graph", "mainEntity", "itemListElement"):
            if k in obj:
                yield from _postings(obj[k])


def _place(jp: dict) -> str:
    loc = jp.get("jobLocation")
    loc = loc[0] if isinstance(loc, list) and loc else loc
    addr = (loc or {}).get("address", {}) if isinstance(loc, dict) else {}
    if isinstance(addr, str):
        return addr
    parts = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
    parts = [p.get("name", "") if isinstance(p, dict) else p for p in parts]
    return ", ".join(p for p in parts if p)


def from_html(html_text: str, url: str) -> Job:
    jid = "manual-" + hashlib.sha256(url.encode()).hexdigest()[:12]
    for raw in _LD.findall(html_text):
        try:
            data = json.loads(raw.strip())
        except json.JSONDecodeError:
            continue
        for jp in _postings(data):
            org = jp.get("hiringOrganization") or {}
            remote = str(jp.get("jobLocationType", "")).upper() == "TELECOMMUTE"
            return finish(Job(jid, "manual", str(jp.get("title", "")), org.get("name", "") if isinstance(org, dict)
                              else str(org), "Remote" if remote and not _place(jp) else _place(jp), url,
                              html_to_text(str(jp.get("description", ""))), work_mode="remote" if remote else "",
                              posted_at=iso_date(jp.get("datePosted"))))
    og = {k.lower(): v for k, v in _OG.findall(html_text)}
    title = og.get("title") or html_to_text((_TITLE.search(html_text) or [None, ""])[1] if _TITLE.search(html_text) else "")
    return finish(Job(jid, "manual", title.strip()[:150], og.get("site_name", ""), "", url, html_to_text(html_text)[:15000]))


def from_url(url: str, opener=None) -> Job:
    req = urllib.request.Request(public_url(url), headers={"User-Agent": "Mozilla/5.0 (forsa; add job by URL)",
                                                           "Accept": "text/html"})
    with (opener or open_public)(req, timeout=30) as r:
        body = r.read(3_000_000).decode("utf-8", "replace")
    job = from_html(body, url)
    if not job.title:
        raise ValueError("could not read a job title from that page; paste the text instead (forsa add --text)")
    return job


def from_text(text: str, title: str, company: str = "", location: str = "", url: str = "") -> Job:
    if not title.strip():
        raise ValueError("a title is required")
    jid = "manual-" + hashlib.sha256(f"{title}|{company}|{text[:200]}".encode()).hexdigest()[:12]
    return finish(Job(jid, "manual", title.strip(), company.strip(), location.strip(), url.strip(), text.strip()))
