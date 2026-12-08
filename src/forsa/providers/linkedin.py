# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""LinkedIn provider: job search on the public listing; details, people and connect through the signed-in MCP server."""

from __future__ import annotations

import logging
import re
import time
import urllib.error
from collections.abc import Callable
from pathlib import Path

from ..models import Job
from ..reach import linkedin_public
from ..reach.linkedin import LinkedInChannel
from ..reach.mcp_client import McpSession, McpUnavailable, server_command
from .base import Provider, register

log = logging.getLogger("forsa.linkedin")


def parse_search(result) -> list[Job]:
    """Jobs (id + title) from a search_jobs result: references of kind 'job' with /jobs/view/<id> links."""
    out, seen = [], set()
    refs = (result or {}).get("references", {}) if isinstance(result, dict) else {}
    for group in refs.values():
        for r in group:
            m = re.search(r"/jobs/view/(\d+)", r.get("url", ""))
            if r.get("kind") == "job" and m and m.group(1) not in seen:
                seen.add(m.group(1))
                title = (r.get("text") or "").replace(" with verification", "").strip()
                out.append(Job(m.group(1), "linkedin", title, url=f"https://www.linkedin.com/jobs/view/{m.group(1)}/"))
    return out


def parse_detail(result, job: Job) -> Job:
    """Fill company/location/description/easy_apply from a get_job_details result."""
    secs = (result or {}).get("sections", {}) if isinstance(result, dict) else {}
    text = "\n".join(str(v) for v in secs.values())
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if len(lines) > 2:
        job.company = job.company or lines[0]
        job.title = job.title or lines[1]
        meta = [p.strip() for p in lines[2].split("·")]
        job.location = job.location or (meta[0] if meta else "")
        job.posted = meta[1] if len(meta) > 1 else job.posted
    a = text.find("About the job")
    job.description = text[a + 13:].strip() if a >= 0 else text
    job.easy_apply = "Easy Apply" in text[:800]
    for w in ("Remote", "Hybrid", "On-site"):
        if f"\n{w}\n" in text[:800]:
            job.work_mode = {"On-site": "onsite"}.get(w, w.lower())
            break
    contact = hiring_contact(result, text)
    if contact:
        job.extra["hiring_contact"] = contact
    return job


def hiring_contact(result, text: str) -> str:
    """Username of the person in "Meet the hiring team" (the job poster), or "" when there is none."""
    h = text.find("Meet the hiring team")
    if h < 0:
        return ""
    block = [ln.strip() for ln in text[h + 20:h + 400].split("\n") if ln.strip()]
    name = block[0] if block else ""
    refs = [r for group in (result.get("references", {}) if isinstance(result, dict) else {}).values() for r in group
            if r.get("kind") == "person" and r.get("context") == "job posting"]
    for r in refs:
        if (r.get("text") or "").strip() == name:
            user = r["url"].strip("/").split("/")[-1]
            return user if re.fullmatch(r"[A-Za-z0-9%_-]{3,100}", user) else ""
    return ""


def _mentions(cards: list[dict], place: str) -> bool:
    """True when some card is in the asked place (or the place is empty). Unknown places silently return others."""
    parts = [p.strip().lower() for p in place.split(",") if p.strip()]
    return not parts or any(p in c["location"].lower() for c in cards for p in parts)


