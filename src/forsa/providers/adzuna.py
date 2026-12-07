# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Adzuna job search API (many countries, all job types). Needs a FREE app id + key from developer.adzuna.com,
set as ADZUNA_APP_ID and ADZUNA_APP_KEY in .env. Country is sources.plugin_options.adzuna.country (e.g. "gb", "de")."""

from __future__ import annotations

import os

from ..models import Job
from ..normalize import finish, iso_date, query_terms
from . import http
from .base import Provider, register

API = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"
COUNTRIES = {"at", "au", "be", "br", "ca", "ch", "de", "es", "fr", "gb", "in", "it", "mx", "nl", "nz", "pl", "sg",
             "us", "za"}


def parse(data: dict) -> list[Job]:
    out = []
    for j in (data or {}).get("results", []):
        lo, hi = j.get("salary_min"), j.get("salary_max")
        out.append(finish(Job(
            id=f"adzuna-{j.get('id')}", source="adzuna", title=j.get("title", ""),
            company=(j.get("company") or {}).get("display_name", ""),
            location=(j.get("location") or {}).get("display_name", ""), url=j.get("redirect_url", ""),
            description=j.get("description", ""), posted_at=iso_date(j.get("created")),
            salary=f"{int(lo):,}-{int(hi):,}" if lo and hi else "")))
    return out


@register("adzuna")
class AdzunaProvider(Provider):
    name = "adzuna"
    description = "Adzuna job search API (free key)"
    needs = ("ADZUNA_APP_ID", "ADZUNA_APP_KEY")
    homepage = "https://developer.adzuna.com"
    terms = "Free developer key; show 'Jobs by Adzuna' when you publish results."

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def search(self, search_cfg: dict) -> list[Job]:
        app_id, key = os.environ.get("ADZUNA_APP_ID", ""), os.environ.get("ADZUNA_APP_KEY", "")
        if not (app_id and key):
            raise http.SourceError("adzuna: no API key", "get a free key at developer.adzuna.com and set "
                                   "ADZUNA_APP_ID and ADZUNA_APP_KEY in .env")
        country = str(self.options.get("country", "gb")).lower()
        if country not in COUNTRIES:
            raise http.SourceError(f"adzuna: country '{country}' is not supported",
                                   f"use one of {', '.join(sorted(COUNTRIES))}")
        where = next((str(loc.get("name", loc) if isinstance(loc, dict) else loc) for loc in search_cfg["locations"]
                      if "remote" not in str(loc).lower()), "")
        jobs: dict[str, Job] = {}
        for q in query_terms(search_cfg):
            params = {"app_id": app_id, "app_key": key, "what": q, "where": where.split(",")[0],
                      "results_per_page": 50, "max_days_old": max(1, int(search_cfg["posted_within_days"]))}
            for j in parse(http.get_json(API.format(country=country), self.name, params, fetch=self.fetch)):
                jobs.setdefault(j.id, j)
        return list(jobs.values())
