# Changelog
All notable changes follow [Keep a Changelog](https://keepachangelog.com) and [SemVer](https://semver.org).

## [Unreleased]
### Fixed (found by watching a first-time setup)
- LinkedIn jobs came without descriptions in the Docker image (no LinkedIn add-on), so their scores were wrong and
  the log had one error per job. Details now come from the public job page (a pause before each, up to 15 per run,
  stop on "429 Too Many Requests"), with one log line.
- No city in the CV: the setup page now asks where you live and puts it first in the places and in profile.md.
- A generic job title from the CV ("Software Engineer") is narrowed with the CV's main skill ("Java Software
  Engineer"), so the search is not filled with unrelated stacks. Titles and years still come only from the CV.
- The setup page only offers AI writing that works on this machine (Claude Code is never inside Docker).
- `forsa jobs` prints the reasons under each job (`--short` for one line).
- `docker compose up` rebuilds the image, so an update is never hidden by an old image.
- Post emails: the role after "Hiring:" is read correctly, "Hi Beta Labs team," for companies, and no broken
  role name when the post does not say one.
- Setup prompt: asks Arabic or English first, one question at a time, does not ask titles or years again, and lets
  the setup page lead in Docker.

## [0.3.0] - 2026-12-08 (hiring posts)
### Added
- Hiring posts (Hacker News, LinkedIn post search, pasted): email drafts with a tailored CV; sending only on a click
  with `safety.send_emails` on; caps and repeat rules; `forsa posts …`; dashboard tab "Hiring posts".
- Follow-up reminders with draft notes, interview prep packs, and a People tab with ready messages.

## [0.2.0] - 2026-12-07 (usability revamp)
### Added
- `docker compose up` serves a web dashboard (React, English/Arabic RTL, light/dark) on 127.0.0.1:8000:
  onboarding, job feed with filters, job detail with score breakdown, tailored CV downloads, kanban tracker,
  CV versions, sources & runs, profile & settings. FastAPI REST API (`forsa serve`, docs at `/api/docs`).
- CV import (`forsa init --cv`, `forsa cv import`): PDF/DOCX/TXT/MD -> `master_cv.json` -> proposed profile and search.
- Free sources: Remotive, Arbeitnow, Remote OK, Himalayas, Jobicy, Hacker News "Who is hiring", Greenhouse, Lever,
  Ashby; key-based Adzuna and opt-in Apify (credit errors fail soft). Normalised schema and cross-source dedupe.
- Explainable 0-100 score with six weighted factors and stored reasons.
- Tailored CV per job (`forsa tailor`): requirements, gap report, DOCX + PDF, diff, drafts, factuality check,
  ATS read-back, versions.
- `forsa verify` (still open? + scam/ghost warnings), `forsa add URL|--text`, `forsa stats`, `forsa jobs`,
  `forsa agent-prompt`; kanban statuses saved/ghosted and manual moves; `radar` command alias.
- `doctor` checks each source (key, API, quota) and prints the fix; documented `.env.example`.
- `.claude/agents/radar-scout.md`, `.claude/skills/radar-improve/`; CI with mypy, coverage, Playwright, Docker.
### Changed
- Scoring weights now add up to 100 (`scoring.weights`); older `scoring.*` keys still load.
- Store schema v2 (migrates automatically). The credit banner shows only on `--version`, `init` and `serve`.
### Fixed
- LinkedIn job searches ignored the configured location and returned jobs near the signed-in account. Search now uses
  the public job listing; an unknown place name is reported, and one failed search no longer loses the others.
- A job seen again on a later run lost its Easy Apply mark, work mode and hiring contact.

## [0.1.0] - 2026-11-19
### Added
- Single CLI: `init`, `doctor`, `run`, `digest`, `coach`, `eval`, `status`, `answer`, `login`, `reset-session`, `schedule`.
- SQLite state store that persists between runs, with a permanent per-job attempt limit.
- Generic scoring from `config.json` and `profile.md` (any role, country or stack).
- Provider interface with `demo` and `linkedin` sources.
- Internal reach layer derived from Agent Reach v1.5.0 (MIT) and a direct MCP client for the pinned
  `mcp-server-linkedin==4.29.0` (no Node, no mcporter). Read-only Jina fallback for public pages.
- Safety defaults: `dry_run`, no auto apply/connect/send, rate limits, caps, profile-only answers.
- Plugin system (`./plugins`, entry points), `rss` provider, `new-provider`, `providers`, `templates`.
- `privacy-check` command and CI step; experimental Easy Apply browser driver (opt-in).
- Docs, agent skill, `llms.txt`, issue/PR templates, DCO check, `tools/set_owner.py`.
- Dashboard (`output/dashboard.html`), application tracker, opt-in read-only mailbox reader, opt-in recruiter search,
  digest e-mail to yourself when configured.
- Judge (LLM second opinion, advice only), hiring-contact extraction from LinkedIn job pages, GHCR image publishing.
### Security
- Pre-release audit: verified TLS for IMAP/SMTP, SSRF-safe fetching, defusedxml, linear-time mail parsing, safe links, path
  confinement, opt-in plugin import, stricter config validation, hardened Docker image and pinned CI actions
  (see docs/security-audit.md).
### Fixed (compared with the private predecessor)
- Easy Apply required-field detection uses attributes, not label text.
- Job state and attempt counts are never pruned or wiped.
