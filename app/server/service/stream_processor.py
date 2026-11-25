# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""持久事件日志与独立订阅；重连只读取日志，不重新启动生产者。

Persistent event logs and independent subscriptions; reconnection reads logs without restarting
producers.
"""
import asyncio
import json
from dataclasses import dataclass
from app.utils.chat_messages import current_chat_event
from app.utils.public_errors import public_event


@dataclass(frozen=True)
class StreamSubscription:
    task_id: str
    from_index: int = 0


class StreamProcessor:
    def __init__(self, sessions):
        self.sessions = sessions
        self.repository = sessions.repository
        self.changed = {}

    async def append(self, turn, event):
        # 先提交再对外发送，客户端看到的游标一定能从持久层恢复。
        # Commit before emitting events so every client-visible cursor is recoverable from persistence.
        event = {**event, "eventIndex": self.sessions.event_count(turn),
                 "messageId": self.sessions.turn_message_id(turn)}
        await self.sessions.append_event(turn, event)
        self.changed.setdefault(turn["id"], asyncio.Event()).set()
        return event

    async def finish(self, turn, status):
        await self.sessions.finish_turn(turn, None, status)
        notification = self.changed.pop(turn["id"], None)
        if notification:
            notification.set()

    async def get_stream_results(self, task_id, from_index=0, limit=None):
        turn = await self.repository.get("chat_turns", task_id)
        if from_index < 0 or from_index > self.sessions.event_count(turn):
            raise ValueError("事件游标超出已保存范围")
        return {"task_id": task_id, "status": turn["status"],
                "events": [{**public_event(current_chat_event(event)), "eventIndex": index,
                            "messageId": self.sessions.turn_message_id(turn)} for index, event
                           in enumerate(await self.sessions.read_events(turn, from_index, limit), start=from_index)],
                "next_index": self.sessions.event_count(turn)}

    async def get_task_status(self, task_id):
        turn = await self.repository.get("chat_turns", task_id)
        return {"task_id": task_id, "status": turn["status"],
                "total_results": self.sessions.event_count(turn), "next_index": self.sessions.event_count(turn)}

    async def resume_stream_task(self, task_id, from_index=0):
        result = await self.get_task_status(task_id)
        if not 0 <= from_index <= result["next_index"]:
            raise ValueError("事件游标超出已保存范围")
        return StreamSubscription(task_id, from_index)

    async def stream(self, subscription):
        cursor = subscription.from_index
        notification = self.changed.setdefault(subscription.task_id, asyncio.Event())
        idle = 0
        result = None
        try:
            while True:
                notification.clear()
                try:
                    result = await self.get_stream_results(subscription.task_id, cursor, limit=128)
                except KeyError:
                    # 已结束的对话可在订阅最后一次读取前被删除。
                    # Completed conversations may be deleted before a subscription's final read.
                    self.changed.pop(subscription.task_id, None)
                    return
                for event in result["events"]:
                    # id 是下一条事件的索引，适合直接作为 FromIndex / Last-Event-ID。
                    # id is the next event index and can be used directly as FromIndex / Last-Event-ID.
                    yield ("data: " + json.dumps(event, ensure_ascii=False)
                           + f"\nid: {cursor + 1}\n\n")
                    cursor += 1
                    idle = 0
                if cursor < result["next_index"]:
                    continue
                if result["status"] != "running":
                    return
                try:
                    # 本进程立即唤醒；周期性读取也支持另一个进程的生产者。
                    # Wake local subscribers immediately; periodic reads also support producers in another process.
                    await asyncio.wait_for(notification.wait(), timeout=1)
                except TimeoutError:
                    idle += 1
                    if idle >= 15:
                        yield ": heartbeat\n\n"
                        idle = 0
        finally:
            # 不移除运行中通知对象，其他订阅可能还在等待。
            # Keep notification objects for running turns because other subscriptions may still be waiting.
            if result and result["status"] != "running":
                self.changed.pop(subscription.task_id, None)
