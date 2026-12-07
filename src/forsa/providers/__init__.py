# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Job sources. Every built-in source registers itself on import; `load_builtins()` imports them all."""

from __future__ import annotations

import importlib

BUILTINS = ("demo", "rss", "linkedin", "remotive", "arbeitnow", "remoteok", "himalayas", "jobicy", "hn",
            "greenhouse", "lever", "ashby", "adzuna", "apify")


def load_builtins() -> None:
    for name in BUILTINS:
        importlib.import_module(f"{__name__}.{name}")
