# Fresh-user audit

Run 1 (before the revamp, main @ 952b51b, 2026-12-07): a clean `python:3.12-slim` container with no config and no
keys, following the README literally; then `docker compose up` on a fresh clone; then the same flow as a user
driving it through Claude Code with `docs/ai-setup-prompt.md`.
Run 2 (after) is at the end of this file.

Severity: **blocker** = the user cannot reach first results; **major** = reaches them but with real pain or wrong
results; **minor** = polish.

| # | Issue | Where | Sev | Root cause | Fix |
|---|---|---|---|---|---|
| A1 | `docker compose up` on a fresh clone crashes with `IsADirectoryError: '/app/config.json'` (Python stack trace) and leaves root-owned `config.json/` and `profile.md/` **directories** in the clone | `docker-compose.yml` | blocker | compose bind-mounts files that do not exist yet; Docker creates directories | mount one data folder; container runs `init` on first start; web dashboard on `127.0.0.1:8000` |
| A2 | After `init --yes` the only source is `demo`: 5 synthetic jobs. No real job without LinkedIn | `init`, config defaults | blocker (for "first real results") | no free public source shipped besides an empty `rss` | ship free API sources (Remotive, Arbeitnow, Himalayas, ...) enabled by default |
| A3 | No way to start from a CV. `init` asks 12 questions and leaves "Jane Doe" fake values in `profile.md` (`--yes`) | `cmd_init` | major | no CV import | `init --cv my.pdf` parses CV -> `master_cv.json`, `profile.md`, titles, skills, seniority, locations; user confirms |
| A4 | Scores are opaque: `why` is a comma list ("title match, python, kw:api") and scores can saturate at 100 for unrelated reasons | `scoring.py` | major | additive points, no per-factor caps | 6-factor 0-100 score with stored breakdown and reasons |
| A5 | No tailored CV per job; only a 6-line template cover letter | pipeline | major | not built | `tailor` module: DOCX+PDF, diff, factuality check, versions |
| A6 | Dashboard is a static HTML file; cannot change status, filter well, upload a CV or trigger a run | `dashboard.py` | major | no server | FastAPI + React dashboard (`forsa serve`, `docker compose up`) |
| A7 | No tracker workflow: statuses only move forward and there is no "saved" or "ghosted"; cannot move a card back | `store.upsert_application` | major | rank-only status model | kanban statuses saved/applied/interview/offer/rejected/ghosted with explicit moves |
| A8 | Same job from two sources would appear twice | pipeline | major (once more sources exist) | id is per-source | cross-source dedupe fingerprint |
| A9 | Install via `pipx install "forsa[linkedin] @ git+..."` took ~95 s in a clean container and needs `git` + `pipx` installed first; README does not say so | README | minor | packaging | README lists prerequisites; `uv tool install` path; Docker path needs no Python |
| A10 | Every command prints a 3-line banner (author credit + a religious line) before output, which also lands in logs and piped output | `banner.py` | minor | always on | banner only on `--version`/`init`/`serve`; `FORSA_NO_BANNER=1` |
| A11 | `doctor` does not check sources' connectivity or quotas (only LinkedIn) | `doctor.py` | major | checks only config | each provider has `check()`; doctor probes free APIs (fast HEAD/GET) and Apify quota |
| A12 | Errors from a source show raw exception text (`FAILED (HTTP Error 403: Forbidden)`) with no hint | pipeline | minor | no error mapping | `SourceError` with human message + fix (e.g. "Apify free credit used up: ...") |
| A13 | `.env.example` lacks keys for new sources; no single list of env vars | `.env.example` | minor | n/a | documented `.env.example` with every variable |
| A14 | Claude Code path: the setup prompt asks the assistant to interview the user about everything a CV already says (titles, skills, years) | `docs/ai-setup-prompt.md` | major | no CV import | prompt starts with `forsa init --cv`, then confirm |
| A15 | AI assistants get no brief about the user's targets (only the generic SKILL.md) | `skills/` | minor | no rendered prompt | `forsa agent-prompt` renders `AGENT.md` from the profile |
| A16 | README Docker command needs `/w` writable by uid 1000; easy to hit permission errors on macOS/Linux | README | minor | non-root image | compose uses a named data folder and documents `UID`; image entrypoint creates folders |
| A17 | No CONTRIBUTING guide for writing a source beyond 19 lines; no fixtures pattern | docs | minor | n/a | full "add a source" guide with a recorded-fixture test |
| A18 | CI has no type check, coverage, frontend build or docker build | `ci.yml` | minor | n/a | add jobs |

Things that already worked well: `forsa init --yes && forsa run --dry-run` finished in under 1 s after install;
`doctor` output is clear; safety defaults are strict; no hardcoded personal paths in `src/` (only the author credit
in `banner.py`).

### Author-machine-only items (from the private Radar, for the record)
Checked against the author's private agent, which this project replaces for other people: absolute paths under the
author's home, a system prompt tuned to one stack/region/seniority, a local-only `~/.claude/skills/radar`, gitignored
`config.json`/`secrets.json` the code assumed, undocumented env vars, an Apify plan that returned 403 when the $5
credit was used up, Linux-only `run.sh` timers. None of these are present in Forsa's code; Forsa's equivalents are
generic (see ARCHITECTURE.md).
