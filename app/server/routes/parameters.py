# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from typing import Annotated
from fastapi import Header, Path

ResourceId = Annotated[str, Path(min_length=1, max_length=200, description="会话、项目或任务的唯一 ID")]
AssetId = Annotated[str, Path(min_length=1, max_length=200, description="项目内素材 ID")]
EpisodeNumber = Annotated[int, Path(ge=1, le=100, description="分集编号，从 1 开始")]
ShotId = Annotated[str, Path(min_length=1, max_length=200, description="分集内镜头 ID")]
IdempotencyKey = Annotated[str, Header(min_length=1, max_length=150,
                                      description="同项目同键同请求返回原任务，1–150 字符")]
OptionalIdempotencyKey = Annotated[str | None, Header(min_length=1, max_length=150,
                                                      description="同键可复用原选稿任务")]
