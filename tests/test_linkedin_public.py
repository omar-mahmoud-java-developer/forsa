# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
import urllib.error
from urllib.parse import parse_qs, urlsplit

import pytest

from forsa.reach import linkedin_public as lp


def card(i, title="Backend Engineer", company="Acme", location="Berlin, Germany"):
    return (f'<li><div class="base-card" data-entity-urn="urn:li:jobPosting:{i}">'
            f'<h3 class="base-search-card__title">\n {title}\n </h3>'
            f'<h4 class="base-search-card__subtitle"><a href="#">{company}</a></h4>'
            f'<span class="job-search-card__location">\n {location}\n </span></div></li>')


def q(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


def limited(retry_after=None):
    headers = {"Retry-After": retry_after} if retry_after else {}
    return urllib.error.HTTPError("u", 429, "Too Many Requests", headers, None)


def test_url_sends_place_name_and_window():
    got = q(lp.search_url("java developer", "Saudi Arabia", 86400, 10))
    assert got == {"keywords": "java developer", "location": "Saudi Arabia", "f_TPR": "r86400", "start": "10"}


def test_url_geo_id_replaces_name():
    got = q(lp.search_url("x", "Egypt", 0, 0, geo_id="106155005"))
    assert got["geoId"] == "106155005" and "location" not in got and "f_TPR" not in got


def test_url_remote_is_a_filter_not_a_place():
    got = q(lp.search_url("x", "Remote", 0, 0))
    assert got["f_WT"] == "2" and got["location"] == "Worldwide"


def test_parse_cards_strips_markup_and_skips_broken():
    page = card(11, title="R&amp;D <b>Engineer</b>") + "<li>no id</li>" + card("abc")
    assert lp.parse_cards(page) == [{"id": "11", "title": "R&D Engineer", "company": "Acme", "location": "Berlin, Germany"}]


def test_search_pages_until_a_short_page():
    urls = []

    def get(u):
        urls.append(u)
        start = int(q(u)["start"])
        return "".join(card(start + n + 1) for n in range(10 if start == 0 else 3))

    waits = []
    assert len(lp.search("x", "Germany", 0, 5, get=get, sleep=waits.append)) == 13
    assert len(urls) == 2 and waits == [6, 6]


def test_search_waits_on_429_then_slows_down():
    answers = [limited("30"), "".join(card(n) for n in range(1, 11)), card(99)]
    waits = []

    def get(_u):
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    assert len(lp.search("x", "Germany", 0, 2, get=get, sleep=waits.append)) == 11
    assert waits == [6, 30, 12]


def test_search_gives_up_after_two_waits_and_caps_retry_after():
    waits = []

    def get(_u):
        raise limited("9999")

    with pytest.raises(urllib.error.HTTPError):
        lp.search("x", "Germany", 0, 1, get=get, sleep=waits.append)
    assert waits == [6, 300, 300]
