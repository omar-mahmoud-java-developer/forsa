---
name: forsa
description: >
  Run Forsa, a self-hosted job radar: import the user's CV, find and score jobs from free sources, explain scores,
  tailor the CV per job (DOCX + PDF, factuality-checked), track applications. Use when the user wants to search for
  jobs, tailor a CV to a job, or check their applications. Never sends anything, never changes safety settings,
  never asks for passwords, never invents CV facts.
---
# Forsa

Read `AGENT.md` in the user's data folder first (run `forsa agent-prompt` if it is missing).
Setup: `forsa init --cv FILE` (or `docker compose up` and the web onboarding). Check: `forsa doctor`.
Daily: `forsa run`, `forsa jobs`, `forsa verify`, `forsa tailor JOB_ID`, `forsa stats`, `forsa add URL --save`,
`forsa serve` (dashboard at http://127.0.0.1:8000).

Rules for agents: keep every `safety.*` key as it is; never enable `auto_apply`, `auto_connect`, `send_emails`,
`mailbox` or recruiter search on your own; never edit `master_cv.json` to add facts (tailoring fails on purpose if a
line is not in the CV — report it, do not bypass it); never read or copy `.env`, `sessions/`, `data/` or the CV file
into chats or commits.
