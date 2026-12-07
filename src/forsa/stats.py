# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Outcome analytics: your funnel, response rate by source and score band, tailored vs not."""

from __future__ import annotations

from .store import STATUSES, Store

RESPONDED = ("viewed", "interview", "offer")
REPLIED = ("interview", "offer", "rejected")


def _band(score) -> str:
    if score is None:
        return "unknown"
    return "80-100" if score >= 80 else "60-79" if score >= 60 else "0-59"


def compute(store: Store) -> dict:
    apps = store.applications()
    tailored_jobs = {v["job_id"] for v in store.cv_versions()}
    jobs = {j["id"]: j for j in store.jobs(include_hidden=True)}
    funnel = {s: 0 for s in STATUSES}
    groups: dict[str, dict[str, dict[str, int]]] = {"source": {}, "score": {}, "tailored": {}}
    for a in apps:
        funnel[a["status"]] = funnel.get(a["status"], 0) + 1
        if a["status"] == "saved":
            continue
        j = jobs.get(a.get("job_id") or "")
        keys = {"source": (j or {}).get("source") or a.get("source") or "manual",
                "score": _band((j or {}).get("score")),
                "tailored": "tailored CV" if (a.get("job_id") in tailored_jobs or a.get("cv_version")) else "base CV"}
        for g, k in keys.items():
            row = groups[g].setdefault(k, {"applied": 0, "replied": 0, "interviews": 0})
            row["applied"] += 1
            row["replied"] += a["status"] in REPLIED
            row["interviews"] += a["status"] in ("interview", "offer")
    sent = sum(v for k, v in funnel.items() if k != "saved")
    rates = {g: {k: {**v, "interview_rate": round(100 * v["interviews"] / v["applied"]) if v["applied"] else 0}
                 for k, v in rows.items()} for g, rows in groups.items()}
    runs = store.runs(50)
    return {"funnel": funnel, "applied_total": sent,
            "interview_rate": round(100 * (funnel["interview"] + funnel["offer"]) / sent) if sent else 0,
            "reply_rate": round(100 * sum(funnel[s] for s in REPLIED) / sent) if sent else 0,
            "by": rates, "jobs_total": len(jobs), "cv_versions": len(store.cv_versions()),
            "new_jobs_last_runs": [{"at": r["at"], "new": r["summary"].get("new_jobs", 0)} for r in runs[:14]][::-1]}


def format_text(s: dict) -> str:
    f = s["funnel"]
    lines = [" -> ".join(f"{k} {v}" for k, v in f.items()),
             f"reply rate {s['reply_rate']}% · interview rate {s['interview_rate']}% of {s['applied_total']} sent", ""]
    for g, rows in s["by"].items():
        if rows:
            parts = [f"{k}: {v['interviews']}/{v['applied']} interviews" for k, v in rows.items()]
            lines.append(f"by {g}: " + "; ".join(parts))
    lines.append(f"jobs stored: {s['jobs_total']} · tailored CV versions: {s['cv_versions']}")
    return "\n".join(lines) + "\n"
