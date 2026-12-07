# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Plain data types shared by providers and the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Job:
    id: str
    source: str
    title: str
    company: str = ""
    location: str = ""
    url: str = ""
    description: str = ""
    posted: str = ""
    work_mode: str = ""  # remote | hybrid | onsite | ""
    easy_apply: bool = False
    extra: dict[str, Any] = field(default_factory=dict)
    # normalized fields (see normalize.py); every source should fill what it knows
    posted_at: str = ""  # ISO date YYYY-MM-DD
    salary: str = ""  # as the source shows it, e.g. "60k-80k EUR"
    tags: list[str] = field(default_factory=list)
    apply_url: str = ""
    # filled by scoring
    score: int = 0
    tier: str = "skip"
    why: str = ""

    def to_row(self) -> dict[str, Any]:
        return {
            "id": self.id, "source": self.source, "title": self.title, "company": self.company,
            "location": self.location, "url": self.url, "description": self.description[:20000],
            "score": self.score, "tier": self.tier, "why": self.why, "easy_apply": self.easy_apply,
            "extra": self.extra, "posted_at": self.posted_at, "salary": self.salary, "work_mode": self.work_mode,
            "tags": self.tags, "apply_url": self.apply_url,
        }
