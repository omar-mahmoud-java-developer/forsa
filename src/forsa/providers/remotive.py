# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Remotive public API (remote jobs). Free, no key. Remotive asks API users to link back and not to poll often."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, iso_date, query_terms
from . import http
from .base import Provider, register

API = "https://remotive.com/api/remote-jobs"


def parse(data: dict) -> list[Job]:
    out = []
    for j in (data or {}).get("jobs", []):
        out.append(finish(Job(
            id=f"remotive-{j.get('id')}", source="remotive", title=j.get("title", ""),
            company=j.get("company_name", ""), location=j.get("candidate_required_location", "") or "Remote",
            url=j.get("url", ""), description=j.get("description", ""), work_mode="remote",
            posted_at=iso_date(j.get("publication_date")), salary=j.get("salary", "") or "",
            tags=list(j.get("tags") or [])[:15])))
    return out


@register("remotive")
class RemotiveProvider(Provider):
    name = "remotive"
    description = "Remotive.com remote jobs (public API)"
    homepage = "https://remotive.com"
    terms = "Free API; link back to Remotive and keep requests to a few per day."
    probe_url = API + "?limit=1"

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def search(self, search_cfg: dict) -> list[Job]:
        jobs: dict[str, Job] = {}
        for q in query_terms(search_cfg):
            data = http.get_json(API, self.name, {"search": q, "limit": self.options.get("limit", 50)}, fetch=self.fetch)
            for j in parse(data):
                jobs.setdefault(j.id, j)
        return list(jobs.values())
