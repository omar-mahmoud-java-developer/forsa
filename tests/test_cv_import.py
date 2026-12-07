# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""CV import: TXT, PDF and DOCX (generated from a synthetic CV) -> master CV -> profile + search settings."""

import io
import json
from pathlib import Path

import pytest

from forsa import cli, onboarding
from forsa import config as cfgmod
from forsa import profile as profmod
from forsa.cv import builder, parser, reader

CV = (Path(__file__).parent / "fixtures" / "cv" / "sample_cv.txt").read_text(encoding="utf-8")


def make_pdf(text: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in text.splitlines():
        c.drawString(40, y, line.replace("•", "-"))
        y -= 14
    c.save()
    return buf.getvalue()


def make_docx(text: str) -> bytes:
    from docx import Document

    d = Document()
    for line in text.splitlines():
        if line.startswith("• "):
            d.add_paragraph(line[2:], style="List Bullet")
        else:
            d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_parse_sections():
    cv = parser.parse(CV)
    assert cv["contact"]["name"] == "Jane Example"
    assert cv["contact"]["email"] == "jane.example@example.com"
    assert cv["contact"]["location"] == "Lisbon, Portugal"
    assert cv["contact"]["linkedin"].endswith("jane-example-0000")
    assert [j["company"] for j in cv["experience"]] == ["Example Analytics", "Sample Retail Co"]
    assert cv["experience"][0]["title"] == "Data Engineer" and cv["experience"][0]["end"] == "Present"
    assert len(cv["experience"][0]["bullets"]) == 3
    assert "Airflow" in cv["skills"] and "S3" in cv["skills"]
    assert cv["skill_groups"]["Cloud"][:2] == ["AWS", "S3"]
    assert cv["projects"][0]["name"] == "Streaming Prices" and "Kafka" in cv["projects"][0]["tech"]
    assert cv["education"][0]["year"] == "2019"
    assert "Portuguese (native)" in cv["languages"]
    assert cv["certifications"] == ["AWS Certified Data Engineer – Associate"]


def test_years_merge_overlaps():
    cv = {"experience": [{"start": "Jan 2020", "end": "Dec 2021"}, {"start": "Jun 2021", "end": "Dec 2022"}]}
    assert parser.total_years(cv) == 3.0


@pytest.mark.parametrize("maker,name", [(make_pdf, "cv.pdf"), (make_docx, "cv.docx"), (str.encode, "cv.txt")])
def test_formats(maker, name):
    text = reader.read_bytes(maker(CV), name)
    cv = parser.parse(text)
    assert cv["contact"]["email"] == "jane.example@example.com"
    assert {j["company"] for j in cv["experience"]} == {"Example Analytics", "Sample Retail Co"}


def test_scanned_pdf_is_explained():
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    canvas.Canvas(buf).save()
    with pytest.raises(reader.CVReadError, match="scanned"):
        reader.read_bytes(buf.getvalue(), "scan.pdf")


def test_unsupported_format():
    with pytest.raises(reader.CVReadError, match="unsupported"):
        reader.read_bytes(b"\xd0\xcf\x11\xe0 old word file", "cv.doc")


def test_suggestion_uses_only_cv_facts():
    s = builder.suggest(parser.parse(CV))
    p = s["profile"]
    assert p["name"] == "Jane Example" and p["location"] == "Lisbon, Portugal"
    assert p["languages"] == "English, Portuguese, Spanish"
    assert float(p["years_experience"]) >= 6  # Jan 2020 - present
    assert "Data Engineer" in s["config"]["search"]["titles"]
    assert s["config"]["search"]["locations"][0] == {"name": "Lisbon, Portugal"}
    assert "airflow" in s["config"]["scoring"]["skills"]
    assert s["skills"]["airflow"] > 0 and s["skills"].get("scala", 0) == 0  # Scala is in no job
    md = builder.profile_md(s)
    prof = profmod.parse(md)
    assert prof.get("notice_period") == "" and prof.get("salary_expectation") == ""  # never guessed
    assert "scala" not in prof.skills


def test_init_from_cv(tmp_path, monkeypatch):
    monkeypatch.setenv("FORSA_HOME", str(tmp_path))
    cvf = tmp_path / "my.pdf"
    cvf.write_bytes(make_pdf(CV))
    assert cli.main(["init", "--yes", "--cv", str(cvf)]) == 0
    cfg = cfgmod.load(tmp_path / "config.json")
    assert cfg["safety"]["dry_run"] is True and cfg["safety"]["auto_apply"] is False
    assert cfg["sources"]["enabled"] == onboarding.FREE_DEFAULT
    assert "Data Engineer" in cfg["search"]["titles"]
    master = json.loads((tmp_path / "master_cv.json").read_text(encoding="utf-8"))
    assert master["contact"]["name"] == "Jane Example"
    assert (tmp_path / "data" / "cv" / "base.pdf").exists()
    assert (tmp_path / ".gitignore").read_text(encoding="utf-8").strip().endswith("*")


def test_init_with_bad_cv_still_sets_up(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FORSA_HOME", str(tmp_path))
    assert cli.main(["init", "--yes", "--offline", "--cv", str(tmp_path / "missing.pdf")]) == 0
    assert "Could not use the CV" in capsys.readouterr().out
    assert (tmp_path / "config.json").exists()
