# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from typing import Optional, Literal

from pydantic import Field

from app.protocol.base_event import BaseEvent, MessageRoleEnum


class TextMessageStartEvent(BaseEvent):
    """文本消息开始事件类，继承自BaseEvent
    {
      "type": "TEXT_MESSAGE_START",
      "timestamp": 1703123456789,
      "messageId": "msg_abc123",
      "role": "assistant",
      "name": "AI Assistant",
      "description": "AI助手的回复",
      "external": {
        "isThinking": false
      }
    }

    Text-message start event extending BaseEvent; external.isThinking indicates whether the
    assistant is thinking.
    """
    type: Literal['TEXT_MESSAGE_START'] = Field(default='TEXT_MESSAGE_START',
                                                description="事件类型，固定为 'TEXT_MESSAGE_START'")
    messageId: str = Field(description="消息的唯一标识符")
    role: Literal["user", "assistant", "system"] = Field(
        default=MessageRoleEnum.ASSISTANT.value,
        description="消息角色，可以是 'user' 或 'assistant'")
    name: str = Field(description="消息名称")
    description: Optional[str] = Field(default=None, description="可选的消息描述")
    external: Optional[dict] = Field(default=None, description="可选的扩展字段")


class TextMessageContentEvent(BaseEvent):
    """文本消息内容事件类，继承自BaseEvent
    {
      "type": "TEXT_MESSAGE_CONTENT",
      "timestamp": 1703123456790,
      "messageId": "msg_abc123",
      "role": "assistant",
      "name": "AI Assistant",
      "description": "AI助手的回复",
      "delta": "你。",
      "external": {
        "isThinking": false
      }
    }

    Text-message content event extending BaseEvent; delta carries streamed text and
    external.isThinking indicates thinking state.
    """
    type: Literal['TEXT_MESSAGE_CONTENT'] = Field(
        default='TEXT_MESSAGE_CONTENT',
        description="事件类型，固定为 'TEXT_MESSAGE_CONTENT'"
    )
    messageId: str = Field(description="消息的唯一标识符")
    role: Literal["user", "assistant"] = Field(
        default=MessageRoleEnum.ASSISTANT.value,
        description="消息角色，可以是 'user' 或 'assistant'"
    )
    name: str = Field(description="消息名称")
    description: Optional[str] = Field(default=None, description="可选的消息描述")
    delta: str = Field(description="新增的文本内容片段")


class TextMessageEndEvent(BaseEvent):
    """文本消息结束事件类，继承自BaseEvent
    {
      "type": "TEXT_MESSAGE_END",
      "timestamp": 1703123456890,
      "messageId": "msg_abc123",
      "role": "assistant",
      "name": "AI Assistant",
      "description": "AI助手的回复",
      "external": {
        "isThinking": false
      }
    }

    Text-message end event extending BaseEvent; external.isThinking indicates thinking state.
    """
    type: Literal['TEXT_MESSAGE_END'] = Field(
        default='TEXT_MESSAGE_END',
        description="事件类型，固定为 'TEXT_MESSAGE_END'"
    )
    messageId: str = Field(description="消息的唯一标识符")
    role: Literal["user", "assistant"] = Field(
        default=MessageRoleEnum.ASSISTANT.value,
        description="消息角色，可以是 'user' 或 'assistant'"
    )
    name: str = Field(description="消息名称")
    description: Optional[str] = Field(default=None, description="可选的消息描述")
