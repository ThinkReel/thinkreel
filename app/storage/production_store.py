# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""制作事务组合；分离项目组件、SQL 恢复状态与不可变搜索投影。

Production transaction composition separating project components, SQL recovery state and
immutable search projections.
"""
import json

from app.server.service.content_service import canonical, row_envelope
from app.server.service.project_storage_service import ProjectStorageService
from app.utils.time import now
from app.storage.database.schema import jobs, projects
from app.storage.index_outbox import later
from sqlalchemy import or_, select
import uuid

INDEXED = {"projects", "jobs", "artifacts", "production_notes"}


class ProductionStore:
    def __init__(self, repository):
        self.repository, self.metadata = repository, repository.metadata
        self.contents = repository.content_service
        self.projects = ProjectStorageService(self.metadata, self.contents)

    def get(self, collection, id):
        if collection == "projects":
            values = self.projects.load_many([id])
            if not values:
                raise KeyError(id)
            return values[0]
        return self.hydrate(collection, [self.metadata.get(collection, id)])[0]

    def hydrate(self, collection, rows):
        if collection == "production_notes":
            envelopes = [row_envelope(row, inline="content_text") for row in rows]
            for row, envelope in zip(rows, envelopes, strict=True):
                if "inline" in envelope and row["content_format"] == "json":
                    envelope["inline"] = json.loads(envelope["inline"])
            contents = self.contents.unpack_many(envelopes)
            return [{**{key: value for key, value in row.items()
                        if key not in {"content_text", "content_format", "blob_id", "content_id", "content_index"}},
                     "content": content}
                    for row, content in zip(rows, contents, strict=True)]
        if collection == "artifacts":
            contents = self.contents.unpack_many([row["payload"] for row in rows])
            return [{**{key: value for key, value in row.items() if key != "payload"}, "content": content}
                    for row, content in zip(rows, contents, strict=True)]
        return rows

    def list(self, collection):
        return self.query(collection)

    def project_summaries(self):
        return [{"id": row["id"], "title": row["title"], "episodes": row["episodes"],
                 "budget_cny": row["budget_micro_cny"] / 1_000_000,
                 "reserved_cny": row["reserved_micro_cny"] / 1_000_000}
                for row in self.metadata.query("projects")]

    def query(self, collection, **options):
        rows = self.metadata.query(collection, **options)
        if collection == "projects":
            return self.projects.load_many([row["id"] for row in rows])
        return self.hydrate(collection, rows)

    def save(self, collection, body, expected=None):
        self.commit([(collection, body, expected)])

    def delete(self, collection, id, expected):
        if collection not in {"projects", "artifacts", "production_notes"}:
            raise ValueError("此删除入口仅支持项目、产物和笔记")
        children = ("project_components", "generation_operations", "project_ledger", "jobs",
                    "artifacts", "production_notes") if collection == "projects" else ()
        self.repository.delete_metadata(collection, id, expected, children=children)

    def commit(self, writes, *, expected_reads=()):
        prepared, records, project_writes = [], [], []
        for collection, body, expected in writes:
            body = dict(body)
            if collection == "projects":
                project = self.projects.prepare(body, expected)
                project_writes.append((project, expected))
                # 搜索投影不携带预算账本、恢复状态或完整剧本。
                # Search projections exclude budget ledgers, recovery state and complete scripts.
                projection = {"id": body["id"], "revision": body["revision"], "project_id": body["id"],
                              "content": {"title": body["brief"]["title"],
                                          "selected_script": body["selected_script"],
                                          "episodes": len(body["episodes"]), "assets": len(body["assets"])}}
            else:
                projection = body
                if collection in {"jobs", "media_files"}:
                    body.setdefault("next_attempt_at", now())
                    body.setdefault("lease_token", None)
                    body.setdefault("lease_until", None)
                if collection in {"artifacts", "production_notes"}:
                    content = body.pop("content")
                    # TEXT 的容量按字节计；本地大笔记外置，云端所有正文直接存 OpenSearch。
                    # TEXT capacity is measured in bytes; externalize large local notes and store all cloud content
                    # directly in OpenSearch.
                    envelope, blobs = self.contents.pack(
                        content, force=collection == "production_notes" and len(canonical(content)) > 60 * 1024)
                    if collection == "production_notes":
                        body.update(content_format="text" if isinstance(content, str) else "json",
                                    content_text=(content if isinstance(content, str) else canonical(content).decode())
                                    if "inline" in envelope else None, blob_id=envelope.get("blob_id"),
                                    content_id=envelope.get("content_id"), content_index=envelope.get("content_index"))
                    else:
                        body["payload"] = envelope
                    records.extend(blobs)
                    # 索引任务复用不可变正文引用，避免 pending 再复制大快照。
                    # Index tasks reuse immutable content references instead of copying large pending snapshots.
                    projection = {**{key: value for key, value in body.items()
                                     if key not in {"content_text", "blob_id", "content_id", "content_index"}},
                                  "_content_payload": envelope}
                prepared.append((collection, body, expected))
            if collection in INDEXED and self.repository.content:
                task, blobs = self.repository.outbox.prepare(collection, projection)
                prepared.append(("index_outbox", task, None))
                records.extend(blobs)
        with self.metadata.connect() as db:
            for collection, id, revision in expected_reads:
                row = self.metadata.get(collection, id, db=db, lock=True)
                if row["revision"] != revision:
                    from app.storage.errors import Conflict
                    raise Conflict("源文档已被修改，请刷新后重试")
            self.contents.blobs.register(db, records)
            for project, expected in project_writes:
                self.projects.write(db, project, expected)
            for collection, body, expected in prepared:
                self.metadata.write(db, collection, body, expected)

    def flush_indexes(self):
        return self.repository.outbox.flush()

    def claim_job(self, excluded_projects=()):
        with self.metadata.connect() as db:
            current = now()
            eligible = or_(
                (jobs.c.status == "queued") & (jobs.c.next_attempt_at <= current),
                (jobs.c.status == "running") & (jobs.c.lease_until < current)
            )
            live = (jobs.c.status == "running") & (jobs.c.lease_until >= current)
            earliest = (select(jobs.c.next_attempt_at).where(
                jobs.c.project_id == projects.c.project_id, eligible
            ).order_by(jobs.c.next_attempt_at, jobs.c.id).limit(1).scalar_subquery())
            # 先锁项目行；仅锁 jobs 行会让不同领取者同时拿到同项目的不同任务。
            # Lock the project row first; locking only jobs allows different workers to claim different tasks
            # for one project.
            statement = select(projects.c.project_id).where(
                select(jobs.c.id).where(jobs.c.project_id == projects.c.project_id, eligible).exists(),
                ~select(jobs.c.id).where(jobs.c.project_id == projects.c.project_id, live).exists(),
                projects.c.project_id.not_in(tuple(excluded_projects)),
            ).order_by(earliest, projects.c.id).limit(1)
            mysql = self.metadata.engine.dialect.name == "mysql"
            if mysql:
                statement = statement.with_for_update(skip_locked=True)
            project_id = db.execute(statement).scalar_one_or_none()
            if project_id is None:
                return None
            # MySQL 默认快照隔离下使用锁定读复核最新租约，避免领取时的旧快照。
            # Under MySQL snapshot isolation, use a locking read to recheck the latest lease and avoid stale
            # claim snapshots.
            check = select(jobs.c.id).where(jobs.c.project_id == project_id, live).limit(1)
            if mysql:
                check = check.with_for_update()
            if db.execute(check).first() is not None:
                return None
            statement = select(jobs).where(jobs.c.project_id == project_id, eligible).order_by(
                (jobs.c.status == "running").desc(), jobs.c.next_attempt_at, jobs.c.id
            ).limit(1)
            if mysql:
                statement = statement.with_for_update()
            row = db.execute(statement).mappings().first()
            if row is None:
                return None
            job = self.metadata.decode(row, jobs)
            job.update(status="running", lease_token=uuid.uuid4().hex, lease_until=later(60),
                       revision=job["revision"] + 1, updated_at=current)
            self.metadata.write(db, "jobs", job, row["revision"])
            return job

    def renew_job(self, id, token):
        with self.metadata.connect() as db:
            return db.execute(jobs.update().where(jobs.c.job_id == id, jobs.c.lease_token == token,
                                                 jobs.c.status == "running").values(lease_until=later(60))).rowcount == 1

    def finish_job(self, id, token, status, error, pending_interval=10):
        with self.metadata.connect() as db:
            job = self.metadata.get("jobs", id, db=db, lock=True)
            if job["lease_token"] != token:
                return False
            if job["cancel_requested"]:
                status = "cancelled"
            job.update(status=status, error=error, lease_token=None, lease_until=None,
                       revision=job["revision"] + 1, updated_at=now(),
                       next_attempt_at=later(pending_interval) if status == "queued" else now())
            self.metadata.write(db, "jobs", job, job["revision"] - 1)
            return True

    def close(self):
        self.metadata.close()


def production_store(storage, settings):
    if isinstance(storage, ProductionStore):
        return storage
    # 独立用例也经过相同事务组合，不能退回全项目通用 JSON 存储。
    # Independent use cases share transaction composition; do not fall back to generic whole-project
    # JSON storage.
    from app.storage.repository import create_repository
    return ProductionStore(create_repository(settings, storage))
