# SPDX-License-Identifier: MIT
"""Problems found by watching a first-time user set Forsa up with the AI setup prompt (Docker, 2026-12-08)."""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from forsa import api, cli
from forsa.cv import builder
from forsa.models import Job
from forsa.providers.linkedin import LinkedInProvider
from forsa.reach import linkedin_public
from forsa.reach.mcp_client import McpUnavailable
from forsa.store import Store

ROOT = Path(__file__).resolve().parents[1]
CV = (Path(__file__).parent / "fixtures" / "cv" / "sample_cv.txt").read_bytes()
H = {"X-Forsa": "1"}

DETAIL_PAGE = """<html><body>
<div class="decorated-job-posting__details">
  <div class="show-more-less-html__markup show-more-less-html__markup--clamp-after-5">
    <p><strong>About us</strong></p><p>We build payments.</p>
    <ul><li>4+ years of Java &amp; Spring Boot</li><li>AWS</li></ul>
  </div>
  <ul class="description__job-criteria-list">
    <li><h3 class="description__job-criteria-subheader">Seniority level</h3>
        <span class="description__job-criteria-text description__job-criteria-text--criteria">Mid-Senior level</span></li>
  </ul>
</div></body></html>"""


# 1. LinkedIn details without the MCP add-on: read the public job page instead of failing every job

def test_public_detail_parses_description_keeping_lines():
    d = linkedin_public.parse_detail(DETAIL_PAGE)
    assert "We build payments." in d["description"]
    assert "4+ years of Java & Spring Boot" in d["description"]
    assert d["description"].index("About us") < d["description"].index("4+ years")
    assert "\n" in d["description"]


def test_public_detail_url():
    assert linkedin_public.detail_url("1234567890").endswith("/jobs-guest/jobs/api/jobPosting/1234567890")


def _no_mcp():
    raise McpUnavailable("neither 'mcp-server-linkedin' nor 'uvx' found")


def test_details_fall_back_to_public_page_and_warn_once(caplog, tmp_path):
    calls: list[str] = []

    def get(url: str) -> str:
        calls.append(url)
        return DETAIL_PAGE

    p = LinkedInProvider(tmp_path, session_factory=_no_mcp, http_get=get, sleep=lambda s: None)
    with caplog.at_level(logging.INFO, logger="forsa.linkedin"):
        a = p.details(Job("111", "linkedin", "Java Engineer"))
        b = p.details(Job("222", "linkedin", "Java Engineer"))
    assert "Spring Boot" in a.description and "Spring Boot" in b.description
    assert [u.rsplit("/", 1)[1] for u in calls] == ["111", "222"]
    assert sum("public job pages" in r.getMessage() for r in caplog.records) == 1


def test_public_details_stop_at_the_cap(tmp_path):
    p = LinkedInProvider(tmp_path, session_factory=_no_mcp, http_get=lambda u: DETAIL_PAGE,
                         sleep=lambda s: None, max_details=1)
    assert p.details(Job("1", "linkedin", "x")).description
    assert p.details(Job("2", "linkedin", "x")).description == ""


# 2. No city in the CV: onboarding asks where you live and keeps it

