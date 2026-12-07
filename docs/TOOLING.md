# Tooling inventory (revamp/usability-v2, 2026-12-07)

What the maintainer's AI assistant (Claude Code) had available while doing this revamp, and which phase used what.
Nothing in this list is required to *use* Forsa; it is here so the next contributor can reproduce the work.

## Skills available in the session (relevant subset)

| Skill | Used for | Phase |
|---|---|---|
| `anthropic-skills:resume-tailoring`, `resume-tailor`, `ats-resume-optimizer`, `ats-checker`, `resume-reviewer` | rules for truthful tailoring, single-column ATS layout, keyword mirroring only where true | 4 |
| `anthropic-skills:job-fit-analyzer`, `job-description-analyzer` | required vs preferred requirement extraction, gap analysis wording | 3, 4 |
| `anthropic-skills:web-artifacts-builder`, `developer-kit-typescript:shadcn-ui`, `tailwind-design-system`, `react-patterns` | dashboard stack: React + Vite + TS + Tailwind + shadcn-style components | 5 |
| `design:accessibility-review`, `design:ux-copy` | WCAG AA checks, empty and error states | 5 |
| `anthropic-skills:playwright-skill` | E2E tests and screenshots | 5, 7 |
| `code-review`, `engineering:code-review`, `security-review` | Phase 7 review pass | 7 |
| `engineering:testing-strategy`, `python-development:python-testing-patterns` | fixtures with recorded responses, coverage targets | 7 |
| `engineering:documentation` | README, CONTRIBUTING, ARCHITECTURE | 7 |
| `anthropic-skills:skill-creator`, `superpowers:writing-skills` | `.claude/skills/radar-improve` | 6 |
| `anthropic-skills:mcp-builder` | considered for a Forsa MCP server (left as issue draft) | 6 |
| `superpowers:verification-before-completion`, `systematic-debugging` | evidence before claims, debugging failures | all |

Other installed skill families (Java/Spring, AWS, NestJS, SEO, Figma, MongoDB, Box, data) were not relevant.

## Agents available
- `general-purpose`, `Explore`, `Plan`: research and search.
- Language reviewers (`python-code-review-expert`, `python-security-expert`, `react-frontend-development-expert`, ...).
- New in this repo: `.claude/agents/radar-scout.md` (Phase 6). It was run once in this session as a general-purpose
  agent with the file's body as its brief, because project agents load only in a session started in the repo.

## MCP servers in the session
Claude Docs, Google Drive/Docs/Sheets/Slides, Gmail, Composio, MongoDB, claude-in-chrome. None were used to build
Forsa (no personal accounts touched). Forsa itself talks to `mcp-server-linkedin==4.29.0` (Apache-2.0, pinned) as an
optional backend.

## CLI tools used
docker 2x (clean-container audits, image build), uv, node 20 + npm (frontend), gh (PR), gitleaks (run from its
pinned release, as in CI), libreoffice (only to eyeball DOCX output locally; not a runtime dependency).

## Downloaded skills / MCP servers
None. Every capability the mission needed was already available from the skills above or from permissively
licensed PyPI/npm packages (see `THIRD_PARTY_LICENSES` and `pyproject.toml`). So no third-party skill code was
vetted or vendored into `.claude/skills/`. Decision logged in `docs/DECISIONS.md` (D-07).

## Runtime libraries added (all pinned)
| Package | Licence | Why |
|---|---|---|
| pypdf | BSD-3 | read PDF CVs, ATS parse-back check |
| python-docx | MIT | read DOCX CVs, write the tailored DOCX |
| reportlab | BSD | write the tailored PDF (pure Python, no system fonts needed) |
| fastapi, starlette, pydantic | MIT | REST API for the dashboard |
| uvicorn | BSD-3 | local web server |
| python-multipart | Apache-2.0 | CV upload |
| React, Vite, Tailwind, Radix primitives, lucide-react | MIT / ISC | dashboard (built into static files) |
| @playwright/test | Apache-2.0 | E2E tests (dev only) |
