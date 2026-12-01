# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Editing completed footage and requesting generated audio/caption drafts."""
from typing import Literal
from pydantic import Field, model_validator
from app.domain import Schema, Cue


class AudioTrack(Schema):
    file: str = Field(min_length=1, max_length=500)
    name: str = Field(default="", max_length=500)
    volume: float = Field(default=0.2, ge=0, le=2, allow_inf_nan=False)
    start: float = Field(default=0, ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    offset: float = Field(default=0, ge=0, allow_inf_nan=False)
    loop: bool = False
    fade: float = Field(default=0.3, ge=0, le=10, allow_inf_nan=False)

    @model_validator(mode="after")
    def window(self):
        if self.end <= self.start:
            raise ValueError("音轨结束时间必须晚于开始时间")
        return self


class EpisodeEdit(Schema):
    generation_job_id: str | None = Field(default=None, max_length=150)
    source_audio: Literal["existing", "original", "mute"] = "existing"
    source_volume: float = Field(default=1, ge=0, le=2, allow_inf_nan=False)
    tracks: list[AudioTrack] = Field(default_factory=list, max_length=16)
    subtitles: Literal["custom", "none"] = "custom"
    bilingual: bool = False
    cues: list[Cue] = Field(default_factory=list, max_length=2000)

    @model_validator(mode="after")
    def timeline(self):
        previous = 0
        for cue in self.cues:
            if cue.start < previous:
                raise ValueError("字幕须按时间排序，且不能重叠")
            previous = cue.end
        if self.subtitles == "custom" and self.bilingual:
            import re
            if any(not re.search(r"[\u3400-\u9fff]", c.text.partition("\n")[0])
                   or not re.search(r"[A-Za-z]", c.text.partition("\n")[2]) for c in self.cues):
                raise ValueError("双语字幕请第一行填写中文，第二行填写英文")
        return self


class EditGeneration(Schema):
    requirements: str = Field(min_length=1, max_length=4000)
    target: Literal["voice", "subtitles", "both"] = "both"
    text_model: str = Field(min_length=1, max_length=150)
    speech_model: str | None = Field(default=None, max_length=150)
    voice_id: str | None = Field(default=None, max_length=150)
    bilingual: bool = False

    @model_validator(mode="after")
    def selection(self):
        if not self.requirements.strip():
            raise ValueError("请填写生成要求")
        if self.target != "subtitles" and not self.speech_model:
            raise ValueError("请选择配音模型")
        return self


class EditSegment(Schema):
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    narration: str = Field(default="", max_length=2000)
    caption: str = Field(default="", max_length=2000)


class EditPlan(Schema):
    segments: list[EditSegment] = Field(min_length=1, max_length=16)
