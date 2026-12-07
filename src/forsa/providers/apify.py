# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Apify actors (opt-in). Runs ONE actor you choose and reads its dataset. Needs APIFY_TOKEN in .env.

Apify's free plan has a small monthly credit; when it is used up Apify answers 402/403. Forsa then reports one
clear line and the rest of the run goes on. Pick an actor whose terms you accept: actors that scrape sites may
break those sites' terms of service.

config.json:
  "plugin_options": {"apify": {"actor": "owner~actor-name", "input": {...}, "max_items": 100}}
The input may use {query} and {location}; they are filled from your first title and first location."""

from __future__ import annotations

import json
import os
import re

from ..models import Job
from ..normalize import finish, iso_date, query_terms
from . import http
from .base import Provider, register

RUN = "https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
LIMITS = "https://api.apify.com/v2/users/me/limits"
FIELDS = {
    "title": ("title", "jobTitle", "positionName", "position", "name"),
    "company": ("company", "companyName", "company_name", "employer"),
    "location": ("location", "jobLocation", "place", "city"),
    "url": ("url", "jobUrl", "link", "applyUrl", "externalApplyLink"),
    "description": ("description", "descriptionText", "jobDescription", "descriptionHtml", "text"),
    "posted": ("postedAt", "publishedAt", "datePosted", "date", "postingDateParsed"),
    "salary": ("salary", "salaryText", "salaryRange"),
}


def _pick(item: dict, key: str) -> str:
    for k in FIELDS[key]:
        v = item.get(k)
        if isinstance(v, dict):
            v = v.get("name") or v.get("displayName") or ""
        if v:
            return str(v)
    return ""


def parse(items: list, actor: str) -> list[Job]:
    out = []
    for i, it in enumerate(items or []):
        if not isinstance(it, dict):
            continue
        url = _pick(it, "url")
        jid = str(it.get("id") or it.get("jobId") or url or i)
        out.append(finish(Job(
            id=f"apify-{re.sub(r'[^A-Za-z0-9_-]', '', jid)[-60:]}", source="apify", title=_pick(it, "title"),
            company=_pick(it, "company"), location=_pick(it, "location"), url=url,
            description=_pick(it, "description"), posted_at=iso_date(_pick(it, "posted")), salary=_pick(it, "salary"),
            extra={"actor": actor})))
    return [j for j in out if j.title]


@register("apify")
class ApifyProvider(Provider):
    name = "apify"
    description = "Any Apify actor you choose (token; free monthly credit)"
    free = False
    needs = ("APIFY_TOKEN",)
    homepage = "https://apify.com"
    terms = "Paid platform with a free monthly credit; the actor's own terms apply."

    def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
        self.options, self.fetch = options or {}, fetch

    def _token(self) -> str:
        tok = os.environ.get("APIFY_TOKEN", "")
        if not tok:
            raise http.SourceError("apify: no token", "create one at console.apify.com/account/integrations and set "
                                   "APIFY_TOKEN in .env")
        return tok

    def search(self, search_cfg: dict) -> list[Job]:
        actor = str(self.options.get("actor", "")).replace("/", "~")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+~[A-Za-z0-9_.-]+", actor):
            raise http.SourceError("apify: no actor configured",
                                   'set sources.plugin_options.apify.actor, e.g. "owner~actor-name"')
        loc = next((str(x.get("name", x) if isinstance(x, dict) else x) for x in search_cfg["locations"]), "")
        def esc(v: str) -> str:
            return json.dumps(v)[1:-1]  # safe inside a JSON string

        raw = json.dumps(self.options.get("input", {})).replace("{query}", esc(query_terms(search_cfg, 1)[0])).replace(
            "{location}", esc(loc))
        try:
            items = http.get_json(RUN.format(actor=actor), self.name,
                                  {"token": self._token(), "limit": int(self.options.get("max_items", 100))},
                                  data=json.loads(raw), fetch=self.fetch, attempts=1)
        except http.SourceError as ex:
            if ex.status in (402, 403):
                raise http.SourceError("apify: the monthly free credit is used up or the token lacks access "
                                       f"(HTTP {ex.status})", "wait for the monthly reset, upgrade, or remove 'apify' "
                                       "from sources.enabled; the free sources still run", ex.status) from None
            raise
        return parse(items if isinstance(items, list) else [], actor)

    def quota(self) -> dict | None:
        try:
            data = http.get_json(LIMITS, self.name, {"token": self._token()}, fetch=self.fetch, attempts=1).get("data", {})
            return {"used": round(float(data["current"]["monthlyUsageUsd"]), 2),
                    "limit": float(data["limits"]["maxMonthlyUsageUsd"]), "unit": "USD this month"}
        except Exception:  # noqa: BLE001 - quota is informative only
            return None

    def check(self):
        st, msg = super().check()
        if st != "ok":
            return st, msg
        q = self.quota()
        if q and q["used"] >= q["limit"]:
            return "error", f"free credit used up ({q['used']}/{q['limit']} {q['unit']})"
        return "ok", f"token set; {q['used']}/{q['limit']} {q['unit']}" if q else "token set (quota unknown)"
