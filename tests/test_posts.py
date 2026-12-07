# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Hiring posts: detection, skip rules, drafts with a tailored CV, click-to-send with every guard, follow-ups,
prep packs and the people list."""

import datetime as dt
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from forsa import api, cli, followup, onboarding, postmail, posts, postsources
from forsa.cv import parser
from forsa.models import Job
from forsa.store import Store

FIX = Path(__file__).parent / "fixtures"
CV = (FIX / "cv" / "sample_cv.txt").read_text(encoding="utf-8")
POST = ("We're hiring a Data Engineer to build Python, Airflow and dbt pipelines on Snowflake. 3+ years. "
        "Send your CV to talent@example.com")


def P(text=POST, **kw):
    p = posts.make("manual", text, author=kw.pop("author", "Ana Example"))
    p.update(score=kw.pop("score", 80), **kw)
    return p


def test_detection():
    p = P()
    assert p["emails"] == ["talent@example.com"] and p["hiring"]
    assert not posts.make("x", "I'm looking for a new role. #opentowork me@example.com")["hiring"]
    assert posts.emails_in("noreply@example.com real@example.com") == ["real@example.com"]


@pytest.mark.parametrize("text,why", [
    ("We're hiring a Data Engineer. Python.", "no email"),
    (POST + " Position closed, thanks all.", "closed"),
    (POST + " Local candidates only.", "locals"),
    (POST + " Unpaid trial.", "excluded keyword"),
])
def test_skip_reasons(cfg, text, why):
    assert why in posts.skip_reason(P(text), cfg, [])


def test_low_score_and_repeat_rules(cfg):
    assert "below posts.min_score" in posts.skip_reason(P(score=10), cfg, [])
    now = dt.datetime.now(dt.UTC)
    recent = [{"address": "talent@example.com", "text": "other unrelated words entirely", "at": now.isoformat()}]
    assert "less than 7 days" in posts.skip_reason(P(), cfg, recent)
    old_same = [{"address": "talent@example.com", "text": POST, "at": (now - dt.timedelta(days=30)).isoformat()}]
    assert "same post" in posts.skip_reason(P(), cfg, old_same)
    assert posts.skip_reason(P(), cfg, []) is None


def test_audit_counts(cfg):
    au = posts.audit([P(), P("no address here, we're hiring"), P(score=1)], cfg, [])
    assert au["total"] == 3 and au["draftable"] == 1 and sum(au["reasons"].values()) == 2


def test_linkedin_parse():
    ps = postsources.parse_linkedin(json.loads((FIX / "posts" / "linkedin_search_posts.json").read_text(encoding="utf-8")))
    assert ps[0]["author"] == "Ana Example" and ps[0]["emails"] == ["talent@example.com"] and ps[0]["hiring"]
    assert ps[0]["url"].endswith("activity:1111/") and ps[0]["author_url"].endswith("/in/ana-example-0000/")
    assert not ps[1]["hiring"]


def test_hn_posts_with_emails():
    files = [FIX / "sources" / "hn_search.json", FIX / "sources" / "hn_item.json"]
    calls = []

    def fetch(url, data, headers):
        calls.append(url)
        return files[min(len(calls), 2) - 1].read_bytes()

    ps = postsources.from_hn(fetch=fetch)
    assert ps and all(p["emails"] and p["hiring"] and p["url"].startswith("https://news.ycombinator.com/") for p in ps)


@pytest.fixture
def ready(tmp_path, cfg):
    onboarding.save_master(tmp_path, parser.parse(CV))
    store = Store(tmp_path / "data" / "forsa.sqlite")
    p = P()
    store.upsert_post(p)
    yield tmp_path, cfg, store, p
    store.close()


def test_draft_is_truthful_and_never_mentions(ready):
    root, cfg, store, p = ready
    cfg["posts"]["never_mention"] = ["Lisbon"]
    d = postmail.draft(root, cfg, store, p)
    text = (root / d["folder"] / "email.txt").read_text(encoding="utf-8")
    assert d["to"] == "talent@example.com" and "Lisbon" not in text and "Jane Example" in text
    assert (root / d["cv_pdf"]).read_bytes()[:5] == b"%PDF-"
    assert store.get_post(p["id"])["status"] == "drafted"
    assert not [j for j in store.jobs() if j["id"] == p["id"]]  # hidden from the job feed


def test_llm_email_with_invented_claim_falls_back_to_template(ready):
    root, cfg, store, p = ready

    class FakeLLM:
        enabled = True

        def complete(self, prompt, max_tokens=0):
            return ("Hello, I led a team of 40 engineers at Google for 12 years and cut costs by 90%. " * 4).strip()

    d = postmail.draft(root, cfg, store, p, FakeLLM())
    assert d["written_by"] == "template"


class FakeSMTP:
    sent = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, u, p):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


def test_send_needs_every_switch(ready, monkeypatch):
    root, cfg, store, p = ready
    postmail.draft(root, cfg, store, p)
    with pytest.raises(postmail.SendRefused, match="sending is off"):
        postmail.send(root, cfg, store, p["id"], FakeSMTP)
    cfg["safety"].update(send_emails=True, dry_run=False)
    with pytest.raises(postmail.SendRefused, match="FORSA_SMTP_USER"):
        postmail.send(root, cfg, store, p["id"], FakeSMTP)
    monkeypatch.setenv("FORSA_SMTP_USER", "me@example.com")
    monkeypatch.setenv("FORSA_SMTP_PASSWORD", "app-password")
    FakeSMTP.sent.clear()
    r = postmail.send(root, cfg, store, p["id"], FakeSMTP)
    msg = FakeSMTP.sent[0]
    assert r["sent_to"] == msg["To"] == "talent@example.com"
    assert any(part.get_filename().endswith(".pdf") for part in msg.iter_attachments())
    assert store.applications()[0]["status"] == "applied"
    with pytest.raises(postmail.SendRefused):  # never twice
        postmail.send(root, cfg, store, p["id"], FakeSMTP)


def test_daily_cap(ready, monkeypatch):
    root, cfg, store, p = ready
    postmail.draft(root, cfg, store, p)
    cfg["safety"].update(send_emails=True, dry_run=False)
    cfg["posts"]["max_sends_per_day"] = 0
    with pytest.raises(postmail.SendRefused, match="daily limit"):
        postmail.send(root, cfg, store, p["id"], FakeSMTP)


def test_followups_prep_and_people(ready):
    root, cfg, store, p = ready
    store.upsert_application("Acme", "Data Engineer", "applied")
    store.db.execute("UPDATE applications SET updated='2020-01-01T00:00:00Z', created='2020-01-01T00:00:00Z'")
    f = followup.follow_ups(store, cfg, "Jane")
    assert f and "Data Engineer" in f[0]["draft"]
    store.upsert_job(Job("j1", "demo", "Data Engineer", "Acme", description="Python, Airflow. Kubernetes required.").to_row())
    text = followup.prep_pack(root, cfg, store, "j1").read_text(encoding="utf-8")
    assert "kubernetes" in text.lower() and "Questions to ask" in text
    postmail.draft(root, cfg, store, p)
    followup.sync_people(store)
    ppl = followup.people(store, "Data Engineer | Python", "Jane Example")
    assert ppl[0]["kind"] == "post author" and "Ana" in ppl[0]["message"]


def test_api_posts_flow(tmp_path):
    c = TestClient(api.create_app(tmp_path))
    H = {"X-Forsa": "1"}
    c.post("/api/cv", files={"file": ("cv.txt", CV.encode(), "text/plain")}, headers=H)
    c.post("/api/onboarding", json={"sources": ["demo"]}, headers=H)
    r = c.post("/api/posts", json={"text": POST, "author": "Ana Example"}, headers=H).json()
    assert r["skip_reason"] is None or "score" in r["skip_reason"]
    d = c.post(f"/api/posts/{r['id']}/draft", headers=H)
    assert d.status_code == 200, d.text
    assert c.put(f"/api/posts/{r['id']}/email", json={"text": "Hello, edited by me."}, headers=H).json()["ok"]
    lst = c.get("/api/posts").json()
    assert lst["items"][0]["email"] == "Hello, edited by me." and lst["can_send"] is False
    s = c.post(f"/api/posts/{r['id']}/send", headers=H)
    assert s.status_code == 409 and "sending is off" in s.json()["detail"]
    assert c.get("/api/people").json()[0]["kind"] == "post author"


def test_cli_posts(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FORSA_HOME", str(tmp_path))
    cli.main(["init", "--yes", "--offline", "--cv", str(FIX / "cv" / "sample_cv.txt")])
    f = tmp_path / "post.txt"
    f.write_text(POST, encoding="utf-8")
    assert cli.main(["posts", "add", "--text", str(f), "--author", "Ana"]) == 0
    import re

    pid = re.search(r"added (post-\w+)", capsys.readouterr().out).group(1)
    assert cli.main(["posts", "draft", pid]) == 0
    assert cli.main(["posts", "send", pid]) == 3
    assert "sending is off" in capsys.readouterr().out
    assert cli.main(["posts", "audit"]) == 0
