# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Greenhouse job boards (public Job Board API). Free, no key. List the companies you want in
sources.plugin_options.greenhouse.boards, e.g. ["stripe", "gitlab"] (the name in boards.greenhouse.io/<name>)."""

from __future__ import annotations

from ..models import Job
from ..normalize import finish, html_to_text, iso_date, relevant
from . import http
from .base import Provider, register

API = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"


def parse(data: dict, board: str) -> list[Job]:
    out = []
    for j in (data or {}).get("jobs", []):
        out.append(finish(Job(
            id=f"greenhouse-{board}-{j.get('id')}", source="greenhouse", title=j.get("title", ""),
            company=(j.get("company_name") or board).strip(), location=(j.get("location") or {}).get("name", ""),
            url=j.get("absolute_url", ""), description=html_to_text(j.get("content", "")),
            posted_at=iso_date(j.get("first_published") or j.get("updated_at")))))
    return out


class _BoardProvider(Provider):
    """Shared code for ATS boards: one request per configured company, filtered locally."""

    option_key = "boards"

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    @property
    def boards(self) -> list[str]:
        return [str(b).strip() for b in self.options.get(self.option_key, []) if str(b).strip()]

    def fetch_board(self, board: str) -> list[Job]:
        raise NotImplementedError

    def search(self, search_cfg: dict) -> list[Job]:
        if not self.boards:
            raise http.SourceError(f"{self.name}: no companies configured",
                                   f'add "plugin_options": {{"{self.name}": {{"{self.option_key}": ["company"]}}}} '
                                   "under sources in config.json")
        out, errors = [], []
        for b in self.boards:
            try:
                out += [j for j in self.fetch_board(b) if relevant(j, search_cfg)]
            except http.SourceError as ex:
                errors.append(str(ex))
        if errors and not out:
            raise http.SourceError("; ".join(errors[:3]))
        self.notes = [f"{self.name}: {e}" for e in errors]
        return out

    def check(self):
        return ("ok", f"{len(self.boards)} company board(s)") if self.boards else ("warn", "no companies configured")


@register("greenhouse")
class GreenhouseProvider(_BoardProvider):
    name = "greenhouse"
    description = "Company career pages hosted on Greenhouse (public API)"
    homepage = "https://developers.greenhouse.io/job-board.html"
    terms = "Public Job Board API, read-only."

    def fetch_board(self, board: str) -> list[Job]:
        return parse(http.get_json(API.format(board=board), self.name, {"content": "true"}, fetch=self.fetch), board)
