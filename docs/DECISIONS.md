# Decisions log (revamp/usability-v2)

Each entry: decision, alternatives, why. Made without asking, as the mission required; the maintainer can revisit any.

**D-01 Which repository.** The mission template had `<REPO_URL>` unfilled. Chosen: the public Forsa repo
(`omar-mahmoud-java-developer/forsa`), which is the open-source version of Job Radar. Alternative: the author's
private agent (never published, personal data inside). Why: the mission is about an open-source project for any user,
and the private one must never be pushed.

**D-02 Test CV.** `<PATH_TO_MY_CV>` was unfilled. Used the author's own CV PDF from outside the repo, only in a
scratch folder, for manual end-to-end checks. Tests use a synthetic CV (`tests/fixtures/cv/`). Nothing personal is
committed; `forsa privacy-check` and gitleaks run before push.

**D-03 Name of the command.** Kept `forsa` and added `radar` as an alias entry point (same `main`). Alternatives:
rename to `radar` (breaks existing users and docs) or only `forsa` (mission examples say `radar`).

**D-04 profile.yaml vs existing files.** The mission says `profile.yaml`. Forsa already has `config.json` (targeting,
strict schema, unknown keys rejected) and `profile.md` (facts and answers). Chosen: keep both, add `master_cv.json`,
and have `init` build all three from the CV. Alternative: a new YAML file (needs a YAML dependency, a migration and
duplicate validation). Why: no breaking change; every targeting value still comes from user files, never code.

**D-05 Guardrail "never auto-apply / never auto-send".** Forsa already had opt-in LinkedIn connect and experimental
Easy Apply behind `safety.*` flags that default to off and that no CLI flag, API call or Coach can switch on.
Chosen: keep them opt-in, make the API and dashboard unable to change any `safety.*` key, and add nothing new that
sends. Alternative: delete the features (breaks users who opted in). Everything new (tailoring, letters, outreach)
writes drafts only.

**D-06 Backend stack.** Kept the Python core and added FastAPI (as the mission suggests) in the same package. The
React build is served by the same process, so one container and one port. Alternative: separate Node server
(two processes, more to install).

**D-07 Third-party skills.** None downloaded. The installed Anthropic skills covered CV tailoring, ATS checks,
Playwright and skill creation, so there was nothing to vet. Recorded in `TOOLING.md`.

**D-08 Free sources first.** Added official public JSON APIs (Remotive, Arbeitnow, RemoteOK, Himalayas, Jobicy,
HN Algolia, Greenhouse/Lever/Ashby job boards) and kept LinkedIn's public listing. Did **not** add Indeed or
Glassdoor scraping (against their terms; JobSpy-style scrapers break, JobFunnel was archived for this). Apify is
opt-in with a token, and its 402/403 "credit used up" errors are shown as one clear line.

**D-09 New users get real results.** `init` now enables `remotive` + `arbeitnow` + `himalayas` next to `demo`
(free, no key) so the first run shows real jobs. `--offline` keeps demo only (used by tests and air-gapped users).

**D-10 Scoring.** Replaced the open-ended point sum with six weighted factors that always add to 0-100 (title 25,
skills 35, seniority 15, location/work mode 15, recency 5, language 5), weights configurable, reasons stored as
structured `breakdown`. Old `scoring.*` keys still accepted (mapped) so existing configs load.

**D-11 Tailoring without an LLM.** Default tailoring is deterministic: it reorders sections, bullets, skills and
projects by relevance and builds the summary only from sentences/skills in the master CV. An LLM, when configured,
may rephrase bullets, and every rephrased line must pass the factuality check or the original line is kept. Why:
works for free, and invention is impossible by construction in the default path.

**D-12 Factuality rule.** A tailored line passes if it is a master-CV line, or its content words (numbers, skills,
titles, organisations, dates) are all present in the master CV. Any number, date, title or skill not found fails the
generation (exit code 3 / HTTP 422) with the offending line.

**D-13 PDF engine.** reportlab (BSD, pure Python). Alternatives: WeasyPrint (needs system libs), LibreOffice
(huge), fpdf2 (LGPL). Arabic shaping in PDF is not supported yet (logged in BLOCKERS/issues); DOCX handles RTL.

**D-14 Dashboard security.** Binds to 127.0.0.1; in Docker the port is published on 127.0.0.1 only. No auth
(single-user, local). Uploaded files are size-limited and parsed, never executed. Safety keys are read-only in the API.

**D-15 Frontend components.** shadcn/ui components are copied source (not a package); generated the handful needed
(button, card, badge, input, tabs, dialog-like sheet) by hand in shadcn style with Radix-free markup to keep the
dependency set small and auditable. Tailwind v3 for a stable config.

**D-16 Telegram / NaukriGulf / Indeed.** Not built as scrapers (terms of service, bot checks). Telegram public
channels and regional boards can be added through `rss` (many have feeds via their own RSS) or a user plugin;
documented in CONTRIBUTING and an issue draft.

**D-17 Pushing.** The mission asks for a PR. The branch is pushed and a PR opened only after `privacy-check`,
gitleaks and tests pass; nothing is merged.

**D-18 Built dashboard is committed.** `web/` builds into `src/forsa/web/`, and that output is committed, so
`pipx install git+...` and wheels ship the dashboard without Node. CI rebuilds it and fails if the committed build
is stale. Alternative: build only in Docker/CI (pip users would get no UI).

**D-19 SQLite from the web server.** One connection per request with `check_same_thread=False` and WAL mode, so
the background run and dashboard reads do not block each other. Found by the E2E run (HTTP 500 under parallel
requests).

**D-20 Hiring-post emails: draft, then the user clicks send.** The author's private agent sends CV emails to
hiring posts automatically. Forsa writes every email as a draft (with a tailored CV) and sends one only when the user
clicks send AND has set `safety.send_emails: true` and `safety.dry_run: false` in config.json by hand. Caps: 10 a day,
one email per address per 7 days, a post shared twice gets one email, recipients only from the post text, an
LLM-written email is used only if it passes length, placeholder, never-mention and factuality checks. Scheduled
auto-send is not built; it can be added later as another explicit opt-in.
