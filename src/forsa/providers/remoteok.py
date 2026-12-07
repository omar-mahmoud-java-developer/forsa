# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Remote OK public API (remote jobs). Free, no key. Its terms ask you to link back and name Remote OK as the source."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, iso_date, relevant
from . import http
from .base import Provider, register

API = "https://remoteok.com/api"


def parse(data: list) -> list[Job]:
    out = []
    for j in data or []:
        if not isinstance(j, dict) or "position" not in j:
            continue  # the first element is the legal notice
        lo, hi = j.get("salary_min") or 0, j.get("salary_max") or 0
        salary = f"{lo:,}-{hi:,} USD" if lo and hi else ""
        out.append(finish(Job(
            id=f"remoteok-{j.get('id')}", source="remoteok", title=j.get("position", ""), company=j.get("company", ""),
            location=j.get("location", "") or "Remote", url=j.get("url", ""), description=j.get("description", ""),
            work_mode="remote", posted_at=iso_date(j.get("epoch") or j.get("date")), salary=salary,
            tags=list(j.get("tags") or [])[:15], apply_url=j.get("apply_url", ""))))
    return out


@register("remoteok")
class RemoteOkProvider(Provider):
    name = "remoteok"
    description = "Remote OK remote jobs (public API)"
    homepage = "https://remoteok.com"
    terms = "Free API; link back to Remote OK and mention it as the source."
    probe_url = API

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def search(self, search_cfg: dict) -> list[Job]:
        return [j for j in parse(http.get_json(API, self.name, fetch=self.fetch)) if relevant(j, search_cfg)]
