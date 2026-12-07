# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
import copy
import json
import os
from pathlib import Path

import pytest

from forsa import config as cfgmod
from forsa import profile as profmod
from forsa.store import Store

EX = Path(__file__).resolve().parent.parent / "src" / "forsa" / "examples"


@pytest.fixture
def cfg():
    return cfgmod.merge(copy.deepcopy(cfgmod.DEFAULTS), json.loads((EX / "config.example.json").read_text(encoding="utf-8")))


@pytest.fixture
def profile():
    return profmod.parse((EX / "profile.example.md").read_text(encoding="utf-8"))


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "t.sqlite")
    yield s
    s.close()


@pytest.fixture
def root(tmp_path, cfg):
    (tmp_path / "config.json").write_text((EX / "config.example.json").read_text(encoding="utf-8"))
    (tmp_path / "profile.md").write_text((EX / "profile.example.md").read_text(encoding="utf-8"))
    return tmp_path


@pytest.fixture(autouse=True)
def _isolated_environment():
    """Tests must never inherit or leak credentials: restore os.environ after every test and drop any secrets."""
    saved = dict(os.environ)
    for k in list(os.environ):
        if k.startswith("FORSA_") or k == "ANTHROPIC_API_KEY":
            del os.environ[k]
    yield
    os.environ.clear()
    os.environ.update(saved)


@pytest.fixture(autouse=True)
def _offline_dns(monkeypatch):
    """No test touches real DNS: every host resolves to a public address unless a test says otherwise."""
    from forsa.reach import web

    monkeypatch.setattr(web, "_resolve", lambda host: ["93.184.216.34"])
