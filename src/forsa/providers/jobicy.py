# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Jobicy remote jobs (public API). Free, no key; Jobicy asks for attribution and at most hourly polling."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, iso_date, query_terms
from . import http
from .base import Provider, register

API = "https://jobicy.com/api/jobs"  # the unified endpoint (v2/remote-jobs is legacy)


def parse(data: dict) -> list[Job]:
    out = []
    for j in (data or {}).get("jobs", []):
        lo = j.get("salaryMin") or j.get("annualSalaryMin")
        hi = j.get("salaryMax") or j.get("annualSalaryMax")
        cur = j.get("salaryCurrency") or ""
        out.append(finish(Job(
            id=f"jobicy-{j.get('id')}", source="jobicy", title=j.get("jobTitle", ""), company=j.get("companyName", ""),
            location=j.get("jobGeo", "") or "Remote", url=j.get("url", ""),
            description=j.get("jobDescription") or j.get("jobExcerpt", ""), work_mode="remote",
            posted_at=iso_date(j.get("pubDate")), salary=f"{lo}-{hi} {cur}".strip() if lo and hi else "",
            tags=[x for x in (j.get("jobIndustry") or []) + (j.get("jobType") or []) if isinstance(x, str)][:15])))
    return out


@register("jobicy")
class JobicyProvider(Provider):
    name = "jobicy"
    description = "Jobicy remote jobs (public API)"
    homepage = "https://jobicy.com"
    terms = "Free API; credit Jobicy and poll at most once an hour."
    probe_url = API + "?count=1"

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def search(self, search_cfg: dict) -> list[Job]:
        jobs: dict[str, Job] = {}
        for q in query_terms(search_cfg, 2):
            params = {"count": self.options.get("count", 50), "tag": q, "geo": self.options.get("geo", "")}
            for j in parse(http.get_json(API, self.name, params, fetch=self.fetch)):
                jobs.setdefault(j.id, j)
        return list(jobs.values())
