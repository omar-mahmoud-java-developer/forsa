# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Arbeitnow job board API (Europe, many in Germany; remote and visa-sponsorship flags). Free, no key."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, iso_date, relevant
from . import http
from .base import Provider, register

API = "https://www.arbeitnow.com/api/job-board-api"


def parse(data: dict) -> list[Job]:
    out = []
    for j in (data or {}).get("data", []):
        tags = list(j.get("tags") or []) + list(j.get("job_types") or [])
        job = finish(Job(
            id=f"arbeitnow-{j.get('slug')}", source="arbeitnow", title=j.get("title", ""),
            company=j.get("company_name", ""), location=j.get("location", ""), url=j.get("url", ""),
            description=j.get("description", ""), work_mode="remote" if j.get("remote") else "",
            posted_at=iso_date(j.get("created_at")), tags=tags[:15]))
        if j.get("visa_sponsorship"):
            job.extra["visa_sponsorship"] = True
        out.append(job)
    return out


@register("arbeitnow")
class ArbeitnowProvider(Provider):
    name = "arbeitnow"
    description = "Arbeitnow.com jobs in Europe (public API)"
    homepage = "https://www.arbeitnow.com"
    terms = "Free API; credit Arbeitnow as the source."
    probe_url = API

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def search(self, search_cfg: dict) -> list[Job]:
        out: list[Job] = []
        for page in range(1, int(self.options.get("pages", 2)) + 1):
            data = http.get_json(API, self.name, {"page": page}, fetch=self.fetch)
            batch = parse(data)
            out += [j for j in batch if relevant(j, search_cfg)]
            if not (data or {}).get("links", {}).get("next"):
                break
        return out
