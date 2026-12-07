# Revamp report: usability v2 (branch `revamp/usability-v2`, 2026-12-07)

## Outcome against the Definition of Done

| Item | Status | Evidence |
|---|---|---|
| Clone -> first job results in <= 5 min, zero paid keys, clean container | **done** | Docker: 61 s (build 49 s). Native uv: 46 s. 161 real jobs. `docs/AUDIT.md` run 2 |
| Nothing user-specific hardcoded | **done** | Targeting from `config.json`, facts from `profile.md` / `master_cv.json`; AI brief rendered from them (`AGENT.md`); privacy-check with the author's CV terms finds nothing |
| Tailored CV (DOCX + PDF) per job from CLI and dashboard, factuality passing | **done** | `forsa tailor`, "Tailor my CV" button; `tests/test_tailor.py`, E2E test 3, container run |
| Dashboard with `docker compose up`, E2E passing | **done** | 7/7 Playwright tests; CI job runs them and a Docker smoke test |
| radar-scout agent + radar-improve skill, >= 3 gaps implemented | **done** | `.claude/agents/radar-scout.md`, `.claude/skills/radar-improve/SKILL.md`; 6 gaps built (below) |
| CI green, secret scan clean, docs updated | **local: green**; GitHub run on the PR | ruff, mypy, 291 pytest (86% coverage), evals 13/13, privacy-check, gitleaks "no leaks found" on 36 commits, Docker build |
| This report | **done** | |

## What changed
- **Onboarding:** `forsa init --cv FILE` and a web wizard. CV (PDF/DOCX/TXT/MD) -> `master_cv.json` -> proposed titles,
  places, work modes, skills with years from dated jobs, seniority, languages. Nothing guessed; empty stays empty.
- **Sources:** 9 free (Remotive, Arbeitnow, Remote OK, Himalayas, Jobicy, HN Who-is-hiring, Greenhouse, Lever,
  Ashby) + Adzuna (free key) + Apify (credit, fails soft on 402/403) + existing RSS and LinkedIn public listing.
  One polite HTTP layer with readable errors and fixes. Recorded-response tests for each.
- **Normalise + dedupe:** one schema, canonical URLs, fingerprint dedupe within and across runs ("also on").
- **Scoring:** 0-100 from six weighted factors with stored reasons; hard caps for locals-only jobs, languages you do
  not speak, unwanted work modes, restricted remote.
- **Tailoring:** requirements (required vs preferred), gap analysis with proof lines, truthful reordering and
  equivalent-term mirroring, DOCX + PDF single-column, diff, drafts, factuality gate, ATS read-back, versions.
- **Dashboard:** FastAPI + React/Vite/TS/Tailwind, shadcn-style components, Arabic RTL and dark mode, local-only
  with Host and header guards, safety switches read-only.
- **Gaps from the scout implemented:** posting liveness + scam/ghost warnings (#1), keyword-gap report (#2), add a
  job by URL/text (#3), outcome stats + rejected/ghosted statuses (#4), ATS parse-back on the PDF (#6), HN source (#8).
- **Ops:** `docker compose up` (named volume, 127.0.0.1, health check), `doctor` per source, `.env.example`,
  `radar` alias, CI (ruff, mypy, coverage >= 70, web build check, Playwright, Docker, gitleaks, DCO).
- **Agents:** radar-scout (research), radar-improve (scout -> gaps -> one PR per feature), 10 issue drafts.

## Friction before / after
| Before (run 1) | After (run 2) |
|---|---|
| `docker compose up` crashed with a stack trace and left root-owned folders | dashboard on :8000 in ~1 min |
| first run = 5 synthetic jobs unless you set up LinkedIn | 161 real jobs, no account |
| 12 questions and a fake "Jane Doe" profile | upload CV, confirm 3 fields |
| "title match, python, kw:api" | per-factor points and reasons |
| no tailored CV | DOCX + PDF + report + diff + drafts, checked against your CV |
| static HTML dashboard | interactive dashboard with tracker, versions, sources, settings |
| doctor ignored sources | doctor checks keys, API reachability, quota, with the fix |

## Decisions
See `docs/DECISIONS.md` (D-01 .. D-19). The important ones: public Forsa repo chosen (D-01); `forsa` kept with a
`radar` alias (D-03); `config.json` + `profile.md` + `master_cv.json` instead of `profile.yaml` (D-04); existing opt-in
LinkedIn actions kept off and unchangeable from the API (D-05); deterministic tailoring with an optional, checked LLM
rewording (D-11, D-12); no scraping of boards that forbid it (D-08, D-16); built dashboard committed (D-18).

## Code review
The `code-review` skill (medium) found 10 issues on the branch (6 important: restricted-remote detection, init
overwrite guard, lost "also on" links, SPA-fragment URL merges, concurrent migration, liveness false "closed"). All 10
were fixed with regression tests (`tests/test_review_fixes.py`).

## Remaining (see `docs/BLOCKERS.md`, `docs/ISSUES/`)
- Backend reason strings are English inside the Arabic UI; Arabic shaping in the PDF writer.
- Touch drag-and-drop on the kanban (the per-card menu works).
- LinkedIn MCP backend only in the `WITH_LINKEDIN=1` image.

## Next steps (roadmap)
1. Webhook alerts to yourself (ntfy/Slack/Discord/Telegram bot) — issue 01.
2. Workable / SmartRecruiters / Recruitee / Personio boards — issue 02.
3. Salary parsing + minimum-salary factor — issue 03.
4. Forsa MCP server with read/draft-only tools for Claude Desktop/Code — issue 04.
5. JSON Resume / LinkedIn export import — issue 05; OpenAI-compatible LLM + fallback — issue 08.
6. Localise backend reasons (message ids + EN/AR tables) and Arabic PDF shaping.
7. Fill-then-pause application assistant for Greenhouse/Lever/Ashby — issue 09.
8. Run `radar-improve` monthly to refresh `FEATURE_GAPS.md`.