def _upload(c):
    r = c.post("/api/cv", files={"file": ("cv.txt", io.BytesIO(CV), "text/plain")}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def test_onboarding_home_goes_first_in_locations_and_into_profile(tmp_path):
    c = TestClient(api.create_app(tmp_path))
    _upload(c)
    r = c.post("/api/onboarding", json={"sources": ["demo"], "home": "Cairo, Egypt", "locations": ["Remote"]},
               headers=H)
    assert r.status_code == 200, r.text
    assert [x["name"] for x in r.json()["config"]["search"]["locations"]] == ["Cairo, Egypt", "Remote"]
    assert "Cairo, Egypt" in (tmp_path / "profile.md").read_text(encoding="utf-8")


def test_onboarding_page_asks_home_when_cv_has_no_city():
    page = (ROOT / "web" / "src" / "pages" / "Onboarding.tsx").read_text(encoding="utf-8")
    assert 'id="ob-home"' in page and "home" in page


# 3. Titles and years come from the CV; a generic old title is narrowed with the main skill from the CV

def _cv(headline: str, titles: list[str]) -> dict:
    return {"headline": headline, "experience": [{"title": t, "bullets": []} for t in titles]}


def test_generic_title_gets_the_main_skill_from_the_cv():
    out = builder.target_titles(_cv("Java Backend Engineer · Spring Boot · AWS", ["Java Backend Engineer",
                                                                                "Software Engineer"]))
    assert out == ["Java Backend Engineer", "Java Software Engineer"]


def test_generic_title_kept_when_cv_names_no_skill():
    assert builder.target_titles(_cv("", ["Software Engineer"])) == ["Software Engineer"]


def test_specific_titles_unchanged():
    out = builder.target_titles(_cv("Senior Data Engineer", ["Senior Data Engineer", "Data Analyst"]))
    assert out == ["Senior Data Engineer", "Data Engineer", "Data Analyst"]


# 4. AI writing: only offer what works here

def test_health_reports_which_ai_providers_work(tmp_path, monkeypatch):
    monkeypatch.setattr(api.shutil, "which", lambda name: None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    h = TestClient(api.create_app(tmp_path)).get("/api/health").json()
    assert h["ai"] == {"none": True, "claude-cli": False, "anthropic": False}


def test_onboarding_refuses_ai_that_is_not_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(api.shutil, "which", lambda name: None)
    c = TestClient(api.create_app(tmp_path))
    _upload(c)
    r = c.post("/api/onboarding", json={"sources": ["demo"], "llm_provider": "claude-cli"}, headers=H)
    assert r.status_code == 422 and "Claude Code" in r.text


# 5, 6, 8, 9. The setup prompt

def _prompt() -> str:
    return (ROOT / "docs" / "ai-setup-prompt.md").read_text(encoding="utf-8")


def test_prompt_asks_language_first():
    p = _prompt()
    assert "Arabic or English" in p and p.index("Arabic or English") < p.index("STEPS")


def test_prompt_reads_agent_md_only_if_present():
    assert "AGENT.md if it exists" in _prompt()


def test_prompt_does_not_ask_titles_or_years_again():
    p = _prompt()
    assert "most years a job may ask for" not in p and "a. job titles" not in p
    assert "from my CV" in p


def test_prompt_asks_one_question_at_a_time():
    assert "one question at a time" in _prompt()


# 7. `forsa jobs` shows why each job scored what it did

def test_jobs_command_prints_reasons(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("FORSA_HOME", str(tmp_path))
    cli.main(["init", "--yes", "--offline"])
    s = Store(tmp_path / "data" / "forsa.sqlite")
    s.upsert_job(Job("j1", "demo", "Java Engineer", "Acme", "Remote", "https://example.com/1", "Java",
                     score=70, tier="stretch", why="title matches; remote, as you want").to_row())
    s.close()
    capsys.readouterr()
    cli.main(["jobs"])
    assert "title matches; remote, as you want" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["", "Remote"])
def test_public_detail_empty_page_is_empty(name):
    assert linkedin_public.parse_detail(f"<html>{name}</html>")["description"] == ""


def test_public_details_stop_for_the_run_after_429(tmp_path):
    import urllib.error

    calls: list[str] = []

    def get(url: str) -> str:
        calls.append(url)
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)  # type: ignore[arg-type]

    p = LinkedInProvider(tmp_path, session_factory=_no_mcp, http_get=get, sleep=lambda s: None)
    assert p.details(Job("1", "linkedin", "x")).description == ""
    assert p.details(Job("2", "linkedin", "x")).description == ""
    assert len(calls) == 1


# Post emails read like a person wrote them

def _post(text: str, author: str = "") -> dict:
    from forsa import posts
    return posts.make("manual", text, author=author)


def test_role_after_hiring_colon_stops_at_company():
    from forsa import postmail
    p = _post("Hiring: Backend Python Developer at Beta Labs (remote). FastAPI, PostgreSQL. Email a@example.org")
    assert postmail.role_of(p) == "Backend Python Developer"


def test_role_unknown_says_the_role_in_your_post():
    from forsa import postmail
    assert postmail.role_of(_post("we need help with our backend, mail a@example.org")) == ""


def test_job_title_from_post_is_the_role_not_the_whole_first_line():
    from forsa import posts
    j = posts.as_job(_post("Hiring: Backend Python Developer at Beta Labs (remote). FastAPI. a@example.org"))
    assert j.title == "Backend Python Developer"


@pytest.mark.parametrize("author,greeting", [("Sara Ali", "Hi Sara,"), ("Beta Labs", "Hi Beta Labs team,"),
                                             ("Acme Analytics", "Hi Acme Analytics team,"), ("", "Hello,")])
def test_greeting_person_or_company(author, greeting):
    from forsa import postmail
    assert postmail.greeting(author) == greeting


def test_follow_up_note_without_a_title_names_the_company(tmp_path):
    from forsa import followup
    from forsa.config import DEFAULTS
    s = Store(tmp_path / "f.sqlite")
    s.upsert_application("Acme Group", "", "applied")
    s.db.execute("UPDATE applications SET created='2026-11-01T00:00:00+00:00', updated='2026-11-01T00:00:00+00:00'")
    s.db.commit()
    [f] = followup.follow_ups(s, {"tracker": {**DEFAULTS["tracker"], "follow_up_days": 1}})
    assert "the  role" not in f["draft"] and "applied to Acme Group on 2026-11-01" in f["draft"]


@pytest.mark.parametrize("text,role", [
    ("🎉 #hiring We need a curious Go engineer", ""),
    ("📢 Hiring for a Large Retail Client in Lisbon", ""),
    ("NOW HIRING | Platform Engineer Acme", ""),
    ("We are hiring a Staff Data Engineer (remote)", "Staff Data Engineer"),
])
def test_role_ignores_pronouns_and_noise(text, role):
    from forsa import posts
    assert posts.role(_post(text)) == role


def test_post_author_reason_uses_the_role_not_the_first_line(tmp_path):
    from forsa import followup, posts
    s = Store(tmp_path / "f.sqlite")
    p = posts.make("linkedin", "📢 Big news!\nWe are hiring a Staff Data Engineer. CV to a@example.com",
                   author="Sara Ali", author_url="https://www.linkedin.com/in/sara/")
    s.upsert_post(p)
    s.set_post(p["id"], status="sent")
    followup.sync_people(s)
    [person] = s.people()
    assert person["why"] == "wrote a hiring post for 'Staff Data Engineer'"
