# Forsa · فرصة

*Forsa means "opportunity" in Arabic.* Created by [Omar Qenawy](https://www.linkedin.com/in/omar-qenawy12/).

**A self-hosted job radar.** Upload your CV, and Forsa finds jobs from free sources, scores each one 0-100 against
*your* profile with the reasons, tailors your CV for the jobs you pick (DOCX + PDF, nothing invented), and tracks
your applications on a kanban board. It never sends, applies or messages anyone on its own.

Works for any role, stack, country and seniority. English and Arabic (RTL), light and dark. Linux, macOS, Windows.

![Tour of the dashboard](docs/tour.gif)

## 60-second quickstart

**With Docker** (nothing else to install):

```bash
git clone https://github.com/omar-mahmoud-java-developer/forsa.git && cd forsa
docker compose up        # first build about 1-3 minutes; later starts take seconds
```

Open <http://localhost:8000>, upload your CV, confirm what it found, press **Find jobs now**. No account or key
needed. (Port 8000 busy? `FORSA_PORT=8080 docker compose up`.)

**Without Docker** (Python 3.11+, [uv](https://docs.astral.sh/uv/)):

```bash
uv tool install "git+https://github.com/omar-mahmoud-java-developer/forsa.git"   # or: pipx install "git+..."
mkdir my-job-search && cd my-job-search
forsa init --cv ~/Downloads/my-cv.pdf     # builds your profile and search from the CV; asks only essentials
forsa run                                 # finds and scores jobs from free sources
forsa serve                               # dashboard at http://127.0.0.1:8000
```

`radar` is an alias of `forsa`, so `radar init`, `radar doctor`, `radar tailor JOB_ID` work too.

## What you get

| | |
|---|---|
| **CV import** | PDF, DOCX, TXT or Markdown -> `master_cv.json` (contact, summary, skills, dated jobs, projects, education, languages) -> proposed titles, skills with years, seniority range, places. You confirm; nothing is guessed. |
| **Free sources first** | Remotive, Arbeitnow, Remote OK, Himalayas, Jobicy, Hacker News "Who is hiring", company boards on Greenhouse / Lever / Ashby, any RSS feed, LinkedIn's public job listing. Optional keys: Adzuna (free key), Apify (credit). One failing source is one line in the report, never a crash. |
| **One job schema + dedupe** | Every source is normalised (clean text, ISO dates, work mode, salary, canonical URL); the same job from two boards is shown once with "also on". |
| **Explainable score** | 0-100 from six weighted factors: title, skills, seniority, location & work mode, recency, language. Each factor shows its points and the reason; hard limits for jobs only open to locals, a language you do not speak, or a work mode you do not want. |
| **Tailored CV per job** | Required vs nice-to-have requirements, a gap report with proof lines from your CV, then a tailored CV: your best bullets and the skills they ask for first, equivalent terms mirrored (Postgres <-> PostgreSQL). DOCX + PDF in one ATS-safe column, a diff, a cover-letter and outreach **draft**. |
| **Factuality check** | Every line, number, skill, employer, title, date and degree must trace back to your CV, or nothing is saved. The PDF is read back like an ATS would to check your contact details, headings and keywords survived. |
| **Versions** | Each tailored CV is kept as `output/cv/<job>/vN/` and listed in the dashboard with a "sent" switch, so you know which CV went where. |
| **Hiring posts** | Posts that say "send your CV to …" (Hacker News, LinkedIn post search through your own sign-in, or pasted): each gets an email **draft** with a tailored CV attached, written only from your CV. You read it, edit it, and click **Send** — which works only after you set `safety.send_emails` yourself. One email per address per week, 10 a day. |
| **Follow-ups and interview prep** | Reminders with a ready note for applications with no news; a prep pack (their requirements vs your proof, gaps to talk about, your best stories, questions to ask) when a card moves to Interview. |
| **People** | Recruiters, hiring teams and post authors, why each is listed, a ready message to copy (never sent by Forsa) and a "contacted" switch. |
| **Tracker** | Kanban: saved -> applied -> viewed -> interview -> offer / rejected / no reply (auto after 30 days). Reply and interview rates by source, score band and tailored vs base CV (`forsa stats`). |
| **Still open?** | `forsa verify` checks the posting page; every job also gets text warnings (pay-to-apply, chat-app-only contact, unrealistic pay, stale ad). |
| **Add any job** | `forsa add URL` (reads schema.org JobPosting data) or paste the text; it is scored like the rest. |
| **Doctor** | `forsa doctor` checks config, profile, each source (key present, API answering, quota left) and prints the exact fix. |
| **For AI assistants** | `forsa agent-prompt` writes `AGENT.md`: a brief built from *your* files, so any assistant knows your targets and the rules. |

## Use with Claude Code (or any AI assistant)

Paste [docs/ai-setup-prompt.md](docs/ai-setup-prompt.md) into your assistant: it installs Forsa, imports your CV,
asks you only what the CV does not say, runs a first search and opens the dashboard. Inside your data folder,
`AGENT.md` tells the assistant who you are, what you look for, and the rules it must keep (never invent CV facts,
never send anything, never touch `.env`). This repository also ships:

- `.claude/agents/radar-scout.md` — researches similar tools and ranks feature gaps;
- `.claude/skills/radar-improve/` — runs the scout and turns the top safe gaps into tested pull requests.

## FAQ: keys and costs

**Do I need to pay for anything?** No. The default sources are free public APIs; scoring, tailoring, the factuality
check and the dashboard run locally with no AI at all.

**What do keys add?** Adzuna (free key, many countries and non-tech jobs), Apify (paid platform with a small free
monthly credit — when it is used up Forsa says so in one line and keeps going), and AI writing help: Claude Code
(`llm.provider: claude-cli`, uses your subscription) or an Anthropic API key. Keys live only in `.env`.

**Will it apply or message people for me?** No. Forsa writes drafts. The older LinkedIn connect / Easy Apply
features exist but stay off unless *you* edit `safety.*` in `config.json`; the dashboard, API and AI Coach cannot
change those switches. Automating LinkedIn can break its terms and get your account restricted — read
[DISCLAIMER.md](DISCLAIMER.md).

**Where is my data?** On your machine: `config.json`, `profile.md`, `master_cv.json`, `data/` (SQLite), `output/`
(digests, tailored CVs). In Docker, the `forsa-data` volume. Nothing is uploaded anywhere.

**Indeed, Glassdoor, NaukriGulf, Bayt, Telegram?** They offer no public jobs API and forbid scraping, so Forsa does
not scrape them. Use their job-alert emails (read-only mailbox reading), their RSS feeds, or a plugin of your own —
see [docs/ISSUES/10-indeed-glassdoor.md](docs/ISSUES/10-indeed-glassdoor.md).

**Is the tailored CV honest?** It only reorders, selects and uses the job's spelling of the same thing. Gaps are
reported to you and never added. If a line cannot be traced to your CV the generation fails (exit code 3).

## Commands

`init [--cv FILE]` · `doctor` · `run` · `serve` · `jobs` · `tailor [JOB_ID…]` · `cv import FILE [--apply]` · `cv show` ·
`add URL | --text FILE` · `verify` · `stats` · `posts list|audit|add|draft|send|skip` · `followups` · `prep JOB_ID` · `track COMPANY TITLE --status S` · `applications` · `agent-prompt` ·
`answer "question" "answer"` · `coach` · `eval` · `providers` · `new-provider NAME` · `templates` · `privacy-check` ·
`schedule cron|systemd|windows` · `login` (LinkedIn) · `digest` · `dashboard` (static HTML) · `people`

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [Getting started](docs/getting-started.md) ·
[Configuration](docs/configuration.md) · [Adding a source](CONTRIBUTING.md#add-a-source) ·
[Safety model](docs/safety.md) · [LinkedIn](docs/linkedin-setup.md) · [Troubleshooting](docs/troubleshooting.md) ·
[Decisions](docs/DECISIONS.md) · [Feature gaps](docs/FEATURE_GAPS.md)

## Safety defaults

| Setting | Default |
|---|---|
| `safety.dry_run` | `true` (no CLI flag, API call or Coach can turn it off) |
| `safety.auto_apply` / `auto_connect` / `send_emails` | `false` |
| Answers to application questions | only from `profile.md`; unknown -> skipped and flagged |
| Tailored CV | only facts from `master_cv.json`; checked line by line |
| Dashboard | `127.0.0.1` only; changes need an `X-Forsa` header other sites cannot send |
| Dependencies | pinned; Docker base images pinned by digest |

## Credits and licenses

MIT licensed ([LICENSE](LICENSE)). Parts of `src/forsa/reach/` derive from
[Agent Reach](https://github.com/Panniantong/Agent-Reach) (MIT). The optional LinkedIn backend uses
[linkedin-mcp-server](https://github.com/stickerdaniel/linkedin-mcp-server) (Apache-2.0), installed, not vendored.
Job data belongs to each source; Forsa links back to the original posting. See [NOTICE](NOTICE) and
[THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES). "Forsa" is this project's name; please rename forks.

[CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md) · [CODE_OF_CONDUCT](CODE_OF_CONDUCT.md) · [CHANGELOG](CHANGELOG.md)
