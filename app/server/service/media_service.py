# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""SQL 文件清单 + 云归档 + 校验恢复；本地磁盘是媒体工作副本。

SQL file manifest, cloud archiving and verified recovery; local disk holds media working copies.
"""
import hashlib
import mimetypes
import logging
import threading
import uuid
from pathlib import Path
from sqlalchemy import or_, select

from app.server.service.content_service import object_config
from app.persistence.object_storage import ObjectStore
from app.utils.time import now
from app.persistence.database.schema import media_files
from app.persistence.index_outbox import later

logger = logging.getLogger(__name__)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class MediaRegistry:
    def __init__(self, root, storage, config, store_factory=ObjectStore):
        self.root, self.storage, self.config = Path(root), storage, config
        self.metadata = getattr(storage, "metadata", storage)
        self.store_factory = store_factory
        self.lock = threading.RLock()

    def register(self, path):
        filename = str(path.relative_to(self.root))
        with self.lock:
            checksum = digest(path)
            try:
                existing = self.storage.get("media_files", filename)
            except KeyError:
                existing = None
            if existing:
                if existing["sha256"] != checksum:
                    raise ValueError("已归档素材不可覆盖，请创建新文件")
                return self.archive(existing, path) if existing.get("archive_pending") else existing
            location = self.config.model_dump()
            object_key = f"{self.config.prefix.strip('/')}/{filename}"
            document = {
                "id": filename, "revision": 0, "file": filename, "bytes": path.stat().st_size,
                "mime": mimetypes.guess_type(filename)[0] or "application/octet-stream",
                "sha256": checksum, "object_key": object_key, **location, "created_at": now(),
                "archive_pending": self.config.provider != "local",
                "next_attempt_at": now(), "lease_token": None, "lease_until": None, "attempts": 0,
            }
            # 先落 SQL 清单，上传失败仍可用本地副本，后续只重试归档，不重做付费生成。
            # Write the SQL manifest first; failed uploads retain usable local copies, and retries archive
            # without repeating paid generation.
            self.storage.save("media_files", document)
            return self.archive(document, path) if document["archive_pending"] else document

    def archive(self, document, path):
        with self.metadata.connect() as db:
            latest = self.metadata.get("media_files", document["id"], db=db, lock=True)
            if (not latest["archive_pending"] or latest["next_attempt_at"] > now()
                    or latest.get("lease_until") and latest["lease_until"] > now()):
                return latest
            document = {**latest, "lease_token": uuid.uuid4().hex, "lease_until": later(60),
                        "revision": latest["revision"] + 1}
            self.metadata.write(db, "media_files", document, latest["revision"])
        succeeded = False
        try:
            config = object_config(document)
            self.store_factory(config).put(document["object_key"], path)
            succeeded = True
        except Exception:
            logger.warning("媒体归档待同步，已保留 SQL 清单和磁盘副本")
        with self.metadata.connect() as db:
            latest = self.metadata.get("media_files", document["id"], db=db, lock=True)
            if latest["lease_token"] != document["lease_token"]:
                return latest
            attempts = latest.get("attempts", 0) + (0 if succeeded else 1)
            updated = {**latest, "archive_pending": not succeeded, "attempts": attempts,
                       "next_attempt_at": now() if succeeded else later(min(300, 2 ** min(attempts, 8))),
                       "lease_token": None, "lease_until": None, "revision": latest["revision"] + 1}
            self.metadata.write(db, "media_files", updated, latest["revision"])
            return updated

    def sync_pending(self):
        with self.metadata.connect(write=False) as db:
            rows = db.execute(select(media_files).where(
                media_files.c.archive_pending.is_(True), media_files.c.next_attempt_at <= now(),
                or_(media_files.c.lease_until.is_(None), media_files.c.lease_until < now())
            ).order_by(media_files.c.next_attempt_at, media_files.c.id).limit(25)).mappings()
            records = [self.metadata.decode(row, media_files) for row in rows]
        for record in records:
            path = self.root / record["file"]
            if path.is_file():
                with self.lock:
                    # 重新读取防止与刚上传的请求覆盖版本。
                    # Reread to avoid overwriting the version from a just-completed upload.
                    latest = self.storage.get("media_files", record["id"])
                    if latest.get("archive_pending"):
                        result = self.archive(latest, path)
                        if result.get("archive_pending"):
                            break

    def restore(self, path):
        with self.lock:
            if path.is_file():
                return path
            try:
                record = self.storage.get("media_files", str(path.relative_to(self.root)))
            except KeyError:
                return path
            if record["provider"] == "local" or record.get("archive_pending"):
                return path
            config = object_config(record)
            temp = path.with_name(path.name + ".restore")
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                self.store_factory(config).get(record["object_key"], temp)
                if temp.stat().st_size != record["bytes"] or digest(temp) != record["sha256"]:
                    raise ValueError("对象存储素材校验失败")
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
            return path

    def remote_url(self, filename):
        record = self.storage.get("media_files", filename)
        if record.get("archive_pending"):
            return ""
        config = object_config(record)
        return self.store_factory(config).url(record["object_key"]) if config.provider != "local" else ""
