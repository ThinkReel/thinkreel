# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""兼容历史会话中已经移除的文本预算错误，不修改持久化消息。

Support removed text-budget errors in historical chats without modifying persisted messages.
"""

LEGACY_TEXT_BUDGET_ERROR = "本会话文本模型预算 10 元已用完，请新建会话或调整配置"


def current_chat_text(text):
    return str(text).replace(LEGACY_TEXT_BUDGET_ERROR, "这条消息未完成处理，请在当前会话继续。")


def current_chat_event(event):
    field = {"RUN_ERROR": "message", "TEXT_MESSAGE_CONTENT": "delta"}.get(event.get("type"))
    return {**event, field: current_chat_text(event[field])} if field and field in event else event