@register("linkedin")
class LinkedInProvider(Provider):
    name = "linkedin"
    description = "LinkedIn through the pinned MCP server (sign in with `forsa login`)"

    def __init__(self, sessions_dir: Path = Path("sessions"), backend_order: list[str] | None = None,
                 session_factory=None, max_details: int = 15,
                 http_get: Callable[[str], str] | None = None, sleep: Callable[[float], None] | None = None):
        self.channel = LinkedInChannel(sessions_dir, backend_order)
        self.sessions_dir = sessions_dir
        self._factory = session_factory  # tests inject a fake session
        self._session = None
        self.max_details = max_details
        self.notes: list[str] = []  # lines for the digest about the last search
        self._get = http_get
        self._sleep = sleep or time.sleep
        self._mcp_missing = False  # the LinkedIn add-on is not installed: details come from public job pages
        self._public_details = 0

    def _open(self):
        if self._session is None:
            if self._factory:
                self._session = self._factory().__enter__()
            else:
                cmd, args = server_command(self.sessions_dir)
                self._session = McpSession(cmd, args).__enter__()
        return self._session

    def close(self) -> None:
        if self._session is not None:
            try:
                self._session.call("close_session")
            except Exception:  # noqa: BLE001
                pass
            self._session.__exit__(None, None, None)
            self._session = None

    def check(self):
        return self.channel.check()

    def search(self, search_cfg: dict) -> list[Job]:
        """Public listing, one search per title and location. Three failures in a row stop the run's searches."""
        self.notes = []
        window = int(search_cfg["posted_within_days"]) * 86400
        jobs: dict[str, Job] = {}
        failed_in_row, last_error = 0, ""
        for kw in search_cfg["titles"] or search_cfg["keywords"]:
            for loc in search_cfg["locations"] or [{"name": ""}]:
                entry = loc if isinstance(loc, dict) else {"name": str(loc)}
                name, geo_id = str(entry.get("name", "")), str(entry.get("geo_id", ""))
                try:
                    cards = linkedin_public.search(kw, name, window, search_cfg["max_pages"], geo_id,
                                                   get=self._get, sleep=self._sleep)
                except Exception as ex:  # noqa: BLE001 - one search must not lose the others
                    failed_in_row, last_error = failed_in_row + 1, str(ex)[:100]
                    self.notes.append(f"linkedin: search '{kw}' in '{name}' failed ({last_error})")
                    if failed_in_row >= 3:
                        self.notes.append("linkedin: 3 searches failed in a row, the rest were skipped")
                        return self._result(jobs, last_error)
                    continue
                failed_in_row = 0
                self.channel.used.append("public")
                log.info("backend=public search keywords=%s location=%s results=%d", kw, name, len(cards))
                remote = name.strip().lower() == linkedin_public.REMOTE
                if cards and not remote and not geo_id and not _mentions(cards, name):
                    self.notes.append(f"linkedin: no result for '{name}' is located there; check the spelling "
                                      "(use an English city or country name)")
                for c in cards:
                    jobs.setdefault(c["id"], Job(c["id"], "linkedin", c["title"], c["company"], c["location"],
                                                 url=f"https://www.linkedin.com/jobs/view/{c['id']}/",
                                                 work_mode="remote" if remote else ""))
        return self._result(jobs, last_error)

    @staticmethod
    def _result(jobs: dict[str, Job], last_error: str) -> list[Job]:
        if not jobs and last_error:
            raise RuntimeError(f"LinkedIn job search failed: {last_error}")
        return list(jobs.values())

    def details(self, job: Job) -> Job:
        if not self._mcp_missing:
            try:
                s = self._open()
            except McpUnavailable:
                self._mcp_missing = True
                log.info("LinkedIn add-on not installed: reading public job pages for details (up to %d per run)",
                         self.max_details)
            else:
                res = s.call("get_job_details", job_id=job.id)
                self.channel.used.append("mcp")
                return parse_detail(res, job)
        return self._public_detail(job)

    def _public_detail(self, job: Job) -> Job:
        """Description from the public job page, politely: a pause before each, at most `max_details` per run."""
        if self._public_details >= self.max_details:
            return job
        self._public_details += 1
        self._sleep(linkedin_public.DETAIL_PAUSE)
        try:
            page = (self._get or linkedin_public.http_get)(linkedin_public.detail_url(job.id))
        except urllib.error.HTTPError as ex:
            if ex.code != 429:
                raise
            self._public_details = self.max_details  # LinkedIn asks us to slow down: no more pages this run
            log.info("LinkedIn public job pages: too many requests, the other details wait for the next run")
            return job
        self.channel.used.append("public")
        job.description = linkedin_public.parse_detail(page)["description"] or job.description
        return job

    def search_people(self, keywords: str, location: str = "") -> list[dict]:
        from ..recruiters import parse_people  # noqa: PLC0415

        res = self._open().call("search_people", keywords=keywords, location=location)
        self.channel.used.append("mcp")
        return parse_people(res)

    def connect(self, username: str, note: str | None = None) -> bool:
        res = self._open().call("connect_with_person", linkedin_username=username, note=note)
        text = str(res)[:300]
        return bool(res) and not re.search(r'"error"|failed|unable', text, re.I)
