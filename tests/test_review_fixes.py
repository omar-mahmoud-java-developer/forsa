# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Regression tests for the code-review findings on the revamp branch."""

import json
import sqlite3
import threading

import pytest

from forsa import cli, liveness, pipeline
from forsa.models import Job
from forsa.normalize import canonical_url, dedupe
from forsa.providers import base, load_builtins
from forsa.scoring import score_job
from forsa.store import Store

load_builtins()


def J(**kw):
    base_ = dict(id="x", source="t", title="Backend Engineer", company="Acme", location="Remote (US)",
                 description="Python and PostgreSQL. 3 years.", work_mode="remote")
    return Job(**{**base_, **kw})


@pytest.mark.parametrize("loc", ["Remote (US)", "Remote - UK", "Remote, EU"])
def test_remote_limited_to_a_country_code_is_restricted(cfg, loc):
    cfg["search"]["locations"] = [{"name": "Cairo, Egypt"}, {"name": "Remote"}]
    j = score_job(J(location=loc), cfg)
    assert j.extra["breakdown"]["location"]["reason"].startswith("remote, but only") and j.score <= 60


def test_remote_anywhere_is_full_points(cfg):
    j = score_job(J(location="Remote - Worldwide"), cfg)
    assert j.extra["breakdown"]["location"]["reason"] == "remote, as you want"


def test_init_never_overwrites_a_lone_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("FORSA_HOME", str(tmp_path))
    (tmp_path / "profile.md").write_text("name: Hand Written\n")
    assert cli.main(["init", "--yes", "--offline"]) == 1
    assert (tmp_path / "profile.md").read_text(encoding="utf-8") == "name: Hand Written\n"


class _Src(base.Provider):
    name = "srcA"

    def __init__(self, jobs):
        self.jobs = jobs

    def search(self, search_cfg):
        return [Job(**{**j.__dict__, "extra": dict(j.extra)}) for j in self.jobs]


def test_also_on_survives_later_runs(tmp_path, cfg, profile):
    store = Store(tmp_path / "s.sqlite")
    a = Job("a-1", "srcA", "Data Engineer", "Acme", "Remote", "https://a.example/1", "", work_mode="remote")
    b = Job("b-1", "srcB", "Data Engineer", "Acme", "Remote", "https://b.example/1", "", work_mode="remote")
    pb, pa = _Src([b]), _Src([a])
    pb.name = "srcB"
    pipeline.run(tmp_path, cfg, profile, store, [pa], sleep=lambda s: None)
    pipeline.run(tmp_path, cfg, profile, store, [pb], sleep=lambda s: None)
    assert json.loads(store.get_job("a-1")["data"])["also_on"][0]["source"] == "srcB"
    pipeline.run(tmp_path, cfg, profile, store, [pa], sleep=lambda s: None)
    assert json.loads(store.get_job("a-1")["data"])["also_on"][0]["source"] == "srcB"


def test_fragment_routes_are_different_jobs():
    assert canonical_url("https://careers.acme.com/#/jobs/101") != canonical_url("https://careers.acme.com/#/jobs/202")
    assert canonical_url("https://acme.com/jobs/1#apply") == "https://acme.com/jobs/1"
    x = Job("1", "rss", "Backend Engineer", "", "", "https://careers.acme.com/#/jobs/101")
    y = Job("2", "rss", "Data Analyst", "", "", "https://careers.acme.com/#/jobs/202")
    assert len(dedupe([x, y])) == 2


def test_concurrent_migration_of_v1_db(tmp_path):
    p = tmp_path / "old.sqlite"
    db = sqlite3.connect(p)
    db.executescript("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT); INSERT INTO meta VALUES ('schema_version','1');"
                     "CREATE TABLE jobs (id TEXT PRIMARY KEY, source TEXT NOT NULL, title TEXT, company TEXT, location TEXT,"
                     " url TEXT, description TEXT, score INTEGER, tier TEXT, why TEXT, easy_apply INTEGER DEFAULT 0,"
                     " first_seen TEXT, last_seen TEXT, data TEXT);"
                     "CREATE TABLE applications (key TEXT PRIMARY KEY, company TEXT, title TEXT, status TEXT NOT NULL,"
                     " source TEXT, job_id TEXT, created TEXT, updated TEXT);")
    db.commit()
    db.close()
    errors = []

    def open_store():
        try:
            Store(p).close()
        except Exception as ex:  # noqa: BLE001
            errors.append(ex)

    threads = [threading.Thread(target=open_store) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == [], [repr(e) for e in errors]


def test_redirect_to_another_specific_page_is_not_closed():
    class R:
        def __init__(self, url):
            self.url = url

        def read(self, n):
            return b"<h1>Backend Engineer</h1><p>Apply now</p>"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    ats = "https://acme.wd3.myworkdayjobs.com/en-US/careers/job/Backend-Engineer_R-123"
    assert liveness.check("https://www.adzuna.co.uk/jobs/land/ad/4512345678?se=x", lambda req, timeout=0: R(ats))[0] == "open"
    assert liveness.check("https://acme.com/careers/jobs/4512345678", lambda req, timeout=0: R("https://acme.com/careers/jobs"))[0] == "closed"


def test_manual_add_keeps_fingerprint(tmp_path, monkeypatch):
    monkeypatch.setenv("FORSA_HOME", str(tmp_path))
    cli.main(["init", "--yes", "--offline"])
    ad = tmp_path / "ad.txt"
    ad.write_text("Python.")
    cli.main(["add", "--text", str(ad), "--title", "Backend Engineer", "--company", "Acme"])
    s = Store(tmp_path / "data" / "forsa.sqlite")
    assert all(j["fingerprint"] for j in s.jobs())


def test_apify_input_with_quotes(monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "t")
    sent = []

    def fetch(url, data, headers):
        sent.append(json.loads(data))
        return b"[]"

    p = base.create("apify", options={"actor": "a~b", "input": {"q": "{query}"}}, fetch=fetch)
    p.search({"titles": ['"Senior" Java\\Dev'], "keywords": [], "locations": [], "posted_within_days": 3})
    assert sent[0] == {"q": '"Senior" Java\\Dev'}


def test_jobs_query_bounds(tmp_path):
    from fastapi.testclient import TestClient

    from forsa import api

    c = TestClient(api.create_app(tmp_path))
    assert c.get("/api/jobs?offset=-1").status_code == 422
    assert c.get("/api/jobs?limit=0").status_code == 422
