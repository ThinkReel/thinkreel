# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""领域公共值与阶段标识。

Common domain values and stage identifiers.
"""
from enum import StrEnum
from uuid import uuid4
from pydantic import BaseModel, ConfigDict


def uid() -> str:
    return uuid4().hex


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Stage(StrEnum):
    AUTO = "auto"
    SCRIPT = "script"
    DISCOVER = "discover"
    REFERENCES = "references"
    VARIANTS = "variants"
    STORYBOARD = "storyboard"
    PROMPTS = "prompts"
    VIDEO = "video"
    VOICE = "voice"
    EDIT = "edit"
    OPTIMIZE = "optimize"
    POSTPROCESS = "postprocess"
