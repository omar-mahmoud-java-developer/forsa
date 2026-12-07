# Forsa as an MCP server (read and draft tools only)

**Gap #11 · impact 3 · effort 2 · guardrail OK if there is no send/apply tool**

## Proposal
`forsa mcp` (stdio) exposing: `search_jobs(query, min_score)`, `get_job(id)`, `match(id)`, `tailor(id)` (returns file
paths), `track(id, status)`. No tool sends, applies or connects. Built with the official `mcp` Python SDK already
pinned in the `[linkedin]` extra. Lets Claude Desktop / Claude Code drive Forsa with structured tools instead of shell.

## Acceptance
E2E test with the in-repo fake MCP client pattern (`tests/fake_mcp_server.py`); README "Use with Claude Code" section.
