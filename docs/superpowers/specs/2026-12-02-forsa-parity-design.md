# Forsa feature parity with the author's private setup

Status: approved 2026-12-02; phase 0 done.

## Intent
People should be able to use Forsa and get what the author gets from their private job agent ("Radar"), installed from
one pasted prompt that asks the needed questions.

## Goals
- Every user-facing Radar feature exists in Forsa, driven by the user's own config and profile.
- One prompt (docs/ai-setup-prompt.md) installs, interviews, dry-runs and, only on explicit yes, switches actions on.
- Each phase ends with tests passing and a clean-machine install check.

## Non-goals
- Radar's development tooling (fix loop, auto worker, code-editing coach).
- Wuzzuf/Bayt page fetching: switched off in Radar too, because of bot checks. Their job-alert emails are in scope.

## Anti-goals (failure even if it works)
- Any private data, config, fixture or git history copied from Radar. Port behaviour by writing generic code with
  synthetic fixtures; run `forsa privacy-check` before every push.
- Anything sent, applied or connected without the user switching it on.
- Getting around bot checks or sign-in.

## Approaches
1. Publish the current Forsa now and add features later. Fastest; first users get much less than Radar.
2. Port the missing features into Forsa (CHOSEN by the author): one public project, matches Radar; takes several days.
3. Publish a scrubbed copy of Radar: complete at once, but Linux only, two projects, and one scrubbing mistake leaks
   private data.

## Gaps, in build order
| # | Phase | Today in Forsa |
|---|-------|----------------|
| 0 | LinkedIn location search through the public job listing, by place name | confirmed broken and fixed 2026-12-02 |
| 1 | Hiring posts: search, score, list; email the CV to posts that give an address (limits, duplicate rules, audit) | none |
| 2 | Scoring: locals-only and residency filters, experience bands, language requirements, abroad on-site, one penalty per reason | simple weights |
| 3 | Easy Apply: Radar's form handling and strict "never claim what the profile does not say" rules | experimental |
| 4 | Tracker: follow-up reminders, interview prep packs, Wuzzuf/Bayt/Naukrigulf alert emails, email commands | tracker + LinkedIn alerts |
| 5 | People list with ready messages (never sent by the tool); tabbed dashboard in Arabic and English | simple list and dashboard |
| 6 | Weekly and per-run limits, missed-run alarm, backups | daily limits only |
| 7 | Release, update the prompt, clean-machine test | v0.1.0 |

## Proposals (author may correct)
- AI: add an OpenAI-compatible provider (covers Gemini, Ollama, OpenAI) in phase 1, so users without Claude can use
  the writing features.
- Stay cross-platform (Linux, macOS, Windows).
- Post emails stay off until the user switches them on; the user approves the first batch.
- Nothing is pushed to GitHub without the author's yes, once per phase.

## Constraints
- Split the work into phases that can stop and resume.

## Left to the builder
Module layout, config key names, storage changes, test design.
