# Contributing

## Setup
```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
ruff check . && pytest && forsa eval
```

## Ground rules
- Never commit personal data, real job postings, recruiter names, CVs, cookies or sessions. Tests and evals
  use synthetic fixtures only. `tests/test_privacy_repo.py` and the CI secret scan enforce this.
- Safe by default: new actions must respect `safety.*` and go through `retry.RateLimiter`.
- Nothing may invent application answers; answers come from `profile.md`.
- Every source file starts with `# SPDX-License-Identifier: MIT`.
- **Sign your commits off (DCO):** `git commit -s`. By contributing you agree your work is licensed under
  this project's MIT license and that you have the right to submit it.

## Add a source

A source is **one file** in `src/forsa/providers/` behind one interface: `search(search_cfg) -> list[Job]`.
The pipeline, normalisation, dedupe, scoring, store, dashboard and tailoring need no changes.

Rules: read-only; prefer an official or documented public API; respect the site's terms and rate limits; never
scrape a site that forbids it, never work around bot checks, never ask for a password. Quick local try without
touching the repo: `forsa new-provider NAME` creates `plugins/NAME.py` in your data folder.

1. **Record a response** (once, by hand) and scrub it: keep 2-3 jobs, replace e-mails/names of people with
   `jobs@example.com` / placeholders. Save it as `tests/fixtures/sources/<name>.json`.
2. **Write the provider** `src/forsa/providers/<name>.py`:
   ```python
   # SPDX-License-Identifier: MIT
   from ..models import Job
   from ..normalize import finish, iso_date, query_terms
   from . import http
   from .base import Provider, register

   API = "https://example-board.com/api/jobs"

   def parse(data: dict) -> list[Job]:
       return [finish(Job(id=f"myboard-{j['id']}", source="myboard", title=j["title"], company=j["company"],
                          location=j.get("location", ""), url=j["url"], description=j.get("description", ""),
                          posted_at=iso_date(j.get("published")))) for j in data.get("jobs", [])]

   @register("myboard")
   class MyBoard(Provider):
       name = "myboard"
       description = "Example Board jobs (public API)"
       homepage = "https://example-board.com"
       terms = "Free API; link back to the posting."
       needs = ()              # e.g. ("MYBOARD_KEY",) -> doctor and the dashboard explain where to get it
       probe_url = API          # doctor checks it answers

       def __init__(self, options: dict | None = None, fetch: http.Fetch | None = None):
           self.options, self.fetch = options or {}, fetch   # options = sources.plugin_options.myboard

       def search(self, search_cfg: dict) -> list[Job]:
           jobs = {}
           for q in query_terms(search_cfg):       # the user's first titles
               for j in parse(http.get_json(API, self.name, {"q": q}, fetch=self.fetch)):
                   jobs.setdefault(j.id, j)
           return list(jobs.values())
   ```
   `http.get_json` gives you retries on 429/5xx, a size cap, public-URL checks and readable `SourceError`s
   (message + fix) for free. Raise `http.SourceError("myboard: ...", "what the user should do")` for anything the
   user can fix.
3. **Register it**: add the name to `BUILTINS` in `src/forsa/providers/__init__.py`.
4. **Test it** in `tests/test_sources.py`: add a row to the parametrised test with your fixture
   (`recorded("myboard.json")`), plus one test for each error the user can hit (missing key, empty config).
5. **Document it**: one row in the README source list and, if it needs a key, a commented line in
   `src/forsa/examples/.env.example` (copy it to `.env.example`).

Users enable it with `"sources": {"enabled": ["myboard"]}` or in the dashboard's onboarding.

## Checks before a pull request
```bash
ruff check . && mypy && pytest --cov --cov-fail-under=70 && forsa eval && forsa privacy-check
cd web && npm ci && npm run build && npx playwright test   # when the dashboard changed; commit src/forsa/web
```

## Dashboard development
`forsa serve` in a data folder, then `cd web && npm run dev` (Vite proxies `/api` to port 8000). Components in
`web/src/components/ui` are shadcn-style and owned by the repo. Every string goes through `web/src/lib/i18n.tsx`
(English and Arabic); check RTL and dark mode before you open the PR.

## Releases
Update `CHANGELOG.md` and the version in `pyproject.toml`, tag `vX.Y.Z`, push the tag. The release workflow
publishes to PyPI with trusted publishing (configure a pending publisher on pypi.org first).
