# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""tailor_job: one call used by `forsa tailor JOB_ID` and the dashboard's "Tailor CV" button."""

from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

from .. import onboarding
from ..cv.parser import total_years
from ..notify import safe_name
from ..paths import resolve
from . import build, export, factuality, letters, match, requirements


class TailorError(RuntimeError):
    """Cannot tailor (no master CV, unknown job). The message says what to do."""


class FactualityError(TailorError):
    """The tailored CV contains a claim that is not in the master CV. Nothing is saved."""

    def __init__(self, problems: list[dict]):
        self.problems = problems
        first = problems[0]
        super().__init__(f"{len(problems)} line(s) cannot be traced to your CV, e.g. [{first['where']}] "
                         f"'{first['text'][:80]}': {first['why']}")


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s or "").strip("_")[:40] or "x"


def tailor_job(root: Path, cfg: dict, store, job_id: str, llm=None, rephrase: bool = False,
               cover_letter: bool = True) -> dict:
    master = onboarding.load_master(root)
    if not master:
        raise TailorError("no master CV yet: run `forsa cv import YOUR_CV.pdf` (or upload it in the dashboard)")
    job = store.get_job(job_id)
    if job is None:
        raise TailorError(f"unknown job '{job_id}': see `forsa jobs` for ids")
    job_text = f"{job['title']}\n{job.get('description') or ''}"
    from ..cv.builder import GENERIC  # noqa: PLC0415

    extra_terms = [x for x in master.get("skills", []) if x.lower() not in GENERIC and len(x) < 40]
    req = requirements.extract(job.get("description") or "", job["title"], extra_terms)
    m = match.analyse(master, req)
    tailored, changes = build.build(master, req, job_text)
    if rephrase and llm is not None and getattr(llm, "enabled", False):
        changes += letters.rephrase_bullets(tailored, master, req, job, llm)
    problems = factuality.check(tailored, master)
    if problems:
        raise FactualityError(problems)

    pdf = export.to_pdf(tailored)
    ats = export.ats_check(pdf, tailored, req["required"][:15])
    version = store.next_cv_version(job_id)
    folder = resolve(root, cfg["paths"]["output_dir"]) / "cv" / safe_name(job_id) / f"v{version}"
    folder.mkdir(parents=True, exist_ok=True)
    name = _slug(master.get("contact", {}).get("name", "CV"))
    stem = f"{name}_{_slug(job['company'])}_CV"
    files = {
        "pdf": folder / f"{stem}.pdf", "docx": folder / f"{stem}.docx", "md": folder / "cv.md",
        "report": folder / "match.md", "diff": folder / "diff.txt", "json": folder / "tailored.json",
    }
    files["pdf"].write_bytes(pdf)
    files["docx"].write_bytes(export.to_docx(tailored))
    files["md"].write_text(export.to_markdown(tailored), encoding="utf-8")
    files["report"].write_text(match.report_md(job, req, m, total_years(master)), encoding="utf-8")
    diff = "".join(difflib.unified_diff(export.to_text(_plain(master)).splitlines(True),
                                        export.to_text(tailored).splitlines(True), "master_cv", "tailored_cv"))
    files["diff"].write_text("Changes:\n" + "\n".join(f"- {c}" for c in changes) + "\n\n" + diff, encoding="utf-8")
    meta = {"job": {k: job[k] for k in ("id", "title", "company", "location", "url")}, "version": version,
            "requirements": req, "match": m, "changes": changes, "ats": ats, "factuality": "pass"}
    files["json"].write_text(json.dumps({**meta, "cv": tailored}, indent=2, ensure_ascii=False), encoding="utf-8")
    if cover_letter:
        files["cover"] = folder / "cover_letter.md"
        files["outreach"] = folder / "outreach.md"
        cl, out = letters.drafts(root, master, job, m, llm)
        files["cover"].write_text(cl, encoding="utf-8")
        files["outreach"].write_text(out, encoding="utf-8")
    store.add_cv_version(job_id, str(folder.relative_to(root)), m["match"], "pass",
                         "pass" if ats["ok"] else "warn: " + ", ".join(k for k, v in ats["checks"].items() if not v))
    return {**meta, "folder": str(folder), "files": {k: str(v.relative_to(root)) for k, v in files.items()}}


def _plain(master: dict) -> dict:
    return {k: v for k, v in master.items() if k != "raw_text"}
