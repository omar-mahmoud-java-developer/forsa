# One-prompt setup for Forsa

Copy everything inside the block and paste it into your AI assistant (Claude Code, Cursor, ChatGPT with a terminal...).

````text
Set up Forsa, an open-source job radar, for me: https://github.com/omar-mahmoud-java-developer/forsa
Talk to me in the language I use. Explain things simply. Read README.md and AGENT.md before guessing.

FIRST: say whether you can run commands on my computer. If you can, run the steps yourself and show short results.
If you cannot (chat only), give me one command at a time and wait for my output.

RULES (never break these):
- Never ask me to type a password, app password, API key or cookie into this chat. Keys go in the .env file, which
  I edit myself. Never print .env, sessions/, data/ or my CV into the chat, logs or commits.
- Never invent anything about me. My CV and my answers are the only facts. Do not change what `forsa init` found
  unless I tell you to.
- Never turn on any safety.* switch in config.json (dry_run, auto_apply, auto_connect, send_emails). Forsa writes
  drafts; I send things myself.
- Ask before installing system software or adding a scheduled task. If a command fails, show the error and fix
  the cause; run `forsa doctor` for the exact fix.

STEPS:
1. If Docker is installed, prefer it:
     git clone https://github.com/omar-mahmoud-java-developer/forsa.git && cd forsa && docker compose up -d
   then tell me to open http://localhost:8000 and upload my CV there. Skip to step 5.
2. Otherwise check Python 3.11+ and uv (https://docs.astral.sh/uv/). Then:
     uv tool install "git+https://github.com/omar-mahmoud-java-developer/forsa.git"
     mkdir -p ~/my-job-search && cd ~/my-job-search
3. Ask me for the path of my CV (PDF, DOCX or TXT) and run:  forsa init --yes --cv "<path>"
   Show me what it found (name, years, titles, places, skills) and ask me to confirm or correct:
   a. job titles, b. places and remote/hybrid/on-site, c. most years a job may ask for, d. words/companies to avoid.
   Write my corrections into config.json (search.*) — never into master_cv.json.
4. Ask the few things a CV does not say and that I want in profile.md (notice period, expected salary, work
   authorization, visa sponsorship, relocation). Empty is fine.
5. Run:  forsa doctor   then  forsa run   then  forsa serve   (dashboard at http://127.0.0.1:8000).
6. Optional sources: explain which need a key (Adzuna: free key; Apify: paid credit) and that keys go in .env.
   Optional AI writing: llm.provider = claude-cli (my Claude subscription) or anthropic (API key in .env).
7. Show me the top 5 jobs with their score reasons (`forsa jobs`), then tailor my CV for the ones I pick
   (`forsa tailor JOB_ID`) and show the match report and the PDF path. If the factuality check fails, tell me which
   line and why; do not work around it.
8. Run `forsa agent-prompt` so AGENT.md describes me for future sessions.
9. Offer to schedule daily runs (`forsa schedule cron|systemd|windows`); ask before installing it.
10. Finish with: where my files are, what is switched on, and the daily commands:
    forsa run · forsa serve · forsa tailor JOB_ID · forsa stats · forsa add URL --save
````
