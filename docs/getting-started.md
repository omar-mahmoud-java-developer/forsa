# Getting started

You need Python 3.11+ (3.12.4+ for the LinkedIn source). Windows, macOS and Linux are supported.

## 1. Install
```bash
pipx install "forsa[linkedin] @ git+https://github.com/omar-mahmoud-java-developer/forsa.git"
# after the first PyPI release: pipx install "forsa[linkedin]"
```
From a clone: `pip install -e ".[dev]"`. Extras: `[linkedin]` (MCP client + pinned server), `[llm]` (Anthropic API),
`[apply]` (experimental Easy Apply browser).

## 2. Create your folder from your CV
```bash
mkdir my-job-search && cd my-job-search
forsa init --cv ~/path/to/cv.pdf
```
It reads your CV (PDF, DOCX, TXT or MD) into **`master_cv.json`**, proposes titles, places, work modes, skills and
seniority, asks you to confirm them and which sources to use, then writes **`config.json`**, **`profile.md`**,
**`.env`** and **`AGENT.md`** (all git-ignored) and runs `doctor`. Without a CV it uses example values;
`--yes` accepts the proposal without questions; `--offline` uses only the synthetic demo source.
Prefer a browser? `forsa serve` (or `docker compose up` in the repo) shows the same setup as a web page.

## 3. Tell it who you are (`profile.md`)
Edit `profile.md`: contact details, `years_experience`, skills with years, and ready answers. It is the **only**
source for application answers; anything it does not say is skipped and flagged.
See [configuration](configuration.md#profilemd).

## 4. Find jobs, then look at them
```bash
forsa run          # free sources, no keys; nothing is ever sent
forsa jobs         # ids, scores and fit
forsa serve        # dashboard: http://127.0.0.1:8000
forsa tailor JOB_ID
```
Each job shows a 0-100 score with the reason per factor. `forsa tailor` writes a tailored CV (DOCX + PDF), a match
report, a diff and drafts to `output/cv/<job>/vN/`.

## 5. Use real sources
- **RSS/Atom feeds** (any board that offers one):
  `"sources": {"enabled": ["rss"], "rss": {"feeds": [{"name": "Board", "url": "https://..."}]}}`
- **LinkedIn**: add `"linkedin"` to `sources.enabled`, run `forsa login`, sign in in the browser window yourself,
  then `forsa doctor`. See [LinkedIn setup](linkedin-setup.md) and read the [disclaimer](../DISCLAIMER.md).
- **Your own source**: `forsa new-provider myboard` ([adding sources](adding-sources.md)).

## 6. Review, then (optionally) go live
Read several dry-run digests first. Only when you trust them, change the safety switches **by hand** in
`config.json` (`dry_run`, `auto_apply`, `auto_connect`, `send_emails`) and keep the limits low.
`forsa answer "question" "answer"` teaches the profile new answers. `forsa coach` suggests improvements.

## 7. Schedule it
`forsa schedule cron|systemd|windows` prints ready snippets with your paths and times.

## Daily commands
`run --dry-run` · `status` · `digest` · `answer` · `coach` · `doctor` · `eval` · `providers` · `templates` ·
`privacy-check`
