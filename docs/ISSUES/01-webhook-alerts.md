# Push alerts to yourself (ntfy / Slack / Discord / Telegram webhook)

**Gap #7 in FEATURE_GAPS.md · impact 3 · effort 1 · guardrail OK (messages go only to the user)**

## Problem
New "best" jobs are only visible when the user opens the dashboard or the email digest.

## Proposal
`notify.mode: "webhook"` with `FORSA_WEBHOOK_URL` in `.env`. After each run, post a short text (title, company,
score, link) for new jobs with `tier == best`. Formats: ntfy (plain text), Slack/Discord (JSON `text`/`content`),
Telegram bot API (`sendMessage` to the user's own chat id).

## Acceptance
- Off by default; the URL never appears in logs or config.json.
- Recorded-request tests for each format; failures are one line in the run summary.
- `forsa doctor` checks the URL is reachable (HEAD) without posting.
