# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""不可变索引任务：SQL 租约、有界领取、指数退避，不修改业务修订。

Immutable index tasks with SQL leases, bounded claims and exponential backoff; do not change
business revisions.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import logging
import random
import time
import uuid

from sqlalchemy import bindparam, select

from app.persistence.database.schema import outbox
from app.utils.time import now

logger = logging.getLogger(__name__)


def later(seconds):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="microseconds")


class IndexOutbox:
    batch_size = 100
    lease_seconds = 60
    max_attempts = 12

    def __init__(self, metadata, content_service, search):
        self.metadata, self.content_service, self.search = metadata, content_service, search

    def prepare(self, collection, document, *, inline=False):
        revision = document.get("revision", 0)
        id = hashlib.sha256(f"{collection}:{document['id']}:{revision}".encode()).hexdigest()
        # 云端任务仅保留引用及短投影，任务本身不再创建一份 OpenSearch 正文。
        # Cloud tasks retain only references and short projections; tasks do not create another OpenSearch
        # content copy.
        envelope, records = ({"inline": document}, []) if inline or self.content_service.search else self.content_service.pack(document)
        return {"id": id, "revision": 0, "aggregate_type": collection, "aggregate_id": document["id"],
                "aggregate_revision": revision, "operation": "upsert", "payload": envelope,
                "status": "pending", "attempts": 0, "next_attempt_at": now(),
                "lease_token": None, "lease_until": None, "last_error": None,
                "created_at": now(), "completed_at": None}, records

    def prepare_delete(self, collection, id, revision, references):
        task, _ = self.prepare(collection, {"id": id, "revision": revision}, inline=True)
        task.update(operation="delete", payload={"inline": {"references": references}})
        return task

    def claim(self):
        with self.metadata.connect() as db:
            current = now()
            expired = db.execute(outbox.update().where(
                outbox.c.status == "leased", outbox.c.lease_until < current).values(
                    status="pending", lease_token=None, lease_until=None,
                    next_attempt_at=current, revision=outbox.c.revision + 1))
            del expired
            statement = select(outbox).where(outbox.c.status == "pending", outbox.c.next_attempt_at <= current
                                            ).order_by(outbox.c.next_attempt_at, outbox.c.id).limit(self.batch_size)
            if self.metadata.engine.dialect.name == "mysql":
                statement = statement.with_for_update(skip_locked=True)
            rows = list(db.execute(statement).mappings())
            claimed = []
            for row in rows:
                token = uuid.uuid4().hex
                updated = {**self.metadata.decode(row, outbox), "status": "leased", "lease_token": token,
                           "lease_until": later(self.lease_seconds), "revision": row["revision"] + 1}
                self.metadata.write(db, "index_outbox", updated, row["revision"])
                claimed.append(updated)
            return claimed

    def finish(self, item, error=None):
        self.finish_many([(item, error)])

    def finish_many(self, outcomes):
        succeeded, failed = [], []
        for item, error in outcomes:
            values = {"task_id": item["id"], "task_token": item["lease_token"]}
            if error is None:
                succeeded.append(values)
            else:
                attempts = item["attempts"] + 1
                failed.append({**values, "task_attempts": attempts,
                               "task_status": "failed" if attempts >= self.max_attempts else "pending",
                               "task_next": later(min(300, 2 ** attempts) + random.random()),
                               "task_error": type(error).__name__})
        if not succeeded and not failed:
            return
        with self.metadata.connect() as db:
            statement = outbox.update().where(outbox.c.outbox_id == bindparam("task_id"),
                                               outbox.c.lease_token == bindparam("task_token"))
            common = dict(lease_token=None, lease_until=None, revision=outbox.c.revision + 1)
            if succeeded:
                db.execute(statement.values(**common, status="completed", payload=None,
                                             completed_at=now(), last_error=None), succeeded)
            if failed:
                db.execute(statement.values(**common, status=bindparam("task_status"),
                                             attempts=bindparam("task_attempts"),
                                             next_attempt_at=bindparam("task_next"),
                                             last_error=bindparam("task_error")), failed)

    def release(self, item):
        self.release_many([item])

    def release_many(self, items):
        if not items:
            return
        with self.metadata.connect() as db:
            db.execute(outbox.update().where(outbox.c.outbox_id == bindparam("task_id"),
                                             outbox.c.lease_token == bindparam("task_token")).values(
                status="pending", lease_token=None, lease_until=None, next_attempt_at=now(),
                revision=outbox.c.revision + 1),
                [{"task_id": item["id"], "task_token": item["lease_token"]} for item in items])

    def flush(self):
        if not self.search:
            return 0
        started, processed = time.monotonic(), 0
        items = self.claim()
        for start in range(0, len(items), 20):
            group = items[start:start + 20]
            if time.monotonic() - started > 5:
                # 未发送任务立即释放，避免耗尽本轮网络预算。
                # Release unsent tasks immediately to avoid consuming the turn's network budget.
                self.release_many(items[start:])
                break
            live = []
            for item in group:
                if item["operation"] == "delete":
                    try:
                        # SQL 已提交删除，清理可幂等重放。
                        # SQL deletion is committed; cleanup can be replayed idempotently.
                        payload = self.content_service.unpack(item["payload"])
                        self.search.delete_projection(item["aggregate_type"], item["aggregate_id"],
                                                      item["aggregate_revision"] + 1)
                        for reference in payload["references"]:
                            self.search.delete_content(reference)
                        error = None
                    except Exception as exc:
                        error = exc
                    self.finish(item, error)
                    processed += 1
                else:
                    # 已删除实体的旧任务不需要恢复正文或重新建投影。
                    # Old tasks for deleted entities need not restore content or rebuild projections.
                    try:
                        self.metadata.get(item["aggregate_type"], item["aggregate_id"])
                    except KeyError:
                        self.finish(item)
                        processed += 1
                    else:
                        live.append(item)
            group = live
            if not group:
                continue
            try:
                payloads = self.content_service.unpack_many([item["payload"] for item in group])
                references = [payload["_content_payload"] for payload in payloads if "_content_payload" in payload]
                contents = iter(self.content_service.unpack_many(references))
                for index, payload in enumerate(payloads):
                    if "_content_payload" in payload:
                        payload = dict(payload)
                        payload.pop("_content_payload")
                        payload["content"] = next(contents)
                        payload.pop("payload", None)
                        payloads[index] = payload
                errors = self.search.bulk_versioned([
                    (item["aggregate_type"], payload, item["aggregate_revision"] + 1)
                    for item, payload in zip(group, payloads, strict=True)])
            except Exception as exc:
                errors = [exc] * len(group)
            outcomes = list(zip(group, errors, strict=True))
            self.finish_many(outcomes)
            for item, error in outcomes:
                processed += 1
                if error:
                    logger.warning("索引任务 %s 待重试：%s", item["id"], type(error).__name__)
        return processed

    def replay_failed(self):
        with self.metadata.connect() as db:
            return db.execute(outbox.update().where(outbox.c.status == "failed").values(
                status="pending", attempts=0, next_attempt_at=now(), last_error=None,
                revision=outbox.c.revision + 1)).rowcount

    def prune_completed(self, retention_seconds=7 * 86400):
        if retention_seconds < 86400:
            raise ValueError("完成记录至少保留一天")
        with self.metadata.connect() as db:
            return db.execute(outbox.delete().where(outbox.c.status == "completed",
                                                    outbox.c.completed_at < later(-retention_seconds))).rowcount

    def stats(self):
        from sqlalchemy import func
        with self.metadata.connect(write=False) as db:
            return [dict(row) for row in db.execute(select(
                outbox.c.status, func.count().label("count"), func.min(outbox.c.created_at).label("oldest")
            ).group_by(outbox.c.status)).mappings()]
