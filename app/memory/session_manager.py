# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""会话与消息实体用例；序号、正文及 outbox 在同一 SQL 事务追加。

Session and message entity use cases; append sequence numbers, content and outbox entries in one
SQL transaction.
"""
import hashlib
from app.domain import uid
from app.utils.time import now
from app.persistence.local_store import Conflict
from app.persistence.repository import Repository
from app.server.service.async_io import run_io


class SessionManager:
    def __init__(self, storage):
        self.repository = storage if isinstance(storage, Repository) else Repository(storage)

    @staticmethod
    def user_message_id(session_id, request_id):
        value = f"{session_id}:{request_id}"
        return hashlib.sha256(value.encode()).hexdigest() if len(value) > 64 else value

    @staticmethod
    def turn_message_id(turn):
        return turn["message_id"]

    async def get_message_turn(self, session_id, message_id):
        await self.get_session(session_id)
        turns = await self.repository.query("chat_turns", filters={
            "session_id": session_id, "message_id": message_id}, limit=1)
        if not turns:
            raise KeyError(message_id)
        return turns[0]

    async def create_session(self, user_id="local", name="新对话", model_code="auto"):
        session = dict(id=uid(), user_id=user_id, name=name, model_code=model_code,
                       project_id=None, next_message_index=0, created_at=now(), updated_at=now(), revision=0)
        await self.repository.commit([("sessions", session, None)])
        return session

    async def get_session(self, session_id):
        return await self.repository.get("sessions", session_id)

    async def update_session(self, session_id, *, require_idle=False, **changes):
        def save():
            metadata = self.repository.metadata
            with metadata.connect() as db:
                session = metadata.get("sessions", session_id, db=db, lock=True)
                if require_idle and metadata.query("chat_turns", filters={
                        "session_id": session_id, "status": "running"}, limit=1, db=db):
                    raise Conflict("该对话正在响应，请等待回答完成后再切换项目")
                for project_id in {session.get("project_id"), changes.get("project_id")} - {None}:
                    self._link_project(metadata, db, session_id, project_id)
                revision = session["revision"]
                session.update(changes, updated_at=now(), revision=revision + 1)
                metadata.write(db, "sessions", session, revision)
                return session
        return await run_io(save)

    @staticmethod
    def _link_project(metadata, db, session_id, project_id):
        metadata.get("projects", project_id, db=db)
        link_id = hashlib.sha256(f"{session_id}:{project_id}".encode()).hexdigest()
        try:
            metadata.get("session_projects", link_id, db=db)
        except KeyError:
            metadata.write(db, "session_projects", {
                "id": link_id, "session_id": session_id, "project_id": project_id,
                "created_at": now(), "revision": 0}, None)

    async def remember_projects(self, session_id, project_ids):
        def save():
            metadata = self.repository.metadata
            with metadata.connect() as db:
                metadata.get("sessions", session_id, db=db, lock=True)
                for project_id in project_ids:
                    try:
                        self._link_project(metadata, db, session_id, project_id)
                    except KeyError:
                        pass  # 已删除项目不从历史恢复。
        await run_io(save)

    async def project_links(self, session_id):
        await self.get_session(session_id)
        return await self.repository.query("session_projects", filters={"session_id": session_id},
                                           order_by=[("created_at", "asc"), ("id", "asc")])

    async def list_sessions(self, user_id="local", *, limit=None, cursor=None):
        return await self.repository.query("sessions", filters={"user_id": user_id}, limit=limit,
                                           order_by=[("updated_at", "desc"), ("id", "desc")], cursor=cursor)

    async def get_session_messages(self, session_id, *, after_index=None, limit=None):
        await self.get_session(session_id)
        return await self.repository.query("messages", filters={"session_id": session_id},
                                           order_by=[("message_index", "asc")],
                                           after_index=after_index, limit=limit)

    async def add_session_message(self, session_id, role, content, message_id=None, **metadata):
        """单事务写入正文和元数据；消息 ID 保证重试不重复追加。

        Write content and metadata in one transaction; message IDs prevent duplicate appends on retry.
        """
        # 与原 message_id VARCHAR(64) 一致。
        # Match the original message_id VARCHAR(64).
        message_id = message_id or uid()
        if len(message_id) > 64:
            message_id = hashlib.sha256(message_id.encode()).hexdigest()
        if set(metadata) & {"id", "message_id", "session_id", "role", "message_index", "revision",
                            "created_at", "user_id", "content"}:
            raise ValueError("消息扩展字段不能覆盖身份或序号")
        return await self.repository.append_message(session_id, message_id, role, content, metadata)

    async def begin_turn(self, session_id, request_id, request, message_id=None):
        requested_message_id = message_id
        id = f"{session_id}:{request_id}"
        try:
            existing = await self.repository.get("chat_turns", id)
        except KeyError:
            existing = None
        if existing:
            if existing["request"] != request:
                raise Conflict("同一请求 ID 不可用于不同消息")
            if message_id and message_id != self.turn_message_id(existing):
                raise Conflict("同一请求 ID 不可更换 MessageId")
            return existing, False
        turn = dict(id=id, revision=0, session_id=session_id, request=request,
                    status="running", created_at=now(), event_count=0)
        if "message" in request:
            message_id = message_id or uid()
            # 消息正文与流映射不能复用另一条已存在消息的 ID。
            # Message content and stream mappings must not reuse another existing message's ID.
            try:
                await self.repository.get("messages", message_id)
            except KeyError:
                pass
            else:
                raise Conflict("MessageId 已被使用")
            turn.update(message_id=message_id, user_message_id=self.user_message_id(session_id, request_id))
            if message_id == turn["user_message_id"]:
                raise Conflict("回答 MessageId 不可与用户消息 ID 相同")
        session = await self.get_session(session_id)
        revision = session["revision"]
        session.update(revision=revision + 1, updated_at=now())
        # CAS 同时阻止跨进程重复回合注册。
        # CAS also prevents duplicate turn registration across processes.
        try:
            writes = [("sessions", session, revision), ("chat_turns", turn, None)]
            await self.repository.commit(writes)
        except Conflict:
            try:
                existing = await self.repository.get("chat_turns", id)
            except KeyError:
                raise Conflict("会话已被修改，请刷新后重试") from None
            if existing["request"] != request:
                raise Conflict("同一请求 ID 不可用于不同消息") from None
            if requested_message_id and requested_message_id != self.turn_message_id(existing):
                raise Conflict("同一请求 ID 不可更换 MessageId") from None
            return existing, False
        return turn, True

    async def finish_turn(self, turn, events, status):
        if events is not None:
            # 支持一次提交事件；现有前缀不能被覆盖。
            # Support single-submission events; never overwrite an existing prefix.
            saved = await self.read_events(turn)
            if events[:len(saved)] != saved:
                raise Conflict("不可改写已持久化的事件")
            for event in events[len(saved):]:
                await self.append_event(turn, event)
        revision = turn["revision"]
        updated = {**turn, "status": status, "revision": revision + 1}
        await self.repository.commit([("chat_turns", updated, revision)])
        turn.update(updated)

    @staticmethod
    def event_count(turn):
        return turn["event_count"]

    async def append_event(self, turn, event):
        index = turn["event_count"]
        revision = turn["revision"]
        updated = {**turn, "event_count": index + 1, "revision": revision + 1}
        if event.get("type") == "RUN_ERROR":
            updated["stream_error"] = event.get("message", "")
        await self.repository.commit([
            ("chat_events", dict(id=f"{turn['id']}:{index:012d}", revision=0, turn_id=turn["id"],
                                 event_index=index, type=event["type"], event=event), None),
            ("chat_turns", updated, revision)])
        turn.update(updated)

    async def read_events(self, turn, start=0, limit=None):
        count = self.event_count(turn)
        end = min(count, start + limit) if limit else count
        if start >= end:
            return []
        documents = await self.repository.query("chat_events", filters={"turn_id": turn["id"]},
            after_index=start - 1, before_index=end, index_field="event_index",
            order_by=[("event_index", "asc")], limit=end - start)
        return [document["event"] for document in documents]
