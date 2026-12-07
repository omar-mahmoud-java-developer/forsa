# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Ashby job boards (public Posting API). Free, no key. sources.plugin_options.ashby.boards = ["company", ...]
(the name in jobs.ashbyhq.com/<name>)."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, iso_date
from . import http
from .base import register
from .greenhouse import _BoardProvider

API = "https://api.ashbyhq.com/posting-api/job-board/{board}"


def parse(data: dict, board: str) -> list[Job]:
    out = []
    for j in (data or {}).get("jobs", []):
        mode = "remote" if j.get("isRemote") else {"hybrid": "hybrid", "onsite": "onsite", "remote": "remote"}.get(
            str(j.get("workplaceType", "")).lower(), "")
        comp = (j.get("compensation") or {}).get("compensationTierSummary", "") or ""
        out.append(finish(Job(
            id=f"ashby-{board}-{j.get('id')}", source="ashby", title=j.get("title", ""), company=board,
            location=j.get("location", ""), url=j.get("jobUrl", ""),
            description=j.get("descriptionPlain") or j.get("descriptionHtml", ""), work_mode=mode,
            posted_at=iso_date(j.get("publishedAt")), salary=comp, apply_url=j.get("applyUrl", ""))))
    return out


@register("ashby")
class AshbyProvider(_BoardProvider):
    name = "ashby"
    description = "Company career pages hosted on Ashby (public API)"
    homepage = "https://developers.ashbyhq.com/docs/public-job-posting-api"
    terms = "Public Posting API, read-only."

    def fetch_board(self, board: str) -> list[Job]:
        return parse(http.get_json(API.format(board=board), self.name, {"includeCompensation": "true"},
                                   fetch=self.fetch), board)
