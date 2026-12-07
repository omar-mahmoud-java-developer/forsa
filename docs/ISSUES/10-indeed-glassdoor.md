# Indeed / Glassdoor / regional boards (NaukriGulf, Bayt, Wuzzuf), Telegram channels

**Gap #5 · CONFLICT for scraping**

These sites do not offer a public jobs API and forbid automated scraping; scrapers for them (e.g. JobFunnel) break
and get archived. Options that respect their terms:
- Their **job-alert emails**: extend `mailbox.py` parsers (read-only IMAP, the user's own inbox) as already done for
  LinkedIn alerts.
- **RSS** where the board offers it (`sources.rss.feeds`).
- **Telegram**: the user's own bot added to channels they follow, reading only updates sent to that bot via the
  official Bot API (opt-in token in `.env`).
- A user-installed plugin (`forsa new-provider`) at the user's own risk, never shipped or enabled by default.
