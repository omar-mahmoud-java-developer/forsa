# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Tailored CV per job: truthful reordering, factuality gate, DOCX/PDF export, ATS parse-back, versions."""

import io
import json
from pathlib import Path

import pytest

from forsa import cli, onboarding
from forsa.cv import parser
from forsa.models import Job
from forsa.store import Store
from forsa.tailor import FactualityError, TailorError, build, factuality, requirements, tailor_job
from forsa.tailor import export as ex

CV_TEXT = (Path(__file__).parent / "fixtures" / "cv" / "sample_cv.txt").read_text(encoding="utf-8")
JOB_DESC = """About the role
We are a fintech in Berlin looking for a Data Engineer.

Requirements
- 4+ years with Python and SQL
- Experience with Airflow and dbt
- Postgres and Snowflake
- Kubernetes in production

Nice to have
- Kafka or Spark streaming
- Terraform

Benefits
- Free lunch and Python books
"""


@pytest.fixture
def setup(tmp_path, cfg):
    onboarding.save_master(tmp_path, parser.parse(CV_TEXT))
    store = Store(tmp_path / "data" / "forsa.sqlite")
    store.upsert_job(Job("job-1", "demo", "Data Engineer", "Fintech GmbH", "Berlin, Germany",
                         "https://example.com/j/1", JOB_DESC).to_row())
    yield tmp_path, cfg, store
    store.close()


def test_requirements_split():
    req = requirements.extract(JOB_DESC, "Data Engineer", ["airflow", "dbt"])
    assert {"python", "sql", "airflow", "dbt", "postgresql", "snowflake", "kubernetes"} <= set(req["required"])
    assert {"kafka", "spark", "terraform"} <= set(req["preferred"])
    assert req["years"] == 4


def test_tailor_end_to_end(setup):
    root, cfg, store = setup
    r = tailor_job(root, cfg, store, "job-1")
    assert r["version"] == 1 and r["factuality"] == "pass"
    files = {k: root / v for k, v in r["files"].items()}
    assert files["pdf"].read_bytes()[:5] == b"%PDF-" and files["docx"].stat().st_size > 5000
    assert "kubernetes" in r["match"]["gaps"]  # a gap is reported ...
    assert "kubernetes" not in files["md"].read_text(encoding="utf-8").lower()  # ... and never added to the CV
    assert r["ats"]["ok"] and "airflow" in r["ats"]["keywords_found"]
    assert "Changes:" in files["diff"].read_text(encoding="utf-8")
    assert "DRAFT" in files["cover"].read_text(encoding="utf-8")
    assert store.cv_versions("job-1")[0]["version"] == 1
    assert tailor_job(root, cfg, store, "job-1")["version"] == 2  # versions are kept, never overwritten


def test_skills_asked_come_first_and_bullets_reordered(setup):
    root, cfg, store = setup
    master = onboarding.load_master(root)
    req = requirements.extract(JOB_DESC, "Data Engineer", master["skills"])
    cv, changes = build.build(master, req, JOB_DESC)
    assert cv["skills"].index("Python") < cv["skills"].index("Scala")
    norm = factuality._norm
    assert {norm(b) for j in cv["experience"] for b in j["bullets"]} <= {norm(b) for j in master["experience"] for b in j["bullets"]}
    assert any("Postgres views" in b for j in cv["experience"] for b in j["bullets"])  # the job's own spelling
    assert [j["company"] for j in cv["experience"]] == [j["company"] for j in master["experience"]]  # dates order kept
    assert cv["summary"].startswith("Data engineer with 5 years")
    assert factuality.check(cv, master) == []


def test_terms_are_mirrored_only_for_equivalents():
    new, ch = build.mirror_terms("Tuned Postgres queries", "We use PostgreSQL daily")
    assert new == "Tuned PostgreSQL queries" and ch
    same, ch2 = build.mirror_terms("Tuned MySQL queries", "We use PostgreSQL daily")
    assert same == "Tuned MySQL queries" and not ch2


@pytest.mark.parametrize("mutate,why", [
    (lambda cv: cv["experience"][0]["bullets"].append("Led a team of 12 engineers at Google."), "number"),
    (lambda cv: cv["experience"][0]["bullets"].append("Ran Kubernetes clusters in production."), "skill"),
    (lambda cv: cv["experience"][0].update(title="Head of Data"), "title"),
    (lambda cv: cv["skills"].append("Kubernetes"), "skill not listed"),
    (lambda cv: cv["education"][0].update(year="2015"), "degree"),
])
def test_factuality_catches_inventions(setup, mutate, why):
    root, _cfg, _store = setup
    master = onboarding.load_master(root)
    cv = json.loads(json.dumps({k: v for k, v in master.items() if k != "raw_text"}))
    mutate(cv)
    problems = factuality.check(cv, master)
    assert problems and any(why.split()[0] in (p["why"] + p["where"]) for p in problems)


def test_invented_claim_fails_generation_and_saves_nothing(setup, monkeypatch):
    root, cfg, store = setup
    real = build.build

    def lying(master, req, text, **kw):
        cv, ch = real(master, req, text, **kw)
        cv["experience"][0]["bullets"].insert(0, "Cut cloud costs by 90% with Kubernetes.")
        return cv, ch

    monkeypatch.setattr(build, "build", lying)
    with pytest.raises(FactualityError) as exc:
        tailor_job(root, cfg, store, "job-1")
    assert "90" in str(exc.value) or "kubernetes" in str(exc.value).lower()
    assert store.cv_versions("job-1") == [] and not (root / "output" / "cv").exists()


def test_no_master_cv_is_a_clear_error(tmp_path, cfg, store):
    with pytest.raises(TailorError, match="forsa cv import"):
        tailor_job(tmp_path, cfg, store, "x")


def test_docx_is_single_column_text(setup):
    from docx import Document

    root, _cfg, _store = setup
    cv = onboarding.load_master(root)
    d = Document(io.BytesIO(ex.to_docx(cv)))
    assert not d.tables and not d.inline_shapes
    text = "\n".join(p.text for p in d.paragraphs)
    assert "EXPERIENCE" in text and "Example Analytics" in text


def test_cli_tailor_and_exit_codes(setup, monkeypatch, capsys):
    root, _cfg, store = setup
    (root / "config.json").write_text(json.dumps(onboarding.example_config()))
    (root / "profile.md").write_text(onboarding.example_profile())
    monkeypatch.setenv("FORSA_HOME", str(root))
    assert cli.main(["tailor", "job-1"]) == 0
    assert "factuality pass" in capsys.readouterr().out
    assert cli.main(["tailor", "nope"]) == 1


def test_ad_without_requirements_is_not_a_perfect_match(setup):
    from forsa.tailor import match

    root, _cfg, _store = setup
    m = match.analyse(onboarding.load_master(root), requirements.extract("", "Gardener", []))
    assert m["match"] == 0 and m["no_requirements"]
