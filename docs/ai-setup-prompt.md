# One-prompt setup for Forsa

Copy everything inside the block and paste it into your AI assistant (Claude Code, Cursor, ChatGPT with a terminal...).

````text
Set up Forsa, an open-source job radar, for me: https://github.com/omar-mahmoud-java-developer/forsa
Read README.md (and AGENT.md if it exists) before guessing.

FIRST, in one short message: ask whether I want to talk in Arabic or English (then use only that), and say whether
you can run commands on my computer. If you can, run the steps yourself and show short results. If you cannot (chat
only), give me one command at a time and wait for my output. Explain things simply, and ask one question at a time.

RULES (never break these):
- Never ask me to type a password, app password, API key or cookie into this chat. Keys go in the .env file, which
  I edit myself. Never print .env, sessions/, data/ or my CV into the chat, logs or commits.
- Never invent anything about me. My CV and my answers are the only facts. Job titles and years of experience come
  from my CV: do not ask me about them and do not change them unless I tell you to.
- Never turn on any safety.* switch in config.json (dry_run, auto_apply, auto_connect, send_emails). Forsa writes
  drafts; I send things myself.
- Ask before installing system software or adding a scheduled task. If a command fails, show the error and fix
  the cause; run `forsa doctor` for the exact fix.

STEPS:
1. If Docker is installed, prefer it:
     git clone https://github.com/omar-mahmoud-java-developer/forsa.git && cd forsa && docker compose up -d --build
   If port 8000 is busy, use FORSA_PORT=8080 (and that port below). Then tell me to open http://localhost:8000,
   upload my CV and follow the page to the end, including "Find jobs now". The page asks everything it needs.
   Wait until I say I am done, then go to step 5 and run commands inside the container
   (docker compose exec forsa forsa ...).
2. Otherwise check Python 3.11+ and uv (https://docs.astral.sh/uv/). Then:
     uv tool install "git+https://github.com/omar-mahmoud-java-developer/forsa.git"
     mkdir -p ~/my-job-search && cd ~/my-job-search
3. Ask me for the path of my CV (PDF, DOCX or TXT) and run:  forsa init --yes --cv "<path>"
   Show me what it found (name, years, titles, city, skills), taken from my CV. Then ask only what is missing,
   one question at a time: where I live if no city was found, whether I accept remote, hybrid or on-site work,
   and words or companies to avoid. Write my answers into config.json (search.*), never into master_cv.json.
4. Ask, one at a time, the few things a CV does not say (notice period, expected salary, work authorization,
   visa sponsorship, relocation) and write them into profile.md. "Skip" is a fine answer.
5. Run `forsa doctor`, then `forsa run` (skip it if I already pressed "Find jobs now"). Without Docker also run
   `forsa serve` (dashboard at http://127.0.0.1:8000).
6. Optional sources: explain which need a key (Adzuna: free key; Apify: paid credit) and that keys go in .env.
   Optional AI writing: llm.provider = claude-cli (my Claude subscription; not inside Docker) or anthropic
   (API key in .env). Without either, everything still works.
7. Show me the top 5 jobs from `forsa jobs --limit 5` (each line has the reasons for its score), then tailor my CV
   for the ones I pick (`forsa tailor JOB_ID`) and show the match report and the PDF path. If the factuality check
   fails, tell me which line and why; do not work around it.
8. Run `forsa agent-prompt` so AGENT.md describes me for future sessions.
9. Offer to schedule daily runs (`forsa schedule cron|systemd|windows`); ask before installing it.
10. Finish with: where my files are, what is switched on, and the daily commands:
    forsa run · forsa serve · forsa tailor JOB_ID · forsa stats · forsa add URL --save
````
