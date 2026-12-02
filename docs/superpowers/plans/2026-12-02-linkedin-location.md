# LinkedIn location search (parity phase 0) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline). Steps use checkboxes.

**Goal:** Job searches return jobs in the places the user asked for.

**Architecture:** The signed-in MCP search ignores `location` (checked 2026-12-02: `location=Germany` returned jobs in another country).
LinkedIn's public job listing honours place names, so job search moves there; job details and every other call stay on MCP.

**Tech Stack:** stdlib only, existing `reach.web.open_public`.

**Spec:** docs/superpowers/specs/2026-12-02-forsa-parity-design.md

## Global Constraints
- Synthetic fixtures only. No test touches the network.
- No bot-check workarounds; on HTTP 429 wait (Retry-After, capped at 300 s) at most twice.
- 6 s pause before each request, 12 s after a 429.

## Review Focus
- Unknown or misspelled place: LinkedIn answers with unrelated places. Expected: a visible warning.
- Location "Remote": must not be sent as a place name; search worldwide with the remote filter.
- Rate limit or block on one search: other searches still run; 3 failures in a row stop; nothing found plus failures is a FAILED line.
- Not signed in: search still returns jobs.
- Hostile card text: tags stripped, ids digits only.

### Task 1: public listing client
**Files:** Create `src/forsa/reach/linkedin_public.py`, `tests/test_linkedin_public.py`
**Produces:** `search_url(keywords, location, window_secs, start, geo_id="") -> str`; `parse_cards(page) -> list[dict]`
(keys id, title, company, location); `search(keywords, location, window_secs, max_pages, geo_id="", get=None, sleep=time.sleep, pause=6) -> list[dict]`
- [x] Failing tests  - [x] Implement  - [x] `pytest tests/test_linkedin_public.py` passes

### Task 2: provider uses it
**Files:** Modify `providers/linkedin.py`, `providers/base.py` (`notes: list[str]`), `pipeline.py` (copy notes into steps),
`tests/test_providers.py`, `tests/test_mcp_client_e2e.py`
**Produces:** `LinkedInProvider(..., http_get=None, sleep=None)`; location entry may carry optional `geo_id`.
- [x] Failing tests  - [x] Implement  - [x] full `pytest` passes

### Task 3: docs and live check
**Files:** `docs/linkedin-setup.md`, `CHANGELOG.md`
- [x] Docs  - [x] `ruff check`  - [x] dry run in a temp folder with location Germany: every LinkedIn job is in Germany
