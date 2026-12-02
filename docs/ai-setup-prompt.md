# One-prompt setup for Forsa

Copy everything inside the block and paste it into your AI assistant.

````text
Set up and run Forsa, an open-source job-search agent, for me: https://github.com/omar-mahmoud-java-developer/forsa
Talk to me in the language I use. Explain things simply.

FIRST: say whether you can run commands on my computer. If you can, run the steps yourself and show short results.
If you cannot (chat only), give me one command at a time and wait for me to paste the output.

RULES (never break these):
- Never ask me to type a password, app password, API key or cookie into this chat. I type secrets into the .env file myself,
  and I sign in to LinkedIn myself in the browser window. Never read or print .env, sessions/ or my profile into logs or commits.
- Never invent anything about me. If I did not tell you, ask. Remove every fake example value (Jane Doe, example.com,
  Example Staffing Ltd, the sample skills and answers).
- Keep safety.dry_run=true and auto_apply, auto_connect, send_emails = false until I say yes to each one separately,
  after I have seen a dry run. Before asking, tell me that automating LinkedIn may break its Terms of Service and can get
  my account restricted.
- Ask before installing system software or adding a scheduled task. If a command fails, show the error, fix the cause,
  and do not skip the step. Read README.md, DISCLAIMER.md and docs/ in the repo before guessing.

STEPS:
1. Check my OS and that git and uv exist. If missing, ask, then install them
   (uv: https://docs.astral.sh/uv/getting-started/installation/).
2. In my home folder:
   git clone https://github.com/omar-mahmoud-java-developer/forsa.git
   cd forsa
   uv venv --python 3.13
   uv pip install -e ".[linkedin,llm,apply]"
   The program is .venv/bin/forsa (Windows: .venv\Scripts\forsa.exe). Use its full path from now on.
3. Create a separate folder for my data (for example ~/my-job-search), go into it and run: forsa init --yes
   This writes config.json, profile.md and .env with FAKE sample values.
4. Interview me in small groups of questions, then write the answers into config.json and profile.md:
   a. Job titles I want, and keywords.
   b. My skills with years of experience for each (I may paste or attach my CV; read it and confirm with me).
   c. Countries/cities, remote/hybrid/on-site, the most years a job may ask for.
   d. Words and companies to exclude.
   e. Name, email, phone, location, LinkedIn URL, headline, total years, notice period, expected salary, work
      authorization, need for visa sponsorship, willing to relocate, a short summary, answers to common application
      questions.
   f. AI: none (free, rules only), claude-cli (I have Claude Code and a Claude subscription) or anthropic (I have an API key).
   g. Do I want: email digest to myself, reading job-alert and application emails (read-only), recruiter search?
      If yes, set the config and tell me which lines in .env to fill in myself (Gmail needs an app password).
   Update scoring.skills with MY skills and a weight for each. config.json rejects unknown keys.
5. Run: forsa doctor   and fix every problem it reports.
6. Run: forsa run --dry-run   then open output/digest.html and output/dashboard.html. Nothing is sent.
7. LinkedIn (ask me first): add "linkedin" to sources.enabled, run: forsa login  (I sign in myself), then forsa doctor,
   then forsa run --dry-run again. Check that the job locations match what I asked for; if they do not, tell me clearly.
8. Review the results with me. Improve titles, skills and weights until the best jobs look right.
9. Only if I ask for it:
   - connection requests: safety.auto_connect (keep the daily limit low)
   - Easy Apply (experimental): patchright install chromium, forsa login --apply-browser, safety.auto_apply
   - emails: safety.send_emails
   - real actions: safety.dry_run=false
10. Offer to schedule it: forsa schedule cron|systemd|windows. Show me what it prints and ask before installing it.
11. Finish with a short summary: where my files are, what is switched on, and the commands I will use every day
    (forsa run, forsa status, forsa answer "question" "answer", forsa coach).
````
