# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Tailored CV per job: requirements -> gap analysis -> tailored CV (DOCX + PDF) -> factuality check -> version.

Truth first: the tailored CV only reorders, selects and mirrors equivalent terms from master_cv.json. Every line is
checked against the master CV; one line that cannot be traced fails the whole generation."""

from .core import FactualityError, TailorError, tailor_job  # noqa: F401
