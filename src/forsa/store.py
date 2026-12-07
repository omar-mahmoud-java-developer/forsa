# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""SQLite state store. One file, schema-versioned, persists between runs (nothing is wiped on a new run)."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, source TEXT NOT NULL, title TEXT, company TEXT, location TEXT, url TEXT,
  description TEXT, score INTEGER, tier TEXT, why TEXT, easy_apply INTEGER DEFAULT 0,
  first_seen TEXT, last_seen TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL, kind TEXT NOT NULL, at TEXT NOT NULL,
  ok INTEGER NOT NULL, dry_run INTEGER NOT NULL, note TEXT
);
CREATE INDEX IF NOT EXISTS attempts_job ON attempts(job_id, kind);
CREATE TABLE IF NOT EXISTS flags (
  job_id TEXT NOT NULL, reason TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (job_id, reason)
);
CREATE TABLE IF NOT EXISTS applications (
  key TEXT PRIMARY KEY, company TEXT, title TEXT, status TEXT NOT NULL, source TEXT, job_id TEXT,
  created TEXT, updated TEXT
);
CREATE TABLE IF NOT EXISTS people (
  username TEXT PRIMARY KEY, name TEXT, headline TEXT, location TEXT, degree TEXT, status TEXT NOT NULL,
  first_seen TEXT, last_seen TEXT
);
CREATE TABLE IF NOT EXISTS mail_seen (msgid TEXT PRIMARY KEY, at TEXT);
CREATE TABLE IF NOT EXISTS judge (job_id TEXT PRIMARY KEY, fit TEXT NOT NULL, reason TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS source_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, source TEXT NOT NULL, at TEXT NOT NULL, ok INTEGER NOT NULL,
  jobs INTEGER DEFAULT 0, error TEXT, fix TEXT, secs REAL
);
CREATE INDEX IF NOT EXISTS source_runs_src ON source_runs(source, id);
CREATE TABLE IF NOT EXISTS cv_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL, version INTEGER NOT NULL, at TEXT NOT NULL,
  folder TEXT NOT NULL, match INTEGER, factuality TEXT, ats TEXT, sent INTEGER DEFAULT 0, note TEXT,
  UNIQUE(job_id, version)
);
CREATE TABLE IF NOT EXISTS posts (
  id TEXT PRIMARY KEY, source TEXT, author TEXT, author_url TEXT, url TEXT, text TEXT, emails TEXT, posted_at TEXT,
  hiring INTEGER, score INTEGER, why TEXT, first_seen TEXT, status TEXT NOT NULL DEFAULT 'new', reason TEXT,
  draft_folder TEXT, sent_at TEXT, sent_to TEXT
);
CREATE TABLE IF NOT EXISTS sent_mail (
  id INTEGER PRIMARY KEY AUTOINCREMENT, post_id TEXT, address TEXT NOT NULL, at TEXT NOT NULL, subject TEXT, text TEXT
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, dry_run INTEGER NOT NULL, summary TEXT
);
"""


STATUS_RANK = {"saved": 0, "applied": 1, "viewed": 2, "interview": 3, "offer": 4}
STATUSES = ("saved", "applied", "viewed", "interview", "offer", "rejected", "ghosted")
TERMINAL = ("offer", "rejected", "ghosted")


def _advances(old: str, new: str) -> bool:
    """Automatic updates (emails, the pipeline) only move forward. A person can move a card anywhere (`move`)."""
    if new in ("rejected", "ghosted"):
        return old not in ("offer", "rejected")
    if old == "rejected":
        return False
    if old == "ghosted":
        return new != "saved"
    return STATUS_RANK.get(new, 0) > STATUS_RANK.get(old, 0)


def now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store:
    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)  # owner only
        # one connection per Store; the web API opens one per request and may close it on another thread
        self.db = sqlite3.connect(str(path), check_same_thread=False, timeout=15)
        if str(path) != ":memory:":
            self._wal()
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)
        row = self.db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        if row is None:
            self.db.execute("INSERT INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
        elif int(row["value"]) > SCHEMA_VERSION:
            raise RuntimeError("the database was created by a newer forsa version")
        self._migrate()
        self.db.commit()

    def _wal(self) -> None:
        """WAL mode so readers do not block the background run. Switching needs a moment of exclusive access, and
        the PRAGMA does not wait for it, so retry briefly; the mode is stored in the file once any connection sets it."""
        import time  # noqa: PLC0415

        for i in range(20):
            try:
                self.db.execute("PRAGMA journal_mode=WAL")
                return
            except sqlite3.OperationalError as ex:
                if "locked" not in str(ex) and "busy" not in str(ex):
                    raise
                time.sleep(0.05 * (i + 1))

    def _add_column(self, table: str, name: str, typ: str) -> None:
        try:
            self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {typ}")
        except sqlite3.OperationalError as ex:  # another connection migrated at the same moment
            if "duplicate column" not in str(ex):
                raise

    def _migrate(self) -> None:
        """Add columns that newer versions need (v1 -> v2). Safe to run on every start."""
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(jobs)")}
        for name, typ in (("fingerprint", "TEXT"), ("posted_at", "TEXT"), ("work_mode", "TEXT"), ("salary", "TEXT"),
                          ("hidden", "INTEGER DEFAULT 0"), ("live", "TEXT")):
            if name not in cols:
                self._add_column("jobs", name, typ)
        acols = {r["name"] for r in self.db.execute("PRAGMA table_info(applications)")}
        for name, typ in (("notes", "TEXT"), ("url", "TEXT"), ("cv_version", "INTEGER")):
            if name not in acols:
                self._add_column("applications", name, typ)
        pcols = {r["name"] for r in self.db.execute("PRAGMA table_info(people)")}
        for name, typ in (("kind", "TEXT"), ("why", "TEXT"), ("url", "TEXT"), ("contacted", "INTEGER DEFAULT 0")):
            if name not in pcols:
                self._add_column("people", name, typ)
        self.db.execute("CREATE INDEX IF NOT EXISTS jobs_fp ON jobs(fingerprint)")
        row = self.db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        if row and int(row["value"]) < SCHEMA_VERSION:
            self.db.execute("UPDATE meta SET value=? WHERE key='schema_version'", (str(SCHEMA_VERSION),))

    def close(self) -> None:
        self.db.close()

    # ---- jobs
    def upsert_job(self, job: dict[str, Any]) -> bool:
        """Insert or update a job. Returns True if it is new. Attempts/flags are never touched."""
        t = now()
        old = self.db.execute("SELECT first_seen FROM jobs WHERE id=?", (job["id"],)).fetchone()
        self.db.execute(
            """INSERT INTO jobs (id, source, title, company, location, url, description, score, tier, why,
                                 easy_apply, first_seen, last_seen, data, fingerprint, posted_at, work_mode, salary)
               VALUES (:id,:source,:title,:company,:location,:url,:description,:score,:tier,:why,:easy_apply,:t,:t,:data,
                       :fingerprint,:posted_at,:work_mode,:salary)
               ON CONFLICT(id) DO UPDATE SET title=:title, company=:company, location=:location, url=:url,
                 description=:description, score=:score, tier=:tier, why=:why, easy_apply=:easy_apply,
                 last_seen=:t, data=:data, fingerprint=:fingerprint, posted_at=:posted_at, work_mode=:work_mode,
                 salary=:salary""",
            {"id": job["id"], "source": job.get("source", ""), "title": job.get("title", ""),
             "company": job.get("company", ""), "location": job.get("location", ""), "url": job.get("url", ""),
             "description": job.get("description", ""), "score": job.get("score", 0), "tier": job.get("tier", "skip"),
             "why": job.get("why", ""), "easy_apply": int(bool(job.get("easy_apply"))), "t": t,
             "data": json.dumps(job.get("extra", {})), "fingerprint": job.get("fingerprint", ""),
             "posted_at": job.get("posted_at", ""), "work_mode": job.get("work_mode", ""), "salary": job.get("salary", "")})
        self.db.commit()
        return old is None

    def get_job(self, job_id: str) -> dict | None:
        r = self.db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return dict(r) if r else None

    def jobs(self, min_score: int = 0, tier: str | None = None, include_hidden: bool = False) -> list[dict]:
        q = "SELECT * FROM jobs WHERE score>=?"
        args: list = [min_score]
        if tier:
            q += " AND tier=?"
            args.append(tier)
        if not include_hidden:
            q += " AND COALESCE(hidden,0)=0"
        return [dict(r) for r in self.db.execute(q + " ORDER BY score DESC, first_seen DESC", args)]

    def by_fingerprint(self, fp: str, exclude_id: str = "") -> dict | None:
        if not fp:
            return None
        r = self.db.execute("SELECT * FROM jobs WHERE fingerprint=? AND id<>? ORDER BY first_seen LIMIT 1",
                            (fp, exclude_id)).fetchone()
        return dict(r) if r else None

    def update_job_data(self, job_id: str, data: dict) -> None:
        self.db.execute("UPDATE jobs SET data=? WHERE id=?", (json.dumps(data), job_id))
        self.db.commit()

    def set_hidden(self, job_id: str, hidden: bool = True) -> None:
        self.db.execute("UPDATE jobs SET hidden=? WHERE id=?", (int(hidden), job_id))
        self.db.commit()

    def set_live(self, job_id: str, state: str) -> None:
        """Liveness result: open / closed / unknown / suspicious:<reason>."""
        self.db.execute("UPDATE jobs SET live=? WHERE id=?", (state, job_id))
        self.db.commit()

    # ---- attempts (the attempt limit lives here and is never pruned)
    def record_attempt(self, job_id: str, kind: str, ok: bool, dry_run: bool, note: str = "") -> None:
        self.db.execute("INSERT INTO attempts (job_id, kind, at, ok, dry_run, note) VALUES (?,?,?,?,?,?)",
                        (job_id, kind, now(), int(ok), int(dry_run), note))
        self.db.commit()

    def attempts(self, job_id: str, kind: str, real_only: bool = True) -> int:
        q = "SELECT COUNT(*) FROM attempts WHERE job_id=? AND kind=?"
        if real_only:
            q += " AND dry_run=0"
        return self.db.execute(q, (job_id, kind)).fetchone()[0]

    def succeeded(self, job_id: str, kind: str) -> bool:
        return self.db.execute("SELECT 1 FROM attempts WHERE job_id=? AND kind=? AND ok=1 AND dry_run=0",
                               (job_id, kind)).fetchone() is not None

    def count_today(self, kind: str) -> int:
        today = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d")
        return self.db.execute("SELECT COUNT(*) FROM attempts WHERE kind=? AND dry_run=0 AND at>=?",
                               (kind, today)).fetchone()[0]

    # ---- flags (shown in the digest: needs the user)
    def flag(self, job_id: str, reason: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO flags VALUES (?,?,?)", (job_id, reason, now()))
        self.db.commit()

    def flags(self) -> list[dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT f.job_id, f.reason, f.at, j.title, j.company FROM flags f LEFT JOIN jobs j ON j.id=f.job_id "
            "ORDER BY f.at DESC")]

    def clear_flag(self, job_id: str, reason: str) -> None:
        self.db.execute("DELETE FROM flags WHERE job_id=? AND reason=?", (job_id, reason))
        self.db.commit()

    # ---- application tracker
    def upsert_application(self, company: str, title: str, status: str, source: str = "", job_id: str = "") -> None:
        """Add or advance an application. A status never moves backwards (offer > interview > viewed > applied)."""
        key = f"{company.strip().lower()}|{title.strip().lower()}"
        old = self.db.execute("SELECT status FROM applications WHERE key=?", (key,)).fetchone()
        t = now()
        if old is None:
            self.db.execute("INSERT INTO applications (key, company, title, status, source, job_id, created, updated) "
                            "VALUES (?,?,?,?,?,?,?,?)", (key, company.strip(), title.strip(), status, source, job_id, t, t))
        elif _advances(old["status"], status):
            self.db.execute("UPDATE applications SET status=?, updated=? WHERE key=?", (status, t, key))
        self.db.commit()

    def applications(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM applications ORDER BY updated DESC")]

    @staticmethod
    def app_key(company: str, title: str) -> str:
        return f"{company.strip().lower()}|{title.strip().lower()}"

    def get_application(self, key: str) -> dict | None:
        r = self.db.execute("SELECT * FROM applications WHERE key=?", (key,)).fetchone()
        return dict(r) if r else None

    def move_application(self, key: str, status: str, notes: str | None = None) -> dict:
        """A person moves a kanban card: any status, backwards too. Raises KeyError / ValueError."""
        if status not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        if self.get_application(key) is None:
            raise KeyError(key)
        if notes is None:
            self.db.execute("UPDATE applications SET status=?, updated=? WHERE key=?", (status, now(), key))
        else:
            self.db.execute("UPDATE applications SET status=?, notes=?, updated=? WHERE key=?",
                            (status, notes[:4000], now(), key))
        self.db.commit()
        return self.get_application(key)  # type: ignore[return-value]

    def save_job(self, job_id: str) -> str:
        """Put a job on the kanban as 'saved'. Returns the card key."""
        j = self.get_job(job_id)
        if j is None:
            raise KeyError(job_id)
        key = self.app_key(j["company"] or "?", j["title"] or job_id)
        if self.get_application(key) is None:
            t = now()
            self.db.execute("INSERT INTO applications (key, company, title, status, source, job_id, created, updated, url)"
                            " VALUES (?,?,?,?,?,?,?,?,?)", (key, j["company"] or "?", j["title"] or job_id, "saved",
                                                            "manual", job_id, t, t, j["url"]))
            self.db.commit()
        return key

    def delete_application(self, key: str) -> bool:
        n = self.db.execute("DELETE FROM applications WHERE key=?", (key,)).rowcount
        self.db.commit()
        return n > 0

    def mark_ghosted(self, days: int) -> int:
        """Applications with no news for N days become 'ghosted' (returns how many)."""
        cut = (dt.datetime.now(dt.UTC) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        n = self.db.execute("UPDATE applications SET status='ghosted', updated=? WHERE status IN ('applied','viewed') "
                            "AND updated < ?", (now(), cut)).rowcount
        self.db.commit()
        return n

    # ---- hiring posts
    def upsert_post(self, p: dict) -> bool:
        old = self.db.execute("SELECT 1 FROM posts WHERE id=?", (p["id"],)).fetchone()
        if old:
            self.db.execute("UPDATE posts SET score=?, why=?, hiring=?, emails=? WHERE id=?",
                            (p.get("score", 0), p.get("why", ""), int(p.get("hiring", False)), json.dumps(p["emails"]),
                             p["id"]))
        else:
            self.db.execute("INSERT INTO posts (id, source, author, author_url, url, text, emails, posted_at, hiring, score,"
                            " why, first_seen) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                            (p["id"], p["source"], p.get("author", ""), p.get("author_url", ""), p.get("url", ""),
                             p["text"], json.dumps(p["emails"]), p.get("posted_at", ""), int(p.get("hiring", False)),
                             p.get("score", 0), p.get("why", ""), now()))
        self.db.commit()
        return old is None

    def posts(self, status: str | None = None) -> list[dict]:
        q, a = "SELECT * FROM posts", []
        if status:
            q += " WHERE status=?"
            a.append(status)
        out = []
        for r in self.db.execute(q + " ORDER BY score DESC, first_seen DESC", a):
            d = dict(r)
            d["emails"] = json.loads(d["emails"] or "[]")
            d["hiring"] = bool(d["hiring"])
            out.append(d)
        return out

    def get_post(self, post_id: str) -> dict | None:
        return next((p for p in self.posts() if p["id"] == post_id), None)

    def set_post(self, post_id: str, **fields) -> None:
        allowed = {"status", "reason", "draft_folder", "sent_at", "sent_to"}
        keys = [k for k in fields if k in allowed]
        if keys:
            self.db.execute(f"UPDATE posts SET {', '.join(k + '=?' for k in keys)} WHERE id=?",
                            [fields[k] for k in keys] + [post_id])
            self.db.commit()

    def add_sent_mail(self, post_id: str, address: str, subject: str, text: str) -> None:
        self.db.execute("INSERT INTO sent_mail (post_id, address, at, subject, text) VALUES (?,?,?,?,?)",
                        (post_id, address, now(), subject, text[:6000]))
        self.db.commit()

    def sent_mail(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM sent_mail ORDER BY at DESC")]

    def sent_today(self) -> int:
        today = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d")
        return self.db.execute("SELECT COUNT(*) FROM sent_mail WHERE at>=?", (today,)).fetchone()[0]

    def follow_ups(self, days: int) -> list[dict]:
        """Applications sent N+ days ago with no news since (applied/viewed and not updated)."""
        cut = (dt.datetime.now(dt.UTC) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM applications WHERE status IN ('applied','viewed') AND updated < ? ORDER BY updated", (cut,))]

    # ---- source runs (dashboard "Sources & runs")
    def add_source_run(self, run_id: int | None, source: str, ok: bool, jobs: int, error: str = "", fix: str = "",
                       secs: float = 0.0) -> None:
        self.db.execute("INSERT INTO source_runs (run_id, source, at, ok, jobs, error, fix, secs) VALUES (?,?,?,?,?,?,?,?)",
                        (run_id, source, now(), int(ok), jobs, error[:500], fix[:300], round(secs, 2)))
        self.db.commit()

    def source_status(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT s.* FROM source_runs s JOIN (SELECT source, MAX(id) AS id FROM source_runs GROUP BY source) m "
            "ON m.id = s.id ORDER BY s.source")
        out = []
        for r in rows:
            d = dict(r)
            d["fails_in_row"] = self._fails_in_row(d["source"])
            out.append(d)
        return out

    def _fails_in_row(self, source: str) -> int:
        n = 0
        for r in self.db.execute("SELECT ok FROM source_runs WHERE source=? ORDER BY id DESC LIMIT 20", (source,)):
            if r["ok"]:
                break
            n += 1
        return n

    def runs(self, limit: int = 30) -> list[dict]:
        return [{**dict(r), "summary": json.loads(r["summary"] or "{}")}
                for r in self.db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,))]

    # ---- CV versions (which CV went where)
    def add_cv_version(self, job_id: str, folder: str, match: int, factuality: str, ats: str, note: str = "") -> int:
        v = (self.db.execute("SELECT MAX(version) FROM cv_versions WHERE job_id=?", (job_id,)).fetchone()[0] or 0) + 1
        self.db.execute("INSERT INTO cv_versions (job_id, version, at, folder, match, factuality, ats, note) "
                        "VALUES (?,?,?,?,?,?,?,?)", (job_id, v, now(), folder, match, factuality, ats, note))
        self.db.commit()
        return v

    def next_cv_version(self, job_id: str) -> int:
        return (self.db.execute("SELECT MAX(version) FROM cv_versions WHERE job_id=?", (job_id,)).fetchone()[0] or 0) + 1

    def cv_versions(self, job_id: str | None = None) -> list[dict]:
        q = ("SELECT v.*, j.title, j.company FROM cv_versions v LEFT JOIN jobs j ON j.id=v.job_id")
        args: list = []
        if job_id:
            q += " WHERE v.job_id=?"
            args.append(job_id)
        return [dict(r) for r in self.db.execute(q + " ORDER BY v.at DESC, v.version DESC", args)]

    def mark_cv_sent(self, job_id: str, version: int, sent: bool = True) -> None:
        self.db.execute("UPDATE cv_versions SET sent=? WHERE job_id=? AND version=?", (int(sent), job_id, version))
        self.db.commit()

    # ---- recruiters / people (third-party data: minimal, purgeable)
    def upsert_person(self, p: dict) -> bool:
        t = now()
        old = self.db.execute("SELECT 1 FROM people WHERE username=?", (p["username"],)).fetchone()
        if old:
            self.db.execute("UPDATE people SET last_seen=?, headline=?, location=? WHERE username=?",
                            (t, p.get("headline", ""), p.get("location", ""), p["username"]))
        else:
            self.db.execute("INSERT INTO people (username, name, headline, location, degree, status, first_seen, last_seen) "
                            "VALUES (?,?,?,?,?,?,?,?)",
                            (p["username"], p.get("name", ""), p.get("headline", ""), p.get("location", ""),
                             p.get("degree", ""), "new", t, t))
        self.db.commit()
        return old is None

    def people(self, status: str | None = None) -> list[dict]:
        q, a = "SELECT * FROM people", []
        if status:
            q += " WHERE status=?"
            a.append(status)
        return [dict(r) for r in self.db.execute(q + " ORDER BY first_seen DESC", a)]

    def list_person(self, key: str, name: str, kind: str, why: str, url: str = "", headline: str = "") -> bool:
        """Add someone to the people list (recruiter, hiring contact, post author) with the reason they are there."""
        t = now()
        old = self.db.execute("SELECT 1 FROM people WHERE username=?", (key,)).fetchone()
        if old:
            self.db.execute("UPDATE people SET last_seen=?, why=COALESCE(NULLIF(?, ''), why) WHERE username=?",
                            (t, why, key))
        else:
            self.db.execute("INSERT INTO people (username, name, headline, location, degree, status, first_seen, last_seen,"
                            " kind, why, url) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (key, name, headline, "", "", "listed", t, t, kind, why, url))
        self.db.commit()
        return old is None

    def set_contacted(self, username: str, contacted: bool) -> None:
        self.db.execute("UPDATE people SET contacted=? WHERE username=?", (int(contacted), username))
        self.db.commit()

    def set_person_status(self, username: str, status: str) -> None:
        self.db.execute("UPDATE people SET status=? WHERE username=?", (status, username))
        self.db.commit()

    def purge_people(self, older_than_days: int) -> int:
        """Delete contacts not seen for N days; N <= 0 deletes every stored contact."""
        if older_than_days <= 0:
            n = self.db.execute("DELETE FROM people").rowcount
            self.db.commit()
            return n
        cut = (dt.datetime.now(dt.UTC) - dt.timedelta(days=older_than_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        n = self.db.execute("DELETE FROM people WHERE last_seen < ?", (cut,)).rowcount
        self.db.commit()
        return n

    # ---- judge (LLM second opinion: advice only, never changes score, tier or actions)
    def set_judge(self, job_id: str, fit: str, reason: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO judge VALUES (?,?,?,?)", (job_id, fit, reason, now()))
        self.db.commit()

    def judge(self, job_id: str) -> dict | None:
        r = self.db.execute("SELECT * FROM judge WHERE job_id=?", (job_id,)).fetchone()
        return dict(r) if r else None

    # ---- mailbox bookkeeping
    def mail_seen(self, msgid: str) -> bool:
        return self.db.execute("SELECT 1 FROM mail_seen WHERE msgid=?", (msgid,)).fetchone() is not None

    def mark_mail_seen(self, msgid: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO mail_seen VALUES (?,?)", (msgid, now()))
        self.db.commit()

    # ---- runs
    def add_run(self, dry_run: bool, summary: dict) -> int:
        cur = self.db.execute("INSERT INTO runs (at, dry_run, summary) VALUES (?,?,?)",
                              (now(), int(dry_run), json.dumps(summary)))
        self.db.commit()
        return int(cur.lastrowid or 0)

    def last_run(self) -> dict | None:
        r = self.db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        return None if r is None else {**dict(r), "summary": json.loads(r["summary"] or "{}")}
