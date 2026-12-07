# Feature gaps (from radar-scout, 2026-12-07)

Produced by `.claude/agents/radar-scout.md`. Score = impact x (6 - effort). CONFLICT = clashes with a guardrail
(no unattended sending/applying, no stored passwords, respect site terms, never invent CV facts).

## Status of the top items
| # | Gap | Score | Status |
|---|---|---|---|
| 1 | Check a posting is still open; flag ghost/scam signals | 16 | **done** in this revamp (`forsa verify`, `liveness.py`) |
| 2 | Keyword-gap report per job (have-it vs lack-it) | 16 | **done** (`tailor` match report + dashboard Gaps panel) |
| 3 | Add any job by URL or pasted text | 16 | **done** (`forsa add`, `POST /api/jobs`) |
| 4 | Outcome analytics; rejected/ghosted statuses | 16 | **done** (`forsa stats`, kanban columns, `/api/stats`) |
| 5 | JobSpy provider (Indeed, Glassdoor) | 16 | CONFLICT (scrapes against site terms); not built, see `ISSUES/` |
| 6 | ATS parse check on the tailored PDF | 15 | **done** (text pulled back out of the PDF and checked) |
| 7 | Push alerts to yourself (ntfy/Slack/Discord webhook) | 15 | issue draft |
| 8 | Hacker News "Who is hiring" source | 15 | **done** (`hn` source, official Algolia API) |
| 9 | More ATS boards: Workable, SmartRecruiters, Recruitee | 12 | partly (Greenhouse, Lever, Ashby done); issue draft |
| 10 | Salary extraction + minimum-salary filter | 12 | issue draft |
| 11 | MCP server exposing Forsa (read/draft-only tools) | 12 | issue draft |
| 12 | JSON Resume / LinkedIn export import | 12 | issue draft |
| 13 | ICS export of interviews and follow-ups | 10 | issue draft |
| 14 | Reapply cooldown per company after rejection | 10 | issue draft |
| 15 | LLM provider fallback | 10 | issue draft |
| 16 | Daily/weekly targets | 10 | later |
| 17 | Contacts linked to each application | 8 | later |
| 18 | Offer comparison | 8 | later |
| 19 | Store ATS logins | 8 | CONFLICT: never |
| 20 | Unattended parallel auto-submit | 6 | CONFLICT: never |
| 21 | Fill Greenhouse/Lever/Workday forms then pause for the user | 5 | issue draft (fill-then-pause only) |

## Projects surveyed
career-ops (MIT), Reactive Resume (MIT), AIHawk Jobs Applier (MIT), Resume-Matcher (Apache-2.0), JobSpy (MIT),
JobFunnel (MIT, archived Dec 2025 over bot detection), JobSync (MIT), ApplyPilot (AGPL-3.0), ApplyMatic (MIT),
fergus/job-tracker, Huntr, Teal, Simplify, Jobright, hiring.cafe.

What they teach: tailoring tools win on keyword-gap visibility and ATS parse checks; trackers win on "save any job"
and funnel stats; scrapers of big boards keep breaking (JobFunnel archived), which supports Forsa's choice of
official/public APIs over scraping.

Rerun: ask Claude Code to run the `radar-improve` skill, which runs the scout and refreshes this file.
