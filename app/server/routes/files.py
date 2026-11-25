# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from typing import Annotated
from fastapi import File, UploadFile, Path, Query
from fastapi.responses import FileResponse
from app.server.service.file_service import FileService

Filename = Annotated[str, Path(min_length=1, max_length=200, description="已上传或生成的持久文件名")]


def register(router, service, runtime):
    files = FileService(service)
    service.files = files

    @router.post(
        "/api/files",
        status_code=201,
        summary="上传制作素材",
        description="multipart 上传，最大 500MB；File 使用大驼峰命名。上传后归档并保存 SQL 文件清单。",
    )
    async def upload(file: Annotated[UploadFile, File(alias="File", description="图片、视频、音频、字幕或文字素材")]):
        return await files.upload(file)

    @router.post(
        "/api/files/{filename}",
        summary="下载制作产物",
        description="返回文件二进制；本地工作副本缺失时从对象存储校验恢复。",
    )
    def download(filename: Filename):
        path = files.download(filename)
        return FileResponse(path, filename=path.name)

    @router.post(
        "/api/files/{filename}/resolve",
        summary="获取媒体预览地址",
        description="鉴权后签发限时播放链接，支持图片、音频、视频 Range 播放；历史会话每次重新解析。",
    )
    def resolve(filename: Filename):
        return files.resolve(filename)


def register_playback(app, service):
    # 浏览器原生播放器需要 GET/HEAD；业务接口仍为 POST，访问须有 POST 签发的签名。
    # Native browser players require GET/HEAD; business APIs remain POST and access requires a
    # POST-issued signature.
    @app.api_route("/media/{filename}", methods=["GET", "HEAD"], include_in_schema=False)
    def playback(filename: Filename, expires: Annotated[int, Query(alias="Expires")],
                 signature: Annotated[str, Query(alias="Signature", max_length=64)]):
        path = service.files.playback(filename, expires, signature)
        return FileResponse(path, headers={"Cache-Control": "private, no-store"})
