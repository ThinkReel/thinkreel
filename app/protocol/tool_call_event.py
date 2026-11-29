# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from typing import Optional, Literal

from pydantic import Field

from app.protocol.base_event import BaseEvent


class ToolCallStartEvent(BaseEvent):
    """工具调用开始事件类，继承自BaseEvent
    {
      "type": "TOOL_CALL_START",
      "timestamp": 1703123456789,
      "toolCallId": "tool_abc123",
      "toolCallName": "web_search",
      "parentMessageId": "msg_def456",
      "external": {}
    }

    Tool-call start event extending BaseEvent; toolCallId identifies the call, toolCallName names
    the tool and parentMessageId links the message.
    """
    type: Literal['TOOL_CALL_START'] = Field(
        default='TOOL_CALL_START',
        description="事件类型，固定为 'TOOL_CALL_START'"
    )
    toolCallId: str = Field(description="工具调用的唯一标识符")
    toolCallName: str = Field(description="工具调用的名称")
    parentMessageId: Optional[str] = Field(default=None, description="可选的父消息ID")


class ToolCallArgsEvent(BaseEvent):
    """工具调用参数事件类，继承自BaseEvent
    {
      "type": "TOOL_CALL_ARGS",
      "timestamp": 1703123456790,
      "toolCallId": "tool_abc123",
      "toolCallName": "web_search",
      "parentMessageId": "msg_def456",
      "delta": "{"query": ",
      "external": { }
    }

    Tool-call arguments event extending BaseEvent; delta carries streamed argument fragments.
    """
    type: Literal['TOOL_CALL_ARGS'] = Field(
        default='TOOL_CALL_ARGS',
        description="事件类型，固定为 'TOOL_CALL_ARGS'"
    )
    toolCallId: str = Field(description="工具调用的唯一标识符")
    toolCallName: str = Field(description="工具调用的名称")
    parentMessageId: Optional[str] = Field(default=None, description="可选的父消息ID")
    delta: str = Field(description="新增的参数内容片段（需要拼接）")


class ToolCallResultEvent(BaseEvent):
    """工具调用结果事件类，继承自BaseEvent
    {
      "type": "TOOL_CALL_RESULT",
      "timestamp": 1703123456890,
      "toolCallId": "tool_abc123",
      "toolCallName": "web_search",
      "parentMessageId": "msg_def456",
      "delta": "{"results": [{"title": "AI技术最新进展", "url": "https://example.com"}]}",
      "toolCallStatus": "Success",
      "external": {}
    }

    Tool-call result event extending BaseEvent; delta carries results and toolCallStatus reports the
    outcome.
    """
    type: Literal['TOOL_CALL_RESULT'] = Field(
        default='TOOL_CALL_RESULT',
        description="事件类型，固定为 'TOOL_CALL_RESULT'"
    )
    toolCallId: str = Field(description="工具调用的唯一标识符")
    toolCallName: str = Field(description="工具调用的名称")
    parentMessageId: Optional[str] = Field(default=None, description="可选的父消息ID")
    delta: str = Field(description="新增的结果内容片段（需要拼接）")
    toolCallStatus: Literal["Processing", "Success", "Error"] = Field(
        description="工具调用状态: 'Processing'-处理中, 'Success'-成功, 'Error'-错误"
    )


class ToolCallEndEvent(BaseEvent):
    """工具调用结束事件类，继承自BaseEvent
    {
      "type": "TOOL_CALL_END",
      "timestamp": 1703123456990,
      "toolCallId": "tool_abc123",
      "toolCallName": "web_search",
      "parentMessageId": "msg_def456",
      "external": {}
    }

    Tool-call end event extending BaseEvent; see the example payload above.
    """
    type: Literal['TOOL_CALL_END'] = Field(
        default='TOOL_CALL_END',
        description="事件类型，固定为 'TOOL_CALL_END'"
    )
    toolCallId: str = Field(description="工具调用的唯一标识符")
    toolCallName: str = Field(description="工具调用的名称")
    parentMessageId: Optional[str] = Field(default=None, description="可选的父消息ID")
