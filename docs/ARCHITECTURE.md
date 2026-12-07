# Architecture

Forsa (فرصة, "opportunity") is a self-hosted job-search agent. It finds jobs from free and opt-in sources, scores
them against **your** profile with reasons, tailors your CV per job (truthfully), tracks your applications, and
never sends anything on its own unless you switch a safety flag on yourself.

## Components

```mermaid
flowchart LR
  subgraph UI
    CLI["forsa / radar CLI"]
    WEB["Dashboard (React, static files)"]
  end
  WEB -->|REST /api| API["FastAPI app (forsa.api)"]
  CLI --> P
  API --> P["pipeline"]
  API --> T["tailor"]
  P --> REG["source registry (providers/)"]
  REG --> FREE["free: remotive, arbeitnow, remoteok, himalayas, jobicy, hn, greenhouse, lever, ashby, rss, linkedin public listing"]
  REG --> KEYS["opt-in keys: adzuna, apify"]
  REG --> LI["LinkedIn MCP (sign-in, details, people)"]
  P --> N["normalize + dedupe"] --> SC["scoring (0-100 + breakdown)"]
  SC --> S[("SQLite data/forsa.sqlite")]
  T --> MCV["master_cv.json"] --> TCV["tailored CV DOCX+PDF, diff, letter, outreach"]
  TCV --> FC["factuality check + ATS parse-back"]
  T --> S
  P --> LLM["LLM (none / anthropic / claude-cli), text only, no tools"]
```

| Module | Role |
|---|---|
| `cli.py` | every command (`init`, `doctor`, `run`, `serve`, `tailor`, `add`, `verify`, `stats`, ...). `forsa` and `radar` are the same program. |
| `config.py` | `config.json` over strict defaults; unknown keys are errors; safety keys only a human may change. |
| `profile.py` | `profile.md`: facts, skills with years, saved answers. Only source of truth for application answers. |
| `cvimport/` | read PDF/DOCX/TXT/MD CVs; parse into `master_cv.json`; propose `profile.md` + search settings. |
| `providers/` | one file per source behind `Provider.search(search_cfg) -> list[Job]`, registered by name. |
| `normalize.py` | one `Job` schema across sources; canonical URL; cross-source dedupe fingerprint. |
| `scoring.py` | explainable 0-100 score: title, skills, seniority, location/work mode, recency, language. Reasons stored next to the score. |
| `pipeline.py` | fetch -> normalize/dedupe -> score -> advice/drafts -> (opt-in) connect/apply -> digest + dashboard. |
| `tailor/` | requirements extraction, gap analysis, tailored CV, DOCX/PDF export, diff, cover letter + outreach drafts, factuality check, versions. |
| `liveness.py` | is a posting still open? flags ghost/scam signals. |
| `store.py` | SQLite (schema v2): jobs, attempts, flags, applications (kanban), people, judge, runs, source runs, CV versions. |
| `api.py` | FastAPI REST API + serves the built dashboard. Binds to 127.0.0.1 by default. |
| `web/` | React + Vite + TypeScript + Tailwind dashboard (RTL/Arabic, dark mode). |
| `doctor.py` | checks config, keys, sources, connectivity, quotas; prints the exact fix. |
| `agentprompt.py` | renders `AGENT.md` (a CLAUDE.md-style brief) from the user's profile for any AI assistant. |
| `llm.py` | one text-in/text-out call, no tools, output validated. |
| `reach/` | LinkedIn MCP client and public-page helpers (derived from Agent Reach, MIT). |

## Data flow of one run
1. Each enabled source runs `search(search_cfg)`. A failing or quota-limited source becomes one line in the run
   summary (`source_runs` table), never a stack trace.
2. Jobs are normalized (`normalize.py`) and deduplicated across sources (same company + title + place, or same
   canonical URL). The first source wins; the others are listed in `job.extra.also_on`.
3. Each job is scored 0-100; `job.extra.breakdown` keeps the points per factor and the reasons.
4. Optional LLM advice and drafts (text only). Template drafts without an LLM.
5. Connect/apply steps exist for LinkedIn but are **off** unless `safety.*` flags are switched on by hand.
6. Digest + static dashboard written to `output/`; the web dashboard reads the same SQLite file.

## Files a user has
`config.json` (search + scoring + sources), `profile.md` (facts + answers), `master_cv.json` (structured CV),
`.env` (keys, optional), `data/` (SQLite), `output/` (digest, dashboard, `cv/<job>/vN/`), `sessions/` (LinkedIn
browser session, optional). All git-ignored.

## External dependencies and accounts

| Needed for | Account / key | Cost |
|---|---|---|
| First results | none (demo + free public APIs) | free |
| Remotive, Arbeitnow, RemoteOK, Himalayas, Jobicy, HN, Greenhouse/Lever/Ashby boards | none | free; each asks for attribution and polite use |
| LinkedIn public listing | none | free; rate limited by LinkedIn |
| LinkedIn details/people/connect | your LinkedIn sign-in in a browser window (`forsa login`) | free; ToS risk |
| Adzuna | free app id + key from developer.adzuna.com | free tier |
| Apify actors | `APIFY_TOKEN` | free $5/month credit; HTTP 402/403 when used up, handled softly |
| AI writing (optional) | Claude Code CLI login, or `ANTHROPIC_API_KEY` | subscription / pay per use |
| Email digest / mailbox reading | SMTP/IMAP app password in `.env` | free |

## How the author's private setup differs (reference only)
The author also runs a private, unpublished agent ("Radar") tuned to one person. It used hard-coded targeting
(one stack, one region, one experience level), a hand-written system prompt, Telegram and regional job-alert
emails, paid scraping actors and local-only scheduling. None of that code or data is in this repository. Forsa
reaches the same features with everything driven from `config.json`, `profile.md` and `master_cv.json`.
