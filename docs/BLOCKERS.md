# Blockers

No phase was blocked. Things that needed more than one attempt, and limits that remain:

| Item | Attempts | Outcome |
|---|---|---|
| Docker image crashed with `No module named 'forsa.cv'` | 1: found that `.gitignore` `cv/` matched `src/forsa/cv` | fixed (root-anchored patterns + a test that fails if any source file is git-ignored) |
| HTTP 500 on parallel dashboard requests | 1: reproduced with parallel curl; SQLite objects used across threads | fixed (`check_same_thread=False`, WAL, one connection per request) |
| Host port 8000 busy on the test machine | 1 | `FORSA_PORT` variable in compose |
| Jobicy legacy endpoint notice | 1 | moved to the unified `/api/jobs` endpoint |
| Arabic text in the PDF CV | not attempted | reportlab needs a shaping step (python-bidi + arabic-reshaper) and an Arabic font file; DOCX handles RTL. Issue to open. |
| Indeed / Glassdoor / NaukriGulf / Telegram scraping | not attempted on purpose | against their terms (see `ISSUES/10-indeed-glassdoor.md`) |
| Pushing and opening the PR | see PR_DESCRIPTION.md | done with the maintainer's GitHub login on this machine |
