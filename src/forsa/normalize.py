# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""One job schema across sources: clean text, ISO dates, work mode, canonical URLs and a cross-source dedupe key."""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import re
import unicodedata
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .models import Job

_TAGS = re.compile(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", re.S | re.I)
_BLOCK = re.compile(r"</?(p|div|li|br|h[1-6]|ul|ol|tr)[^>]*>", re.I)
_TRACKING = re.compile(r"^(utm_|ref$|refId$|trk|trackingId$|source$|src$|gh_src$|lever-source)", re.I)
_COMPANY_SUFFIX = re.compile(r"\b(inc|llc|ltd|gmbh|ag|bv|sa|plc|co|corp|corporation|limited|company)\b\.?", re.I)


def html_to_text(s: str | None) -> str:
    """Readable text from HTML (or from HTML that was escaped once more, as some APIs send it)."""
    if not s:
        return ""
    s = html.unescape(s)
    if "&lt;" in s or "&gt;" in s:
        s = html.unescape(s)
    s = _BLOCK.sub("\n", s)
    s = _TAGS.sub(" ", s)
    s = html.unescape(s)
    lines = [" ".join(ln.split()) for ln in s.splitlines()]
    out, blank = [], False
    for ln in lines:
        if ln:
            out.append(ln)
            blank = False
        elif not blank and out:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def iso_date(value) -> str:
    """ISO date (YYYY-MM-DD) from unix seconds/ms, ISO strings or RFC-822 dates; "" when unknown."""
    if value in (None, ""):
        return ""
    try:
        if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
            n = float(value)
            if n > 1e12:
                n /= 1000
            return dt.datetime.fromtimestamp(n, dt.UTC).strftime("%Y-%m-%d")
        s = str(value).strip()
        if re.match(r"\d{4}-\d{2}-\d{2}", s):
            return s[:10]
        return parsedate_to_datetime(s).strftime("%Y-%m-%d")
    except (ValueError, TypeError, OverflowError, OSError):
        return ""


def relative_to_iso(text: str, today: dt.date | None = None) -> str:
    """'3 days ago' / '2 weeks ago' / 'today' -> ISO date."""
    today = today or dt.datetime.now(dt.UTC).date()
    t = (text or "").lower()
    if not t:
        return ""
    if "today" in t or "just" in t or re.search(r"\b(hour|minute|second)s?\b", t):
        return today.isoformat()
    m = re.search(r"(\d+)\s*(day|week|month)", t)
    if not m:
        return iso_date(text)
    n, unit = int(m.group(1)), m.group(2)
    days = n * {"day": 1, "week": 7, "month": 30}[unit]
    return (today - dt.timedelta(days=days)).isoformat()


def days_old(posted_at: str, today: dt.date | None = None) -> int | None:
    if not posted_at:
        return None
    try:
        d = dt.date.fromisoformat(posted_at[:10])
    except ValueError:
        return None
    return max(0, ((today or dt.datetime.now(dt.UTC).date()) - d).days)


def work_mode(*texts: str) -> str:
    t = " ".join(x or "" for x in texts).lower()
    if re.search(r"\bhybrid\b", t):
        return "hybrid"
    if re.search(r"\b(remote|anywhere|work from home|wfh|distributed)\b", t):
        return "remote"
    if re.search(r"\b(on-?site|in office|in-office)\b", t):
        return "onsite"
    return ""


def canonical_url(url: str) -> str:
    if not url:
        return ""
    p = urlsplit(url.strip())
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=False) if not _TRACKING.match(k)]
    path = p.path.rstrip("/") or "/"
    frag = p.fragment if p.fragment.startswith(("/", "!")) else ""  # single-page apps route in the fragment
    return urlunsplit((p.scheme.lower() or "https", p.netloc.lower().removeprefix("www."), path, urlencode(q), frag))


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return " ".join(s.split())


def company_key(company: str) -> str:
    return " ".join(_COMPANY_SUFFIX.sub(" ", _norm(company)).split())


def fingerprint(job: Job) -> str:
    """Same company + same title + same first place word = same job, whatever the source."""
    place = _norm(job.location).split(" ")[0] if job.location else ""
    if job.work_mode == "remote" or place in ("remote", "anywhere", "worldwide"):
        place = "remote"
    title = re.sub(r"\b(m|f|d|w|x)\b", " ", _norm(job.title))
    key = f"{company_key(job.company)}|{' '.join(title.split())}|{place}"
    return hashlib.sha1(key.encode()).hexdigest()[:16]


def finish(job: Job) -> Job:
    """Fill the derived fields every source should have."""
    if "<" in (job.description or "") and ">" in job.description:
        job.description = html_to_text(job.description)
    job.title = " ".join((job.title or "").split())
    job.company = " ".join((job.company or "").split())
    job.location = " ".join((job.location or "").split())
    if not job.work_mode:
        job.work_mode = work_mode(job.location, job.title)
    if not job.posted_at:
        job.posted_at = relative_to_iso(job.posted) if job.posted else ""
    job.url = job.url.strip()
    return job


def dedupe(jobs: list[Job]) -> list[Job]:
    """Merge duplicates across sources (canonical URL or fingerprint). The first one wins; the others are listed
    in extra['also_on'] with their URLs, and the longest description is kept."""
    by_key: dict[str, Job] = {}
    out: list[Job] = []
    for j in jobs:
        keys = [k for k in (canonical_url(j.url), fingerprint(j) if j.company else "") if k]
        hit = next((by_key[k] for k in keys if k in by_key), None)
        if hit is None or hit is j:
            out.append(j)
            for k in keys:
                by_key[k] = j
            continue
        if j.source != hit.source or j.url != hit.url:
            also = hit.extra.setdefault("also_on", [])
            entry = {"source": j.source, "url": j.url}
            if entry not in also:
                also.append(entry)
        if len(j.description or "") > len(hit.description or ""):
            hit.description = j.description
        hit.easy_apply = hit.easy_apply or j.easy_apply
        hit.salary = hit.salary or j.salary
        hit.posted_at = max(hit.posted_at, j.posted_at)
        for k in keys:
            by_key[k] = hit
    return out


def query_terms(search_cfg: dict, limit: int = 3) -> list[str]:
    """What to type into a board's search box: the first few titles (or keywords)."""
    terms = [t for t in (search_cfg.get("titles") or search_cfg.get("keywords") or []) if str(t).strip()]
    return terms[:limit] or [""]


def relevant(job: Job, search_cfg: dict) -> bool:
    """Local filter for boards without search: the title mentions a wanted title word or keyword."""
    words = {w for t in (search_cfg.get("titles") or []) + (search_cfg.get("keywords") or [])
             for w in _norm(str(t)).split() if len(w) > 2 and w not in _STOP}
    if not words:
        return True
    hay = set(_norm(f"{job.title} {' '.join(job.tags)}").split())
    return bool(words & hay)


_STOP = {"and", "the", "for", "with", "senior", "junior", "mid", "lead", "staff", "principal", "engineer",
         "developer", "specialist", "manager"}
