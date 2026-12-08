# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""After applying: follow-up reminders, interview prep packs, and the people list with ready messages.

Everything here is a DRAFT for the user to copy. Nothing is sent."""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import onboarding, posts
from .cv.builder import GENERIC
from .notify import safe_name
from .paths import resolve
from .store import Store
from .tailor import match as matchmod
from .tailor import requirements

DRAFT = "DRAFT: Forsa never sends this. Copy it yourself."


def follow_ups(store: Store, cfg: dict, name: str = "") -> list[dict]:
    days = int(cfg["tracker"]["follow_up_days"])
    out = []
    for a in store.follow_ups(days):
        what = f"for the {a['title']} role" if (a.get("title") or "").strip() else f"to {a['company']}"
        text = (f"Hi,\n\nI applied {what} on {a['created'][:10]} and wanted to check in. I am still "
                f"very interested and happy to share anything else that helps.\n\nThank you,\n{name}".strip())
        out.append({**a, "due_since_days": days, "draft": text})
    return out


def _star(bullets: list[str], n: int = 4) -> list[str]:
    """Bullets with an outcome (a number) make the best interview stories."""
    ranked = sorted(bullets, key=lambda b: (not re.search(r"\d", b), -len(b)))
    return ranked[:n]


def prep_pack(root: Path, cfg: dict, store: Store, job_id: str) -> Path:
    """output/prep/<job>.md: what they ask vs your proof, gaps with talking points, stories, questions to ask."""
    job = store.get_job(job_id)
    if job is None:
        raise KeyError(job_id)
    master = onboarding.load_master(root) or {}
    terms = [x for x in master.get("skills", []) if x.lower() not in GENERIC]
    req = requirements.extract(job.get("description") or "", job["title"], terms)
    m: dict = matchmod.analyse(master, req) if master else {"rows": [], "gaps": [], "match": 0}
    bullets = [b for j in master.get("experience", []) for b in j.get("bullets", [])]
    lines = [f"# Interview prep: {job['title']} at {job['company'] or '?'}", "",
             f"Posting: {job['url'] or '-'}  ·  match with your CV: {m['match']}/100", "",
             "## What they ask for, and your proof", ""]
    for r in m["rows"]:
        ev = r["evidence"][0]["text"] if r["evidence"] else "(not in your CV)"
        lines.append(f"- **{r['skill']}** ({r['kind']}): {ev}")
    lines += ["", "## Gaps: be ready to talk about these honestly", ""]
    lines += [f"- {g}: what you know that is close, how you would learn it, and by when." for g in m["gaps"]] or ["- none"]
    lines += ["", "## Your strongest stories (Situation, Task, Action, Result)", ""]
    for b in _star(bullets):
        lines += [f"- {b}", "  - Situation: ...  Task: ...  Action: ...  Result: (the number above)"]
    lines += ["", "## Questions to ask them", "",
              "- What does success look like in the first 90 days?",
              "- What is the team working on now, and what is the hardest part?",
              "- How do you review code / work, and how often do you ship?",
              "- What are the next steps and the timeline?"]
    if req["required"]:
        lines.append(f"- How do you use {req['required'][0]} today, and what would you change about it?")
    folder = resolve(root, cfg["paths"]["output_dir"]) / "prep"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{safe_name(job_id)}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def message_for(person: dict, headline: str, name: str) -> str:
    first = (person.get("name") or "").split()[0] if person.get("name") else "there"
    why = person.get("why") or ""
    role = re.search(r"'([^']+)'", why)
    about = f" about the {role.group(1)} role" if role else ""
    me = re.split(r"\s+[|·]\s+", headline or "")[0] or "I"
    return (f"Hi {first}, I came across your{' post' if person.get('kind') == 'post author' else ' profile'}{about}. "
            f"I'm a {me.lower() if me != 'I' else 'candidate'} and would be glad to connect. {name}").strip()


def sync_people(store: Store) -> int:
    """Hiring contacts from jobs and authors of hiring posts join the people list."""
    added = 0
    for j in store.jobs(include_hidden=True):
        data = json.loads(j.get("data") or "{}")
        c = data.get("hiring_contact")
        if c:
            added += store.list_person(c, c.replace("-", " ").title(), "hiring team", f"posted '{j['title']}' at "
                                       f"{j['company']}", f"https://www.linkedin.com/in/{c}/")
    for p in store.posts():
        if p["status"] in ("drafted", "sent") and p.get("author"):
            key = p.get("author_url") or f"post:{p['id']}"
            role = posts.role(p)
            why = f"wrote a hiring post for '{role}'" if role else "wrote a hiring post you answered"
            added += store.list_person(key, p["author"], "post author", why,
                                       p.get("author_url") or p.get("url", ""))
    return added


def people(store: Store, headline: str, name: str) -> list[dict]:
    out = []
    for p in store.people():
        p = dict(p)
        p["kind"] = p.get("kind") or "recruiter"
        p["why"] = p.get("why") or "found by the recruiter search"
        p["message"] = message_for(p, headline, name)[:300]
        out.append(p)
    return sorted(out, key=lambda x: (x.get("contacted") or 0, x["kind"] != "hiring team"))
