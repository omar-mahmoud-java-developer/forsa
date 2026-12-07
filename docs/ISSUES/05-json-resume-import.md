# Import JSON Resume and LinkedIn data export; export JSON Resume

**Gap #12 · impact 3 · effort 2 · guardrail OK (user-supplied facts only)**

## Proposal
`forsa cv import resume.json` maps JSON Resume (`basics`, `work`, `projects`, `education`, `skills`, `languages`)
into `master_cv.json`; `forsa cv import linkedin-export.zip` reads `Positions.csv`, `Education.csv`, `Skills.csv`.
`forsa cv export --format json-resume` writes the reverse.

## Acceptance
Round-trip test JSON Resume -> master -> JSON Resume; synthetic LinkedIn export fixture.
