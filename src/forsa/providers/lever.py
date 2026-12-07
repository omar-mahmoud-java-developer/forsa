# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Lever job boards (public Postings API). Free, no key. sources.plugin_options.lever.boards = ["company", ...]
(the name in jobs.lever.co/<name>)."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, iso_date
from . import http
from .base import register
from .greenhouse import _BoardProvider

API = "https://api.lever.co/v0/postings/{board}"


def parse(data: list, board: str) -> list[Job]:
    out = []
    for j in data or []:
        cat = j.get("categories") or {}
        mode = {"remote": "remote", "hybrid": "hybrid", "on-site": "onsite", "onsite": "onsite"}.get(
            str(j.get("workplaceType", "")).lower(), "")
        out.append(finish(Job(
            id=f"lever-{board}-{j.get('id')}", source="lever", title=j.get("text", ""), company=board,
            location=cat.get("location", ""), url=j.get("hostedUrl", ""),
            description=j.get("descriptionPlain") or j.get("description", ""), work_mode=mode,
            posted_at=iso_date(j.get("createdAt")), tags=[t for t in (cat.get("team"), cat.get("commitment")) if t],
            apply_url=j.get("applyUrl", ""))))
    return out


@register("lever")
class LeverProvider(_BoardProvider):
    name = "lever"
    description = "Company career pages hosted on Lever (public API)"
    homepage = "https://github.com/lever/postings-api"
    terms = "Public Postings API, read-only."

    def fetch_board(self, board: str) -> list[Job]:
        return parse(http.get_json(API.format(board=board), self.name, {"mode": "json"}, fetch=self.fetch), board)
