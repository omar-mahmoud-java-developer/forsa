# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Scout gaps implemented in this revamp: liveness/scam signals, add-a-job, outcome stats, kanban moves."""

import datetime as dt
import io
import urllib.error

import pytest

from forsa import addjob, cli, liveness, stats
from forsa.models import Job


class _Resp(io.BytesIO):
    def __init__(self, body: str, url: str):
        super().__init__(body.encode())
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_for(body="", url="https://jobs.example.com/12345", code=None):
    def op(req, timeout=0):
        if code:
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
        return _Resp(body, url)
    return op


def test_liveness_closed_by_status_and_text_and_redirect():
    assert liveness.check("https://jobs.example.com/12345", opener_for(code=404))[0] == "closed"
    assert liveness.check("https://jobs.example.com/12345", opener_for("<p>This job is no longer accepting applications</p>"))[0] == "closed"
    assert liveness.check("https://jobs.example.com/12345", opener_for("<p>Careers</p>", "https://jobs.example.com/"))[0] == "closed"
    assert liveness.check("https://jobs.example.com/12345", opener_for("<h1>Backend Engineer</h1> Apply now"))[0] == "open"
    assert liveness.check("https://www.linkedin.com/jobs/view/1")[0] == "unknown"


def test_scam_and_ghost_signals():
    old = (dt.date.today() - dt.timedelta(days=90)).isoformat()
    w = liveness.signals({"title": "Data entry", "description": "Pay a small registration fee. Contact us only on Telegram.",
                          "posted_at": old})
    assert any("pay" in x for x in w) and any("chat app" in x for x in w) and any("ghost" in x for x in w)
    assert liveness.signals({"title": "Engineer", "description": "Python and SQL.", "posted_at": ""}) == []


def test_add_job_from_json_ld():
    html = """<html><head><script type="application/ld+json">{"@context":"https://schema.org","@type":"JobPosting",
    "title":"Site Reliability Engineer","hiringOrganization":{"@type":"Organization","name":"Example Corp"},
    "jobLocation":{"@type":"Place","address":{"addressLocality":"Dubai","addressCountry":"AE"}},
    "datePosted":"2026-12-01","description":"&lt;p&gt;Kubernetes and Terraform.&lt;/p&gt;"}</script></head></html>"""
    j = addjob.from_html(html, "https://example.com/jobs/9")
    assert (j.title, j.company, j.location, j.posted_at) == ("Site Reliability Engineer", "Example Corp", "Dubai, AE", "2026-12-01")
    assert j.description == "Kubernetes and Terraform." and j.id.startswith("manual-")


def test_add_job_without_structured_data_uses_title():
    j = addjob.from_html("<html><head><title>QA Lead - Acme</title></head><body>Selenium</body></html>", "https://x.io/j")
    assert j.title == "QA Lead - Acme"


def test_cli_add_text_and_stats(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FORSA_HOME", str(tmp_path))
    cli.main(["init", "--yes", "--offline"])
    ad = tmp_path / "ad.txt"
    ad.write_text("We need Python and PostgreSQL. 3 years of experience. Berlin.")
    assert cli.main(["add", "--text", str(ad), "--title", "Backend Engineer", "--company", "Acme", "--save"]) == 0
    out = capsys.readouterr().out
    assert "saved to your tracker" in out
    assert cli.main(["stats"]) == 0
    assert "saved 1" in capsys.readouterr().out


def test_kanban_moves_and_stats(store):
    store.upsert_job(Job("j1", "remotive", "Dev", "A", score=85).to_row())
    store.upsert_job(Job("j2", "arbeitnow", "Dev", "B", score=55).to_row())
    k1, k2 = store.save_job("j1"), store.save_job("j2")
    store.move_application(k1, "applied")
    store.move_application(k1, "interview", notes="call on Monday")
    store.move_application(k2, "applied")
    store.move_application(k2, "rejected")
    store.move_application(k2, "applied")  # people can move cards back
    assert store.get_application(k2)["status"] == "applied"
    assert store.get_application(k1)["notes"] == "call on Monday"
    with pytest.raises(ValueError):
        store.move_application(k1, "hired")
    s = stats.compute(store)
    assert s["funnel"]["interview"] == 1 and s["applied_total"] == 2 and s["interview_rate"] == 50
    assert s["by"]["source"]["remotive"]["interviews"] == 1


def test_ghosted_after_days(store):
    store.upsert_application("Acme", "Dev", "applied")
    store.db.execute("UPDATE applications SET updated='2020-01-01T00:00:00Z'")
    assert store.mark_ghosted(30) == 1
    assert store.applications()[0]["status"] == "ghosted"
    store.upsert_application("Acme", "Dev", "interview")  # news after all: it moves on
    assert store.applications()[0]["status"] == "interview"
