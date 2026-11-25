# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""DeepAgents 的模型连接参数；模型能力与价格由目录规格维护。

DeepAgents model connection parameters; catalog specifications maintain capabilities and prices.
"""
from typing import Optional
from pydantic import BaseModel, Field


class RuntimeModelConfig(BaseModel):
    """模型配置。

    model config
    """
    provider: str = Field(default="deepseek", description="模型提供商: bytedance/deepseek/anthropic/openai")
    name: str = Field(default="deepseek-flash", description="模型名称；直连当前对应 DeepSeek-V4.1-Flash-1017")
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None)
    model: Optional[str] = Field(default=None, description="模型")
    base_url: Optional[str] = Field(default=None, description="模型 API 地址")
    api_key: Optional[str] = Field(default=None, description="模型 API 密钥")
    thinking: Optional[str] = Field(default=None, description="是否开启模型深度思考")
    chunk_size: Optional[int] = Field(default=1024, description="chunk size")
