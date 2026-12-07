# Plan: hiring posts, follow-ups, interview prep, people list (Radar parity, Omar's order 2026-12-07)

Source: Omar's answer on the decisions page (next = posts; note lists posts + CV email, follow-ups, prep packs,
people with ready messages). Spec: docs/superpowers/specs/2026-12-02-forsa-parity-design.md phases 1, 4, 5.

## Safety choice (D-20)
Radar auto-sends CV emails. Forsa's guardrail is drafts first. Chosen: every email is a draft; sending needs
`safety.send_emails: true` in config.json (set by hand, once) AND a click per email (`forsa posts send ID` or the
dashboard button). Caps: `posts.max_sends_per_day` (10), one email per address per 7 days, the same post shared twice
(>= 75% word overlap) is mailed once. Omar can ask for scheduled auto-send later.

## Tasks
1. `posts.py` + store table `posts`: emails in text (no no-reply/example), hiring vs open-to-work, closed, locals-only,
   score (same scorer as jobs), duplicate detection, repeat rule, skip reasons (one function for pick and audit).
2. Post sources: LinkedIn `search_posts` through the signed-in MCP server (opt-in, `posts.searches`), HN comments
   that give an email, `forsa posts add --text FILE`.
3. Draft per post: tailored CV (existing tailor on a job built from the post) + short email from a template using only
   CV facts; optional LLM email accepted only if it passes length/placeholder/never-mention/factuality checks.
4. Send: SMTP with the PDF attached, from the user's own mailbox; caps above; result stored; `forsa posts audit`.
5. Follow-ups: applied/viewed for `tracker.follow_up_days` (10) with no news -> list + draft follow-up note.
6. Interview prep pack: on `interview` or `forsa prep JOB_ID` -> markdown with requirements vs your evidence, gaps with
   talking points, STAR outlines from your strongest bullets, questions to ask.
7. People list: recruiters + hiring contacts + post authors with why they are listed and a ready message (never sent
   by Forsa), "contacted" toggle.
8. API + dashboard tabs "Hiring posts" and "People", follow-ups and prep links on the tracker; tests + E2E; docs.
