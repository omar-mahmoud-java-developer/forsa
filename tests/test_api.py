# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""REST API used by the dashboard: onboarding, jobs, tailoring, kanban, sources, guards."""

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from forsa import api
from forsa.models import Job
from forsa.store import Store

CV = (Path(__file__).parent / "fixtures" / "cv" / "sample_cv.txt").read_bytes()
H = {"X-Forsa": "1"}


@pytest.fixture
def client(tmp_path):
    return TestClient(api.create_app(tmp_path)), tmp_path


def _onboard(c):
    r = c.post("/api/cv", files={"file": ("cv.txt", io.BytesIO(CV), "text/plain")}, headers=H)
    assert r.status_code == 200, r.text
    r = c.post("/api/onboarding", json={"sources": ["demo"]}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def test_health_before_setup(client):
    c, _ = client
    h = c.get("/api/health").json()
    assert h["set_up"] is False and h["dry_run"] is True


def test_mutations_need_header(client):
    c, _ = client
    assert c.post("/api/onboarding", json={}).status_code == 403
    assert c.post("/api/cv", files={"file": ("cv.txt", io.BytesIO(CV), "text/plain")}).status_code == 403


def test_foreign_host_is_refused(client):
    c, _ = client
    assert c.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


def test_onboarding_from_cv_then_jobs_and_tailor(client):
    c, root = client
    out = _onboard(c)
    assert out["config"]["safety"]["dry_run"] is True and "Data Engineer" in out["config"]["search"]["titles"]
    assert c.post("/api/onboarding", json={}, headers=H).status_code == 409
    s = Store(root / "data" / "forsa.sqlite")
    s.upsert_job(Job("j1", "demo", "Data Engineer", "Acme", "Lisbon, Portugal", "https://example.com/1",
                     "Requirements: Python, SQL, Airflow and dbt. Kubernetes is a plus.", score=80, tier="best").to_row())
    s.close()
    jobs = c.get("/api/jobs?q=data&min_score=50").json()
    assert jobs["total"] == 1 and jobs["items"][0]["id"] == "j1"
    assert c.get("/api/jobs?source=nope").json()["total"] == 0
    m = c.get("/api/jobs/j1/match").json()
    assert "airflow" in m["requirements"]["required"]
    t = c.post("/api/jobs/j1/tailor", json={}, headers=H)
    assert t.status_code == 200, t.text
    pdf = t.json()["files"]["pdf"]
    f = c.get("/api/files", params={"path": pdf})
    assert f.status_code == 200 and f.content[:5] == b"%PDF-"
    assert c.get("/api/files", params={"path": "config.json"}).status_code == 404  # only output/
    assert c.get("/api/files", params={"path": "output/../config.json"}).status_code == 404
    v = c.get("/api/cv-versions").json()
    assert v[0]["job_id"] == "j1" and any(x.endswith(".docx") for x in v[0]["files"])
    detail = c.get("/api/jobs/j1").json()
    assert detail["cv_versions"] and "breakdown" in detail


def test_kanban(client):
    c, root = client
    _onboard(c)
    s = Store(root / "data" / "forsa.sqlite")
    s.upsert_job(Job("j1", "demo", "Dev", "Acme").to_row())
    s.close()
    card = c.post("/api/applications", json={"job_id": "j1"}, headers=H).json()
    assert card["status"] == "saved"
    moved = c.patch(f"/api/applications/{card['key']}", json={"status": "interview", "notes": "Mon"}, headers=H).json()
    assert moved["status"] == "interview"
    assert c.patch(f"/api/applications/{card['key']}", json={"status": "bogus"}, headers=H).status_code == 422
    assert c.get("/api/stats").json()["funnel"]["interview"] == 1
    assert c.delete(f"/api/applications/{card['key']}", headers=H).json()["ok"]


def test_settings_cannot_touch_safety(client):
    c, _ = client
    _onboard(c)
    r = c.put("/api/settings", json={"config": {"safety": {"dry_run": False}}}, headers=H)
    assert r.status_code == 403
    r = c.put("/api/settings", json={"config": {"search": {"titles": ["Analyst"]}}}, headers=H)
    assert r.status_code == 200 and r.json()["config"]["search"]["titles"] == ["Analyst"]
    assert c.put("/api/settings", json={"config": {"search": {"nope": 1}}}, headers=H).status_code == 422


def test_sources_listing(client):
    c, _ = client
    _onboard(c)
    rows = {x["name"]: x for x in c.get("/api/sources").json()}
    assert rows["demo"]["enabled"] and rows["remotive"]["free"] and rows["adzuna"]["needs"]


def test_bad_cv_is_422(client):
    c, _ = client
    r = c.post("/api/cv", files={"file": ("cv.doc", io.BytesIO(b"\xd0\xcf old"), "application/msword")}, headers=H)
    assert r.status_code == 422 and "unsupported" in r.json()["detail"]


def test_run_in_background(client):
    c, _ = client
    _onboard(c)
    r = c.post("/api/runs", headers=H)
    assert r.status_code in (200, 409)
    import time
    for _ in range(50):
        if c.get("/api/health").json()["run"]["state"] != "running":
            break
        time.sleep(0.1)
    assert c.get("/api/health").json()["run"]["state"] == "done"
    assert c.get("/api/jobs").json()["total"] == 5  # demo source


def test_unknown_api_path_is_404_not_the_page(client):
    c, _ = client
    assert c.get("/api/nope").status_code == 404
