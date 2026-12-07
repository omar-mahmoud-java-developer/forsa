# Fill an application form, then stop for the user to review and submit

**Gap #21 · impact 5 · effort 5 · guardrail OK only as fill-then-pause**

`forsa apply --assist JOB_ID` opens a visible browser on the job's apply page (Greenhouse/Lever/Ashby first), fills
fields from `profile.md` + the tailored CV of that job, and STOPS. The user reviews and clicks submit. No stored
logins, no headless submit, unknown questions left empty and listed. Needs the `[apply]` extra.
