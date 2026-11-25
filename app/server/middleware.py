# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import hmac
import logging
import re
import uuid
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.config.logging_config_loader import request_id_var
from app.persistence.local_store import Conflict
from app.domain.errors import FileError
from app.utils.public_errors import log_failure, public_error

logger = logging.getLogger(__name__)


def configure_http(app, settings):
    def authenticate(authorization: Annotated[str | None, Header(description="Bearer TOKEN；配置 API_TOKEN 后必须提供")] = None):
        if settings.api_token and not hmac.compare_digest(authorization or "", "Bearer " + settings.api_token):
            raise HTTPException(401, "需要有效 Bearer Token")

    @app.middleware("http")
    async def request_logging(request, call_next):
        supplied = request.headers.get("X-Request-Id", "")
        request_id = supplied if re.fullmatch(r"[A-Za-z0-9_-]{1,100}", supplied) else uuid.uuid4().hex
        request.state.request_id = request_id
        token = request_id_var.set(request_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-Id"] = request_id
            logging.getLogger(__name__).info("%s %s %s", request.method, request.url.path, response.status_code)
            return response
        finally:
            request_id_var.reset(token)

    def failure_response(request, exc, status, message=None):
        request_id = getattr(request.state, "request_id", request_id_var.get())
        error_id = log_failure(logger, exc, request_id=request_id,
                               method=request.method, path=request.url.path)
        return JSONResponse({"detail": message or public_error(exc), "error_id": error_id}, status_code=status,
                            headers={"X-Request-Id": request_id})

    @app.exception_handler(FileError)
    async def file_error(request, exc):
        return failure_response(request, exc, exc.status_code)

    @app.exception_handler(Conflict)
    async def conflict(request, exc):
        return failure_response(request, exc, 409)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return failure_response(request, exc, 400)

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return failure_response(request, exc, 404, "项目、任务或文件不存在。")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        # 不回显 input / ctx / body，连字段值也不进入日志。
        # Do not echo input/ctx/body; even field values stay out of logs.
        identifier = uuid.uuid4().hex
        logger.warning("请求参数校验失败 error_id=%s request_id=%s count=%s types=%s", identifier,
                       request_id_var.get(), len(exc.errors()), sorted({error["type"] for error in exc.errors()}))
        return JSONResponse({"detail": "输入信息不符合要求，请检查后重新提交。",
                             "error_id": identifier}, status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        message = "请先登录或检查连接设置。" if exc.status_code in {401, 403} else public_error(exc.detail)
        return failure_response(request, exc, exc.status_code, message)

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        return failure_response(request, exc, 500)

    return [Depends(authenticate)]
