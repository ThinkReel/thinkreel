# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Grounded verification of disputed production blockers."""
from typing import Literal

from pydantic import Field

from app.domain.values import Schema


class QualityEvidence(Schema):
    shot_id: str
    field: Literal["visual", "camera", "start_state", "end_state", "continuity", "narration",
                   "speech_plan", "speech_beats", "subtitle_cues", "asset_ids", "duration", "sound", "beat"]
    quote: str = Field(min_length=1, max_length=600)


class QualityVerdict(Schema):
    issue_id: str
    status: Literal["confirmed", "dismissed", "uncertain"]
    reason: str = Field(min_length=1, max_length=800)
    evidence: list[QualityEvidence] = Field(min_length=1, max_length=8)


class QualityVerification(Schema):
    checks: list[QualityVerdict] = Field(default_factory=list, max_length=48)
