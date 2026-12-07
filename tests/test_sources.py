# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Every built-in API source against a RECORDED response (tests/fixtures/sources/*.json). No network."""

import json
import urllib.error
from pathlib import Path

import pytest

from forsa.models import Job
from forsa.normalize import canonical_url, dedupe, fingerprint, html_to_text, iso_date, relative_to_iso
from forsa.providers import base, http, load_builtins

FIX = Path(__file__).parent / "fixtures" / "sources"
load_builtins()
SEARCH = {"titles": ["Engineer", "Developer", "Manager"], "keywords": ["python"], "locations": [{"name": "Remote"}],
          "posted_within_days": 7, "max_pages": 1, "work_modes": ["remote"], "seniority": {"min_years": 0, "max_years": 9}}


def recorded(*files):
    """A fetch that answers every request with the next recorded file (the last one repeats)."""
    calls = []

    def fetch(url, data, headers):
        calls.append((url, data, headers))
        f = files[min(len(calls), len(files)) - 1]
        return (FIX / f).read_bytes()

    fetch.calls = calls
    return fetch


@pytest.mark.parametrize("name,files,options", [
    ("remotive", ["remotive.json"], {}),
    ("arbeitnow", ["arbeitnow.json"], {"pages": 1}),
    ("remoteok", ["remoteok.json"], {}),
    ("himalayas", ["himalayas.json"], {}),
    ("jobicy", ["jobicy.json"], {}),
    ("hn", ["hn_search.json", "hn_item.json"], {}),
    ("greenhouse", ["greenhouse.json"], {"boards": ["gitlab"]}),
    ("lever", ["lever.json"], {"boards": ["spotify"]}),
    ("ashby", ["ashby.json"], {"boards": ["ashby"]}),
])
def test_source_parses_recorded_response(name, files, options):
    fetch = recorded(*files)
    p = base.create(name, options=options, fetch=fetch)
    jobs = p.search({**SEARCH, "titles": [], "keywords": []})
    assert jobs, f"{name} returned no jobs from its fixture"
    for j in jobs:
        assert isinstance(j, Job) and j.source == name and j.id.startswith(name)
        assert j.title and j.url.startswith("http")
        assert "<p>" not in j.description and "&lt;" not in j.description
        assert j.posted_at == "" or len(j.posted_at) == 10
    assert all("User-Agent" in c[2] and "forsa" in c[2]["User-Agent"] for c in fetch.calls)


def test_remote_sources_mark_remote():
    for name, f in (("remotive", "remotive.json"), ("remoteok", "remoteok.json"), ("himalayas", "himalayas.json")):
        jobs = base.create(name, fetch=recorded(f)).search({**SEARCH, "titles": [], "keywords": []})
        assert all(j.work_mode == "remote" for j in jobs)


def test_board_sources_need_companies():
    with pytest.raises(http.SourceError) as ex:
        base.create("greenhouse", options={}, fetch=recorded("greenhouse.json")).search(SEARCH)
    assert "plugin_options" in ex.value.fix


def test_hn_reads_company_and_role():
    jobs = base.create("hn", fetch=recorded("hn_search.json", "hn_item.json")).search({**SEARCH, "titles": [], "keywords": []})
    assert jobs[0].company and jobs[0].title and jobs[0].url.startswith("https://news.ycombinator.com/item?id=")


def test_adzuna_without_key_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("ADZUNA_APP_ID", raising=False)
    with pytest.raises(http.SourceError) as ex:
        base.create("adzuna", fetch=recorded("remotive.json")).search(SEARCH)
    assert "developer.adzuna.com" in ex.value.fix
    assert base.create("adzuna").check()[0] == "error"


def test_adzuna_with_key(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "key")
    body = {"results": [{"id": "1", "title": "Data Analyst", "company": {"display_name": "Acme"},
                         "location": {"display_name": "London"}, "description": "SQL", "created": "2026-12-01T10:00:00Z",
                         "redirect_url": "https://www.adzuna.co.uk/jobs/details/1", "salary_min": 40000, "salary_max": 50000}]}
    seen = []

    def fetch(url, data, headers):
        seen.append(url)
        return json.dumps(body).encode()

    jobs = base.create("adzuna", options={"country": "gb"}, fetch=fetch).search(SEARCH)
    assert jobs[0].company == "Acme" and jobs[0].salary == "40,000-50,000" and jobs[0].posted_at == "2026-12-01"
    assert "/jobs/gb/search/1" in seen[0]


def _http_error(code):
    def fetch(url, data, headers):
        raise urllib.error.HTTPError(url, code, "x", {}, None)
    return fetch


