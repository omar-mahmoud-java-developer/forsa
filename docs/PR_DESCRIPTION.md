## Usability v2: one-command start, CV import, free sources, explainable scores, truthful tailored CVs, web dashboard

Makes Forsa easy for anyone: `docker compose up` (or `uv tool install` + `forsa init --cv`), upload a CV, get real,
scored jobs from free sources in about a minute with zero keys, tailor the CV per job, track applications.

### Highlights
- **Onboarding:** CV (PDF/DOCX/TXT/MD) -> `master_cv.json` -> proposed profile and search; web wizard + `forsa init --cv`.
- **Free sources:** Remotive, Arbeitnow, Remote OK, Himalayas, Jobicy, HN Who-is-hiring, Greenhouse, Lever, Ashby;
  Adzuna (free key) and Apify (credit, fails soft). Normalised schema, dedupe across sources and runs.
- **Score 0-100** from six weighted factors with reasons; hard caps for jobs you cannot take.
- **Tailored CV per job** (CLI + dashboard): DOCX + PDF (single column), match report, diff, drafts; every line
  checked against the master CV or nothing is saved; PDF read back like an ATS; versions per job.
- **Dashboard:** React/Vite/TS/Tailwind, English + Arabic RTL, dark mode; feed, detail, tracker (kanban), CV versions,
  sources & runs, settings. Local-only API with Host + header guards; safety switches read-only.
- **Scout gaps built:** liveness + scam warnings, keyword gaps, add job by URL, outcome stats, ATS parse-back, HN source.
- **For maintainers:** `radar-scout` agent, `radar-improve` skill, issue drafts, CI with mypy, coverage, Playwright,
  Docker smoke test, gitleaks.

### Safety
Nothing sends, applies or connects. The old opt-in LinkedIn actions stay off by default and cannot be switched on from
the dashboard, API or Coach. No passwords stored. No scraping of sites that forbid it. Tailoring never invents facts.

### Verification
- `ruff check .` / `mypy` clean; `pytest`: 291 passed, 3 skipped, 86% coverage; `forsa eval` 13/13.
- Playwright: 7/7 (onboarding from CV -> feed -> detail -> tailor + download -> tracker -> versions -> sources -> settings -> Arabic/dark -> mobile).
- Clean-container audits: Docker 61 s and native uv 46 s from nothing to first real results (`docs/AUDIT.md`).
- gitleaks: no leaks in 36 commits; `forsa privacy-check` clean (also with the author's personal terms).
- `code-review` (medium): 10 findings, all fixed with regression tests.

Docs: `docs/REPORT.md`, `docs/AUDIT.md`, `docs/DECISIONS.md`, `docs/ARCHITECTURE.md`, `docs/FEATURE_GAPS.md`,
`docs/TOOLING.md`, `CONTRIBUTING.md#add-a-source`, `CHANGELOG.md` (0.2.0). Screenshots: `docs/screenshots/`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
