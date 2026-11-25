# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""将内部执行细节与用户可见的 ThinkReel 回复隔离。

Separate internal execution details from user-visible ThinkReel responses.
"""
import re
from app.utils.chat_messages import current_chat_text
from app.utils.public_errors import public_error


def public_text(text):
    return re.sub(r"\b(?:deepagents|langchain|langgraph)\b", "ThinkReel", current_chat_text(text), flags=re.IGNORECASE)


def error_message(error):
    from langgraph.errors import GraphRecursionError
    if isinstance(error, GraphRecursionError):
        return "本轮对话处理步骤已达到上限。请查看项目进度后发送新消息继续。"
    return public_error(error)