def test_apify_used_up_credit_fails_soft(monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "t")
    p = base.create("apify", options={"actor": "someone~jobs"}, fetch=_http_error(402))
    with pytest.raises(http.SourceError) as ex:
        p.search(SEARCH)
    assert "free credit" in str(ex.value) and "free sources still run" in ex.value.fix


def test_apify_maps_common_fields(monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "t")
    items = [{"id": "a1", "positionName": "QA Engineer", "companyName": "Initech", "location": "Dubai",
              "url": "https://example.com/j/1", "description": "Selenium", "postedAt": "2026-12-02"}]
    sent = []

    def fetch(url, data, headers):
        sent.append((url, json.loads(data)))
        return json.dumps(items).encode()

    p = base.create("apify", options={"actor": "someone/jobs", "input": {"q": "{query}", "where": "{location}"}},
                    fetch=fetch)
    jobs = p.search({**SEARCH, "titles": ["QA Engineer"], "locations": [{"name": "Dubai"}]})
    assert jobs[0].title == "QA Engineer" and jobs[0].company == "Initech"
    assert sent[0][1] == {"q": "QA Engineer", "where": "Dubai"} and "someone~jobs" in sent[0][0]


def test_rate_limit_is_retried_then_explained():
    sleeps = []
    with pytest.raises(http.SourceError) as ex:
        http.get_json("https://example.com/api", "x", fetch=_http_error(429), sleep=sleeps.append)
    assert len(sleeps) == 2 and "rate limited" in str(ex.value)


def test_forbidden_is_not_retried():
    sleeps = []
    with pytest.raises(http.SourceError):
        http.get_json("https://example.com/api", "x", fetch=_http_error(403), sleep=sleeps.append)
    assert sleeps == []


def test_registry_info_lists_free_and_keyed():
    assert base.info("remotive")["free"] and not base.info("remotive")["needs"]
    assert base.info("adzuna")["needs"] == ["ADZUNA_APP_ID", "ADZUNA_APP_KEY"]
    assert base.info("apify")["free"] is False


# ---- normalize

def test_html_to_text_handles_double_escaped():
    assert html_to_text("&lt;p&gt;Hello &amp;amp; bye&lt;/p&gt;") == "Hello & bye"


def test_dates():
    assert iso_date(1764547200) == "2025-12-01"
    assert iso_date("2026-12-01T10:00:00Z") == "2026-12-01"
    assert iso_date("Mon, 01 Dec 2026 10:00:00 +0000") == "2026-12-01"
    import datetime as dt
    assert relative_to_iso("3 days ago", dt.date(2026, 12, 7)) == "2026-12-04"


def test_canonical_url_drops_tracking():
    assert canonical_url("https://www.Example.com/jobs/1/?utm_source=x&id=2") == "https://example.com/jobs/1?id=2"


def test_dedupe_across_sources():
    a = Job("a-1", "remotive", "Senior Python Developer", "Acme Inc.", "Remote", "https://a.com/1", "short", work_mode="remote")
    b = Job("b-9", "himalayas", "Senior Python Developer", "ACME", "Worldwide", "https://b.com/9", "a much longer text",
            work_mode="remote")
    c = Job("c-1", "remotive", "Data Engineer", "Acme", "Remote", "https://a.com/2", "")
    out = dedupe([a, b, c])
    assert [j.id for j in out] == ["a-1", "c-1"]
    assert out[0].extra["also_on"] == [{"source": "himalayas", "url": "https://b.com/9"}]
    assert out[0].description == "a much longer text"
    assert fingerprint(a) == fingerprint(b)


def test_doctor_reports_each_source_with_fix(tmp_path, monkeypatch):
    from forsa import doctor, onboarding

    cfg = onboarding.build_config(None, ["remotive", "adzuna"])
    (tmp_path / "config.json").write_text(json.dumps(cfg))
    (tmp_path / "profile.md").write_text(onboarding.example_profile())
    monkeypatch.delenv("ADZUNA_APP_ID", raising=False)
    checks = {c.name: c for c in doctor.run_all(tmp_path, probe_linkedin=False, probe_sources=True,
                                                 fetch=_http_error(403))}
    assert checks["source adzuna"].status == "error" and "ADZUNA_APP_ID" in checks["source adzuna"].fix
    assert checks["source remotive"].status == "warn" and "access refused" in checks["source remotive"].message


def test_agent_prompt_comes_from_profile(cfg, profile):
    from forsa import agentprompt

    text = agentprompt.render(cfg, profile, None)
    assert "Jane Doe" in text and "Backend Engineer" in text and "Never invent" in text
