# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""长期记忆：实体单表、用户隔离、SQL 分页和搜索结果批量恢复。

Long-term memory with a single entity table, user isolation, SQL pagination and batch
search-result restoration.
"""
import asyncio
import logging
import re

from app.domain import uid
from app.utils.time import now
from app.persistence.repository import Repository


class MemoryManager:
    def __init__(self, storage):
        self.repository = storage if isinstance(storage, Repository) else Repository(storage)

    async def store_memory(self, user_id, session_id, content, memory_type="preference", importance=0.5):
        id = uid()
        timestamp = now()
        await self.repository.commit([("memories", dict(
            id=id, revision=0, user_id=user_id, session_id=session_id, memory_type=memory_type,
            importance=importance, created_at=timestamp, updated_at=timestamp, content=content), None)])
        return id

    async def get_memory(self, memory_id):
        return await self.repository.get("memories", memory_id)

    async def get_memories_by_user(self, user_id, page=1, page_size=10, *, cursor=None):
        if page < 1 or not 1 <= page_size <= 1000:
            raise ValueError("记忆页码必须为正数，分页大小为 1–1000")
        return await self.repository.query(
            "memories", filters={"user_id": user_id}, limit=page_size,
            offset=(page - 1) * page_size if cursor is None else None, cursor=cursor,
            order_by=[("created_at", "desc"), ("id", "desc")])

    async def retrieve_memories(self, user_id, query="", limit=6):
        if not 1 <= limit <= 100:
            raise ValueError("记忆检索数量为 1–100")
        if self.repository.content and query:
            try:
                ids = await asyncio.to_thread(self.repository.content.search, user_id, query, limit)
                documents = await self.repository.get_many("memories", ids, user_id=user_id)
                results = [documents[id] for id in ids if id in documents]
                if results:
                    return results
            except Exception:
                logging.getLogger(__name__).warning("记忆索引检索失败，使用 SQL 最近记忆")
        # 无搜索服务时，在当前用户最近 1000 条中评分，不扫描其他用户。
        # Without search services, score only the current user's latest 1000 memories; never scan other
        # users.
        items = await self.get_memories_by_user(user_id, page_size=1000)
        tokens = set(re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]{1,2}", query.lower()))

        def score(item):
            return (sum(t in str(item["content"]).lower() for t in tokens),
                    item["importance"], item["created_at"])

        return sorted(items, key=score, reverse=True)[:limit]
