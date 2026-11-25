# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import logging
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from app.attachment.attachment_manager import AttachmentManager

logger = logging.getLogger(__name__)


class AttachmentMiddleware(AgentMiddleware):
    """拦截工具调用结果，并将过大的结果封装为附件的中间件。

    Middleware that intercepts tool call results and wraps oversized results as attachments.
    """

    def __init__(self, attachment_manager: AttachmentManager):
        super().__init__()
        self._attachment_manager = attachment_manager

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Any,
    ) -> ToolMessage | Command[Any]:
        result = await handler(request)

        if not isinstance(result, ToolMessage):
            return result

        content = result.content
        if not isinstance(content, str):
            content = str(content)

        decorated = self._attachment_manager.decorate_tool_result(content)

        if decorated == content:
            return result

        return ToolMessage(
            content=decorated,
            tool_call_id=result.tool_call_id,
            name=result.name,
        )
