# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""HTTP DTO：保持 PascalCase 与 snake_case 输入兼容。

HTTP DTO supporting both PascalCase and snake_case inputs.
"""
from app.domain import chat_commands
from app.server.request.base import ApiRequest
from pydantic import Field, model_validator
from typing import Annotated, Literal
from app.domain.entities import DeliveryOptions


class ChatRequest(ApiRequest, chat_commands.ChatRequest):
    pass


class StreamResume(ApiRequest, chat_commands.StreamResume):
    pass


class SessionCreate(ApiRequest, chat_commands.SessionCreate):
    pass


class SessionUpdate(ApiRequest):
    name: str | None = Field(default=None, min_length=1, max_length=120, description="对话名称，最多 120 字符")
    pinned: bool | None = Field(default=None, description="是否置顶")

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set or any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("至少提供一个非空的 Name 或 Pinned")
        if self.name is not None:
            self.name = self.name.strip()
            if not self.name:
                raise ValueError("对话名称不能为空")
        return self


class ChatAction(ApiRequest, chat_commands.ChatAction):
    pass


class ModelPreferences(ApiRequest):
    model: str = Field(min_length=1, max_length=200)
    model_overrides: dict[Literal["image", "video", "speech"], Annotated[str, Field(min_length=1, max_length=200)]] = Field(
        default_factory=dict)
    resolution: str | None = Field(default=None, min_length=1, max_length=40)
    voice_id: str | None = Field(default=None, max_length=100)
    delivery: DeliveryOptions | None = None


class ProjectSwitch(ApiRequest):
    project_id: str = Field(min_length=1, max_length=200)
