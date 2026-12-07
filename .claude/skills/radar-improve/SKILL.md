---
name: radar-improve
description: Self-improvement loop for Forsa (Job Radar). Runs the radar-scout agent to compare Forsa with similar job-search tools, refreshes docs/FEATURE_GAPS.md, picks the top gaps that respect Forsa's guardrails, implements each one test-first on its own branch, and opens one pull request per feature. Use when the maintainer asks to "improve radar", "find missing features", "run the scout", or "what should we build next".
---

# radar-improve

Turns competitor research into small, tested pull requests. One feature = one branch = one PR.

## Guardrails (a gap that needs any of these is skipped and listed as CONFLICT)
- No automatic sending of messages, emails or applications. Drafts only unless a `safety.*` flag the user sets
  by hand already allows it. Never add a new `safety.*` default that is `true`.
- No stored passwords or session cookies for third-party sites. Sign-in stays in the user's own browser.
- Respect site terms and rate limits: prefer official/public APIs; never add scraping that a site forbids or
  that needs proxies or bot-check workarounds.
- Never invent CV facts. Anything that writes CV text must pass `forsa.tailor.factuality.check`.
- No personal data in code, fixtures, docs or commits. Fixtures are synthetic or scrubbed recorded responses.

## Steps

1. **Read the ground truth.** `README.md`, `docs/ARCHITECTURE.md`, `docs/FEATURE_GAPS.md`, `docs/DECISIONS.md`,
   `CONTRIBUTING.md`. Run `pytest -q` and note the baseline (must be green before you start).

2. **Run the scout.** Launch the `radar-scout` subagent (`.claude/agents/radar-scout.md`). If project agents are not
   loaded in this session, start a general-purpose agent and give it that file's body as its brief. Wait for its
   ranked gap table. Do not do the research yourself in the main thread.

3. **Refresh `docs/FEATURE_GAPS.md`.** Merge the new table with the existing one: keep the status of items already
   done, add new rows, re-rank by score = impact x (6 - effort), and mark CONFLICT rows. Commit this doc alone:
   `docs: refresh feature gaps (radar-scout YYYY-MM-DD)`.

4. **Pick.** Take the top 3 rows that are OK on guardrails, not done, and effort <= 3. If the maintainer named a
   number or a specific gap, follow that instead. For each pick, write a 5-line plan: user story, module(s),
   command/API/UI surface, tests, docs.

5. **Build each gap on its own branch** (`feat/gap-<slug>` from the default branch, or a git worktree):
   - Write the failing test first (pytest; recorded fixtures for any HTTP; Playwright only if UI changes).
   - Implement in the module the plan names. New job sources follow CONTRIBUTING.md ("Add a source").
   - Run: `ruff check . && mypy && pytest -q --cov --cov-fail-under=70 && forsa eval && forsa privacy-check`.
     If the dashboard changed: `cd web && npm run build && npx playwright test`, then commit `src/forsa/web`.
   - Update the docs the feature touches (README feature list, CHANGELOG "Unreleased", FEATURE_GAPS status).
   - Commit with a clear message and `git commit -s` (DCO).

6. **Open one PR per feature.** Before pushing, run gitleaks (`gitleaks detect --source . --redact`) and
   `forsa privacy-check`. Ask the maintainer before pushing unless they already said to. PR body: the gap row
   (impact, effort, seen in), what changed, how it was tested, screenshots for UI, and the guardrail check.

7. **Report.** A short table: gap -> PR link (or branch) -> tests added -> anything left as an issue draft in
   `docs/ISSUES/`. Gaps not built get an issue draft (problem, proposal, acceptance criteria, guardrail notes).

## Done when
- FEATURE_GAPS.md is refreshed and committed.
- Each picked gap has a green branch/PR with tests, or a written reason it was dropped.
- Nothing in the diff violates the guardrails above.
