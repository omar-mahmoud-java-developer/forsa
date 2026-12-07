# More company-board sources: Workable, SmartRecruiters, Recruitee, Personio

**Gap #9 · impact 4 · effort 3 · guardrail OK when limited to public JSON endpoints**

## Proposal
One file per board under `src/forsa/providers/`, reusing `_BoardProvider` (as Greenhouse/Lever/Ashby do):
- Workable: `https://apply.workable.com/api/v3/accounts/<co>/jobs` (POST, public)
- SmartRecruiters: `https://api.smartrecruiters.com/v1/companies/<co>/postings`
- Recruitee: `https://<co>.recruitee.com/api/offers/`
- Personio: `https://<co>.jobs.personio.de/xml` (XML; use defusedxml)

## Acceptance
Recorded fixture per board, `forsa doctor` probe, CONTRIBUTING example updated. Workday is excluded (no public API).
