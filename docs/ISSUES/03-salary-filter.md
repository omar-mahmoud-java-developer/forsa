# Salary extraction and a minimum-salary filter

**Gap #10 · impact 3 · effort 2 · guardrail OK**

## Proposal
`normalize.parse_salary(text) -> (min, max, currency, period)` with regexes for "€60k–80k", "$120,000 - $150,000 per
year", "AED 15,000/month". Convert to yearly. Config: `search.min_salary` + `search.salary_currency`. Scoring:
a 7th factor "pay" (default weight 0 so existing scores do not change), or a hard cap when the max is below the floor.

## Acceptance
Table-driven tests over 30 real-world formats; jobs without salary are never penalised.
