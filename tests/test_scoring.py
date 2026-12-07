# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
from forsa.models import Job
from forsa.scoring import required_years, score_job


def J(**kw):
    base = dict(id="x", source="t", title="Backend Engineer", company="Acme", location="Berlin, Germany",
                description="Python and PostgreSQL. 3 years of experience.", work_mode="hybrid")
    return Job(**{**base, **kw})


def test_good_job_is_best(cfg):
    assert score_job(J(), cfg).tier == "best"


def test_excluded_company_zero(cfg):
    j = score_job(J(company="Example Staffing Ltd"), cfg)
    assert j.score == 0 and "excluded company" in j.why


def test_excluded_keyword_zero(cfg):
    assert score_job(J(description="unpaid trial. python"), cfg).score == 0


def test_too_senior_penalty(cfg):
    low = score_job(J(description="Python. 15+ years of experience."), cfg).score
    ok = score_job(J(description="Python. 3 years of experience."), cfg).score
    assert low < ok


def test_unwanted_work_mode_penalised(cfg):
    assert score_job(J(work_mode="onsite"), cfg).score < score_job(J(work_mode="hybrid"), cfg).score


def test_remote_bonus(cfg):
    a = score_job(J(location="Remote", work_mode="remote"), cfg)
    assert "remote" in a.extra["breakdown"]["location"]["reason"]


def test_thresholds_come_from_config(cfg):
    cfg["scoring"]["thresholds"] = {"best": 100, "stretch": 100, "apply_min": 100}
    assert score_job(J(), cfg).tier == "skip"


def test_works_for_any_stack(cfg):
    cfg["search"]["titles"] = ["Nurse"]
    cfg["scoring"]["skills"] = {"icu": 10}
    j = score_job(J(title="ICU Nurse", description="ICU ward. 2 years of experience.", location="Berlin, Germany"), cfg)
    assert j.tier in ("best", "stretch") and "icu" in j.extra["skills_have"]


def test_required_years():
    assert required_years("5+ years of experience") == 5
    assert required_years("no numbers here") is None


def test_breakdown_adds_up_to_score(cfg):
    j = score_job(J(), cfg)
    b = j.extra["breakdown"]
    assert set(b) == {"title", "skills", "seniority", "location", "recency", "language"}
    assert abs(sum(x["points"] for x in b.values()) - j.score) <= 1
    assert sum(x["max"] for x in b.values()) == 100


def test_missing_skills_are_listed(cfg):
    j = score_job(J(description="Python, Kafka and Kubernetes. 3 years."), cfg)
    assert "kafka" in j.extra["skills_missing"] and "python" in j.extra["skills_have"]


def test_language_requirement_caps_score(cfg, profile):
    ok = score_job(J(), cfg, profile)
    de = score_job(J(description="Python and PostgreSQL. Fluent German required. 3 years."), cfg, profile)
    assert de.score <= 40 < ok.score
    assert "German" in de.extra["breakdown"]["language"]["reason"]


def test_language_spoken_is_fine(cfg, profile):
    profile.fields["languages"] = "English, German"
    de = score_job(J(description="Python and PostgreSQL. Fluent German required. 3 years."), cfg, profile)
    assert de.extra["breakdown"]["language"]["points"] == 5


def test_recency(cfg):
    import datetime as dt
    today = dt.date.today().isoformat()
    old = score_job(J(posted_at="2020-01-01"), cfg).score
    new = score_job(J(posted_at=today), cfg).score
    assert new > old


def test_custom_weights(cfg):
    cfg["scoring"]["weights"] = {"title": 0, "skills": 100, "seniority": 0, "location": 0, "recency": 0, "language": 0}
    j = score_job(J(title="Gardener"), cfg)
    assert j.extra["breakdown"]["skills"]["max"] == 100 and j.score == 100


def test_senior_title_capped_for_mid_level(cfg, profile):
    j = score_job(J(title="Principal Backend Engineer"), cfg, profile)
    assert j.extra["breakdown"]["seniority"]["points"] < 15
