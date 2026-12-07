# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""First-run setup shared by `forsa init` and the dashboard's onboarding screen.

CV in -> master_cv.json + a proposed config.json/profile.md the user confirms. Safety switches are always written
as off; only a person editing config.json can turn them on."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

from . import config as cfgmod
from .cv import builder, parser, reader

EXAMPLES = Path(__file__).parent / "examples"
FREE_DEFAULT = ["remotive", "arbeitnow", "himalayas", "jobicy"]


def master_path(root: Path) -> Path:
    return root / "master_cv.json"


def load_master(root: Path) -> dict | None:
    p = master_path(root)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def save_master(root: Path, cv: dict) -> Path:
    p = master_path(root)
    p.write_text(json.dumps(cv, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        p.chmod(0o600)
    except OSError:
        pass
    return p


def import_cv(root: Path, data: bytes, filename: str) -> dict:
    """Read + parse a CV, keep a private copy under data/cv/, write master_cv.json. Returns the suggestion."""
    text = reader.read_bytes(data, filename)
    cv = parser.parse(text)
    cv["source_file"] = Path(filename).name
    save_master(root, cv)
    keep = root / "data" / "cv"
    keep.mkdir(parents=True, exist_ok=True)
    (keep / f"base{Path(filename).suffix.lower() or '.txt'}").write_bytes(data)
    return builder.suggest(cv)


def example_config() -> dict:
    return json.loads((EXAMPLES / "config.example.json").read_text(encoding="utf-8"))


def build_config(suggestion: dict | None, sources: list[str] | None, overrides: dict | None = None) -> dict:
    cfg = example_config()
    if suggestion:
        builder.apply_config(cfg, suggestion["config"])
        cfg["search"]["excluded_companies"] = []
    if sources is not None:
        cfg["sources"]["enabled"] = list(dict.fromkeys(sources)) or ["demo"]
    for dotted, value in (overrides or {}).items():
        cur = cfg
        *path, last = dotted.split(".")
        for p in path:
            cur = cur.setdefault(p, {})
        cur[last] = value
    cfg["safety"].update(dry_run=True, auto_apply=False, auto_connect=False, send_emails=False)  # always safe
    full = cfgmod.merge(copy.deepcopy(cfgmod.DEFAULTS), copy.deepcopy(cfg))
    problems = cfgmod.validate(full)
    if problems:
        raise cfgmod.ConfigError("; ".join(problems))
    return cfg


def write_setup(root: Path, cfg: dict, profile_text: str) -> list[str]:
    written = []
    (root / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (root / "profile.md").write_text(profile_text, encoding="utf-8")
    written += ["config.json", "profile.md"]
    env_p = root / ".env"
    if not env_p.exists():
        shutil.copy(EXAMPLES / ".env.example", env_p)
        try:
            env_p.chmod(0o600)  # secrets: owner only (no effect on Windows)
        except OSError:
            pass
        written.append(".env")
    gi = root / ".gitignore"
    if not gi.exists():
        gi.write_text("# Forsa data folder: personal data, never commit it\n*\n", encoding="utf-8")
        written.append(".gitignore")
    return written


def example_profile() -> str:
    return (EXAMPLES / "profile.example.md").read_text(encoding="utf-8")


def is_set_up(root: Path) -> bool:
    """Both files exist: the folder is ready to use."""
    return (root / "config.json").is_file() and (root / "profile.md").is_file()


def has_any_setup(root: Path) -> bool:
    """Either file exists: setup must not overwrite it without --force."""
    return (root / "config.json").is_file() or (root / "profile.md").is_file()
