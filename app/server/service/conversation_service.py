# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""会话窗口恢复视图：历史消息与事件日志快照配套返回，不触发生产者。

Session-window recovery view returns matching history and event-log snapshots without starting
producers.
"""
from app.server.service.conversation_activity import fold_legacy_actions
from app.utils.chat_messages import current_chat_text
from app.persistence.errors import Conflict
from app.server.service.async_io import run_io
from app.server.service.content_service import search_references
from app.utils.time import now
from app.utils.public_errors import public_error, public_payload


class ConversationService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def update(self, session_id, **changes):
        if not changes or changes.keys() - {"name", "pinned"}:
            raise ValueError("只支持修改对话名称和置顶状态")
        if "name" in changes:
            name = changes["name"]
            if not isinstance(name, str) or not name.strip() or len(name) > 120:
                raise ValueError("对话名称必须为 1 到 120 字符")
            changes["name"] = name.strip()
        if "pinned" in changes and not isinstance(changes["pinned"], bool):
            raise ValueError("置顶状态必须为布尔值")
        def save():
            metadata = self.sessions.repository.metadata
            with metadata.connect() as db:
                session = metadata.get("sessions", session_id, db=db, lock=True)
                self._check_turns(metadata, db, session_id)
                revision = session["revision"]
                session.update(changes, revision=revision + 1)
                # 置顶不改变最近交流时间；重命名即时刷新名称。
                # Pinning does not change the last conversation time; renaming refreshes the name immediately.
                if "name" in changes:
                    session["updated_at"] = now()
                metadata.write(db, "sessions", session, revision)
                return session
        return await run_io(save)

    @staticmethod
    def _check_turns(metadata, db, session_id):
        turns = metadata.query("chat_turns", filters={"session_id": session_id}, db=db)
        if any(turn["status"] == "running" for turn in turns):
            raise Conflict("该对话正在响应，请等待回答完成后再操作")
        return turns

    async def ensure_deletable(self, session_id):
        def check():
            metadata = self.sessions.repository.metadata
            with metadata.connect() as db:
                metadata.get("sessions", session_id, db=db, lock=True)
                self._check_turns(metadata, db, session_id)
        await run_io(check)

    async def delete(self, session_id):
        """事务清理会话历史；制作项目、文件及用户偏好独立保留。

        Clean session history transactionally; retain production projects, files and user preferences
        separately.
        """
        repository = self.sessions.repository
        metadata = repository.metadata

        def remove():
            with metadata.connect() as db:
                session = metadata.get("sessions", session_id, db=db, lock=True)
                turns = self._check_turns(metadata, db, session_id)
                for turn in turns:
                    for event in metadata.query("chat_events", filters={"turn_id": turn["id"]}, db=db):
                        metadata.delete(db, "chat_events", event["id"], event["revision"])
                    metadata.delete(db, "chat_turns", turn["id"], turn["revision"])
                for collection in ("messages", "chat_usage"):
                    for item in metadata.query(collection, filters={"session_id": session_id}, db=db):
                        metadata.delete(db, collection, item["id"], item["revision"])
                        if collection == "messages" and repository.content:
                            metadata.write(db, "index_outbox", repository.outbox.prepare_delete(
                                collection, item["id"], item["revision"] + 1, search_references(item)))
                metadata.delete(db, "sessions", session_id, session["revision"])
        await run_io(remove)

    async def view(self, session_id):
        # 先读历史，再读回合。运行中回答始终由同一日志快照构造文本与游标。
        # Read history before turns; construct active responses and cursors from the same event-log
        # snapshot.
        messages = await self.sessions.get_session_messages(session_id)
        all_turns = await self.sessions.repository.query("chat_turns", prefix=session_id + ":")
        turns = sorted([turn for turn in all_turns
                        if turn["session_id"] == session_id and "message" in turn["request"]],
                       key=lambda turn: turn["created_at"])
        chat_user_ids = {turn.get("user_message_id") or self.sessions.user_message_id(
            session_id, turn["request"]["request_id"]) for turn in turns}
        messages, activity = fold_legacy_actions(messages, chat_user_ids)
        by_id = {message["id"]: message for message in messages}
        for turn in all_turns:
            if turn["session_id"] == session_id and "action" in turn["request"] and turn["event_count"]:
                for event in await self.sessions.read_events(turn):
                    if event["type"] == "PRODUCTION_ACTION":
                        activity.append({**event, "id": turn["id"], "status": turn["status"]})
        active = []
        for turn in turns:
            message_id = self.sessions.turn_message_id(turn)
            request = turn["request"]
            user_id = turn.get("user_message_id") or self.sessions.user_message_id(
                session_id, request["request_id"])
            if user_id not in by_id:
                by_id[user_id] = dict(id=user_id, message_id=user_id, session_id=session_id,
                    role="user", created_at=turn["created_at"], content={"user_input": request["message"]},
                    attachments=[{"filename": filename} for filename in request.get("attachments", [])])
            existing = by_id.get(message_id)
            events = await self.sessions.read_events(turn) if turn["status"] == "running" or not existing else []
            text = "".join(event.get("delta", "") for event in events
                           if event["type"] == "TEXT_MESSAGE_CONTENT")
            errors = [public_error(event.get("message", "")) for event in events if event["type"] == "RUN_ERROR"]
            if turn["status"] == "running" or not existing:
                by_id[message_id] = {**(existing or {}), "id": message_id, "message_id": message_id,
                    "session_id": session_id, "role": "assistant",
                    "created_at": (existing or {}).get("created_at", turn["created_at"]),
                    "content": {"response_content": text if turn["status"] == "interrupted" and text
                                else errors[-1] if errors else text}}
            by_id[message_id].update(stream_status=turn["status"], next_index=self.sessions.event_count(turn),
                                     request_id=request["request_id"],
                                     stream_error=errors[-1] if errors else turn.get("stream_error"))
            if turn["status"] == "running":
                active.append(dict(message_id=message_id, user_message_id=user_id,
                    request_id=request["request_id"], status="running", next_index=self.sessions.event_count(turn)))
        # 虚拟回答紧随对应用户消息；已存在的历史顺序保持 message_index。
        # Place virtual replies immediately after their user messages; preserve existing history order
        # with message_index.
        pairs = {}
        for turn in turns:
            user_id = turn.get("user_message_id") or self.sessions.user_message_id(
                session_id, turn["request"]["request_id"])
            anchor = by_id[user_id]["created_at"]
            pairs[user_id] = (anchor, 0)
            pairs[self.sessions.turn_message_id(turn)] = (anchor, 1)
        ordered = sorted(by_id.values(), key=lambda message: pairs.get(
            message["id"], (message["created_at"], 0)))
        ordered = [{**message,
                    "content": {**message["content"],
                                "response_content": current_chat_text(message["content"]["response_content"])},
                    **({"stream_error": current_chat_text(message["stream_error"])}
                       if message.get("stream_error") else {})}
                   if message["role"] == "assistant" and "response_content" in message.get("content", {})
                   else message for message in ordered]
        return public_payload({"messages": ordered, "active_streams": active,
                               "activity": sorted(activity, key=lambda item: item["at"])})
