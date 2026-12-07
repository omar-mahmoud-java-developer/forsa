# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Himalayas.app remote jobs (public JSON API with search). Free, no key."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, iso_date, query_terms
from . import http
from .base import Provider, register

API = "https://himalayas.app/jobs/api/search"


def parse(data: dict) -> list[Job]:
    out = []
    for j in (data or {}).get("jobs", []):
        locs = j.get("locationRestrictions") or []
        lo, hi, cur = j.get("minSalary"), j.get("maxSalary"), j.get("currency") or ""
        out.append(finish(Job(
            id="himalayas-" + str(j.get("guid") or j.get("applicationLink") or j.get("title")).rsplit("/", 1)[-1][:80],
            source="himalayas", title=j.get("title", ""), company=j.get("companyName", ""),
            location=", ".join(locs) if locs else "Remote", url=j.get("guid") or j.get("applicationLink", ""),
            description=j.get("description") or j.get("excerpt", ""), work_mode="remote",
            posted_at=iso_date(j.get("pubDate")), salary=f"{lo}-{hi} {cur}".strip() if lo and hi else "",
            tags=list(j.get("categories") or [])[:15], apply_url=j.get("applicationLink", ""))))
    return out


@register("himalayas")
class HimalayasProvider(Provider):
    name = "himalayas"
    description = "Himalayas.app remote jobs (public API)"
    homepage = "https://himalayas.app"
    terms = "Free API; link back to Himalayas."
    probe_url = "https://himalayas.app/jobs/api?limit=1"

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def search(self, search_cfg: dict) -> list[Job]:
        jobs: dict[str, Job] = {}
        for q in query_terms(search_cfg):
            for j in parse(http.get_json(API, self.name, {"q": q, "sort": "recent"}, fetch=self.fetch)):
                jobs.setdefault(j.id, j)
        return list(jobs.values())
