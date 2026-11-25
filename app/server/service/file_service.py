# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""上传、路径及文件记录服务；媒体二进制留在可配置的持久挂载目录。

Upload, path and file-record service; media binaries stay in configurable persistent mounts.
"""
from pathlib import Path
import asyncio
import hashlib
import hmac
import mimetypes
import secrets
import time
from urllib.parse import quote

from app.domain.errors import FileError


class FileService:
    def __init__(self, production):
        self.production = production
        self.media = production.media
        self.signing_key = secrets.token_bytes(32)

    async def upload(self, file):
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in {".mp4", ".mov", ".wav", ".mp3", ".m4a", ".png", ".jpg", ".webp", ".srt", ".txt", ".md"}:
            raise FileError(400, "不支持该素材格式")
        path = self.media.new(suffix)
        temp = path.with_suffix(suffix + ".part")
        size = 0
        try:
            with temp.open("wb") as target:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > 500 * 1024 * 1024:
                        raise FileError(413, "素材超过 500MB")
                    target.write(chunk)
            if not size:
                raise FileError(400, "文件不能为空")
            temp.replace(path)
            result = await asyncio.to_thread(
                self.media.artifact, path, filename=path.name, name=file.filename,
                url=f"/api/files/{path.name}", bytes=size)
            # artifact() 已登记 media_files；上传文件没有项目修订，不属于项目产物历史。
            # artifact() already registers media_files; uploads have no project revision and are not project
            # artifact history.
            return result
        finally:
            temp.unlink(missing_ok=True)
            await file.close()

    def download(self, filename):
        path = self.media.path(filename)
        if not path.is_file() or path.suffix == ".part":
            raise FileError(404, "素材不存在")
        return path

    def signature(self, filename, expires):
        return hmac.new(self.signing_key, f"{filename}:{expires}".encode(), hashlib.sha256).hexdigest()

    def resolve(self, filename):
        path = self.download(filename)
        expires = int(time.time()) + 3600
        return {"file": filename, "url": f"/media/{quote(filename, safe='')}?Expires={expires}&Signature="
                + self.signature(filename, expires), "expires_at": expires,
                "mime": mimetypes.guess_type(path.name)[0] or "application/octet-stream"}

    def playback(self, filename, expires, signature):
        if expires < time.time() or expires > time.time() + 3600 or not hmac.compare_digest(
            signature, self.signature(filename, expires)
        ):
            raise FileError(403, "素材访问链接已失效，请重新打开")
        return self.download(filename)
