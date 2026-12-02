# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
import pytest

from forsa.models import Job
from forsa.providers import base as pb
from forsa.providers import demo  # noqa: F401
from forsa.providers.linkedin import LinkedInProvider, parse_detail, parse_search
from forsa.retry import CircuitBreaker, CircuitOpen

SEARCH = {"references": {"r": [
    {"kind": "job", "url": "/jobs/view/111/", "text": "Backend Engineer with verification"},
    {"kind": "job", "url": "/jobs/view/222/", "text": "Platform Engineer"},
    {"kind": "company", "url": "/company/x/", "text": "X"},
    {"kind": "job", "url": "/jobs/view/111/", "text": "dup"}]}}
DETAIL = {"sections": {"main": "Acme Co\nBackend Engineer\nBerlin, Germany · 1 day ago · 20 applicants\nHybrid\n"
                               "Easy Apply\nAbout the job\nPython services. 3 years of experience."}}


class FakeSession:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def call(self, tool, **kw):
        self.calls.append((tool, kw))
        return {"search_jobs": SEARCH, "get_job_details": DETAIL}.get(tool, {"ok": True})


def test_registry_and_demo():
    assert "demo" in pb.known() and "linkedin" in pb.known()
    assert len(pb.create("demo").search({})) == 5
    with pytest.raises(KeyError):
        pb.create("nope")


def test_new_provider_needs_no_core_changes(cfg):
    @pb.register("fake-board")
    class Fake(pb.Provider):
        name = "fake-board"

        def search(self, search_cfg):
            return [Job("f1", "fake-board", "Backend Engineer")]

    assert pb.create("fake-board").search(cfg["search"])[0].id == "f1"


def test_parse_search_dedupes_and_filters():
    jobs = parse_search(SEARCH)
    assert [j.id for j in jobs] == ["111", "222"] and jobs[0].title == "Backend Engineer"


def test_parse_detail():
    j = parse_detail(DETAIL, Job("111", "linkedin", ""))
    assert j.company == "Acme Co" and j.easy_apply and j.work_mode == "hybrid" and "Python" in j.description


def listing(ids, location="Berlin, Germany"):
    title = '<h3 class="base-search-card__title">Backend Engineer</h3>'
    return "".join(f'<li><div data-entity-urn="urn:li:jobPosting:{i}">{title}'
                   f'<span class="job-search-card__location">{location}</span></div></li>' for i in ids)


def provider(get, session=None):
    return LinkedInProvider(session_factory=lambda: session or FakeSession(), http_get=get, sleep=lambda s: None)


def search_cfg(cfg, *places, titles=("Backend Engineer",)):
    cfg["search"].update(titles=list(titles), locations=[{"name": p} for p in places])
    return cfg["search"]


def test_search_uses_public_listing_and_details_use_mcp(cfg):
    fs, urls = FakeSession(), []

    def get(u):
        urls.append(u)
        return listing([111, 222])

    p = provider(get, fs)
    jobs = p.search(search_cfg(cfg, "Germany"))
    assert [j.id for j in jobs] == ["111", "222"] and jobs[0].location == "Berlin, Germany"
    assert jobs[0].url == "https://www.linkedin.com/jobs/view/111/"
    assert "location=Germany" in urls[0] and "f_TPR=r259200" in urls[0]
    assert fs.calls == [] and p.channel.used == ["public"] and p.notes == []
    p.details(jobs[0])
    assert [t for t, _ in fs.calls] == ["get_job_details"]
    p.close()
    assert fs.calls[-1][0] == "close_session"


def test_search_works_without_the_mcp_server(cfg):
    def broken():
        raise AssertionError("search must not start the signed-in server")

    p = LinkedInProvider(session_factory=broken, http_get=lambda u: listing([5]), sleep=lambda s: None)
    assert [j.id for j in p.search(search_cfg(cfg, "Germany"))] == ["5"]


def test_remote_location_marks_jobs_remote_without_warning(cfg):
    p = provider(lambda u: listing([7], "Austin, TX"))
    assert p.search(search_cfg(cfg, "Remote"))[0].work_mode == "remote" and p.notes == []


def test_unknown_place_is_reported(cfg):
    p = provider(lambda u: listing([8], "Boise, ID"))
    p.search(search_cfg(cfg, "Nowhereland"))
    assert len(p.notes) == 1 and "Nowhereland" in p.notes[0]


def test_one_failed_search_does_not_stop_the_rest(cfg):
    def get(u):
        if "location=Qatar" in u:
            raise OSError("boom")
        return listing([9])

    p = provider(get)
    assert [j.id for j in p.search(search_cfg(cfg, "Qatar", "Germany"))] == ["9"]
    assert any("Qatar" in n and "boom" in n for n in p.notes)


def test_three_failures_in_a_row_stop_and_raise(cfg):
    urls = []

    def get(u):
        urls.append(u)
        raise OSError("blocked")

    with pytest.raises(RuntimeError, match="blocked"):
        provider(get).search(search_cfg(cfg, "A1land", "B1land", "C1land", "D1land", "E1land"))
    assert len(urls) == 3


def test_connect_uses_tool(cfg):
    fs = FakeSession()
    p = LinkedInProvider(session_factory=lambda: fs)
    assert p.connect("jane-doe", "hi") is True
    assert fs.calls[-1] == ("connect_with_person", {"linkedin_username": "jane-doe", "note": "hi"})


def test_circuit_breaker_opens():
    b = CircuitBreaker(3)
    b.fail()
    b.fail()
    with pytest.raises(CircuitOpen):
        b.fail()
    b2 = CircuitBreaker(3)
    b2.fail()
    b2.ok()
    b2.fail()
