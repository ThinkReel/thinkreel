# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Verdicts grounded in actual sampled images, separate from text preflight."""
from typing import Literal

from pydantic import Field

from app.domain.values import Schema


class VisualCheck(Schema):
    sample_id: str = Field(min_length=1, max_length=100)
    status: Literal["clear", "issue", "uncertain"]
    evidence: str = Field(min_length=1, max_length=500)
    fix: str = Field(default="", max_length=500)


class VisualReview(Schema):
    checks: list[VisualCheck] = Field(min_length=1, max_length=12)
