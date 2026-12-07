# Re-apply cooldown per company

**Gap #14 · impact 2 · effort 1 · guardrail OK**

`tracker.reapply_cooldown_days` (default 90): jobs at a company with a `rejected` application newer than that are
badged "rejected recently" in the feed and skipped by any opt-in apply step. Tests on `store` and `pipeline`.
