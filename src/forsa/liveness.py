# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Is a posting still open, and does it look like a ghost or a scam?

`signals()` reads only the ad text (no network) and runs for every job. `check()` opens the job's public page once
(on demand: `forsa verify`, or the dashboard) and looks for "closed" answers. LinkedIn pages are not fetched."""

from __future__ import annotations

import re
import urllib.error
import urllib.request

from .normalize import days_old, html_to_text
from .reach.web import open_public, public_url

_CLOSED = re.compile(
    r"no longer accepting applications|(?:job|position|posting|vacancy|role) (?:is )?no longer (?:available|open|active)|"
    r"(?:this|the) (?:job|position|posting|vacancy) (?:has )?(?:expired|been filled|been closed|is closed)|"
    r"applications? (?:are |is )?(?:now )?closed|job not found|page not found|posting has been removed|"
    r"we(?:'re| are) no longer hiring for this", re.I)
_SCAM = [
    (re.compile(r"(?:application|registration|training|processing|onboarding) fee|pay (?:a|the) fee|"
                r"pay for (?:your )?(?:training|equipment|kit)", re.I), "asks you to pay"),
    (re.compile(r"(?:contact|message|text|apply)\s+(?:us\s+)?(?:only\s+)?(?:on|via|through)\s+"
                r"(?:telegram|whatsapp|signal)\b", re.I), "contact only through a chat app"),
    (re.compile(r"\$\s?\d{3,}(?:,\d{3})*\s*(?:/|per|a)\s*(?:day|week)\b|earn \$?\d{3,}\+? (?:daily|per day|a day)", re.I),
     "unrealistic pay per day/week"),
    (re.compile(r"no (?:experience|interview) (?:needed|required).{0,40}(?:earn|income|\$)", re.I), "too good to be true"),
    (re.compile(r"\b(?:bank account|ssn|social security number|passport (?:copy|number))\b.{0,40}"
                r"(?:before|to apply|required to apply)", re.I), "asks for sensitive data up front"),
]
STALE_DAYS = 45


def signals(job: dict) -> list[str]:
    """Ghost/scam warnings from the text alone."""
    text = f"{job.get('title', '')}\n{job.get('description') or ''}"
    out = [why for rx, why in _SCAM if rx.search(text)]
    d = days_old(job.get("posted_at") or "")
    if d is not None and d > STALE_DAYS:
        out.append(f"posted {d} days ago (may be a ghost posting)")
    if _CLOSED.search(text[:3000]):
        out.append("the ad text says it is closed")
    return out


def check(url: str, opener=None, timeout: float = 20) -> tuple[str, str]:
    """('open' | 'closed' | 'unknown', reason) by reading the public job page once."""
    if not url or "linkedin.com" in url:
        return "unknown", "not checked (no URL, or a site Forsa does not fetch)"
    try:
        req = urllib.request.Request(public_url(url), headers={"User-Agent": "forsa (+job liveness check)"})
        with (opener or open_public)(req, timeout=timeout) as r:
            final = getattr(r, "url", url) or url
            body = r.read(1_500_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as ex:
        if ex.code in (404, 410):
            return "closed", f"the page answers HTTP {ex.code}"
        return "unknown", f"HTTP {ex.code}"
    except (urllib.error.URLError, TimeoutError, ValueError) as ex:
        return "unknown", str(getattr(ex, "reason", ex))[:80]
    text = html_to_text(body)[:20000]
    m = _CLOSED.search(text)
    if m:
        return "closed", f"the page says: '{m.group(0)}'"
    if final.rstrip("/") != url.rstrip("/") and _generic_page(url, final):
        return "closed", "the job link now redirects to a general careers page"
    return "open", "the page is up and does not say it is closed"


def _generic_page(original: str, final: str) -> bool:
    """A redirect to a site root or a listing page (/jobs, /careers ...) usually means the posting is gone.
    Redirects to another specific page (an ATS, a new URL format) are not treated as closed."""
    from urllib.parse import urlsplit  # noqa: PLC0415

    o, f = urlsplit(original), urlsplit(final)
    fpath = f.path.rstrip("/")
    if fpath == "":
        return True
    deeper_before = len([x for x in o.path.split("/") if x]) > len([x for x in fpath.split("/") if x])
    return deeper_before and bool(re.search(r"/(jobs?|careers?|positions|openings|vacancies|search|404)$", fpath, re.I))
