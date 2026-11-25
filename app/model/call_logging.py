# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""模型调用诊断：只记录元数据和结果规模，不记录提示词、凭证或素材地址。

Model call diagnostics record only metadata and result sizes, excluding prompts, credentials and
asset URLs.
"""
import asyncio
import json
import logging
from contextvars import ContextVar
from contextlib import contextmanager
from functools import wraps
from time import perf_counter
from uuid import uuid4
from app.utils.diagnostics import exception_details, failure_reason, safe_reason


logger = logging.getLogger(__name__)
call_id_var = ContextVar("model_call_id", default="")
production_context = ContextVar("model_production_context", default={})


@contextmanager
def diagnostic_context(**fields):
    token = production_context.set({**production_context.get(), **fields})
    try:
        yield
    finally:
        production_context.reset(token)


def log_call(event, spec, *, level=logging.INFO, **fields):
    metadata = dict(production_context.get(), provider=spec.provider, kind=spec.kind, model=spec.model,
                    version=spec.model_version, **fields)
    logger.log(level, "模型%s %s", event, json.dumps(metadata, ensure_ascii=False, default=str))


def token_usage(usage):
    """供应商用量可能带任意扩展数据，仅输出已知数字字段。

    Provider usage may contain arbitrary extensions; emit only known numeric fields.
    """
    if not isinstance(usage, dict):
        return {}
    keys = ("prompt_tokens", "completion_tokens", "total_tokens", "input_tokens", "output_tokens")
    return {key: usage[key] for key in keys if type(usage.get(key)) in (int, float)}


def result_summary(operation, result):
    if operation == "text":
        value, usage = result
        return dict(schema=type(value).__name__, output_chars=len(value.model_dump_json()),
                    usage=token_usage(usage))
    if operation == "image":
        return dict(image_count=1, has_url=bool(result))
    if operation == "speech":
        return dict(audio_bytes=len(result[0]))
    if operation == "video":
        return dict(task_id=result, status="submitted")
    if operation == "poll":
        summary = dict(status=result.get("status"),
                    has_video_url=bool((result.get("content") or {}).get("video_url")),
                    usage=token_usage(result.get("usage")))
        if result.get("status") in {"failed", "cancelled", "expired"}:
            error = result.get("error") if isinstance(result.get("error"), dict) else {}
            summary.update(error_code=safe_reason(error.get("code")) or None,
                           error_message=safe_reason(error.get("message")) or None,
                           reason=failure_reason(error))
        return summary
    return {}


def logged_model_call(method):
    """计时覆盖供应商调用和结果解析，解析失败不会记录为调用成功。

    Measure both provider calls and result parsing; parsing failures must not be logged as
    successful calls.
    """
    @wraps(method)
    async def wrapped(self, *args, **kwargs):
        call_id = uuid4().hex
        token = call_id_var.set(call_id)
        started = perf_counter()
        context = dict(call_id=call_id, mode="real", operation=method.__name__)
        if method.__name__ == "poll":
            context["task_id"] = args[0] if args else kwargs.get("task_id")
        log_call("开始", self.spec, **context)
        try:
            result = await method(self, *args, **kwargs)
            failed = method.__name__ == "poll" and result.get("status") in {"failed", "cancelled", "expired"}
            log_call("失败" if failed else "返回", self.spec, level=logging.ERROR if failed else logging.INFO, **context,
                     elapsed_ms=round((perf_counter() - started) * 1000),
                     **result_summary(method.__name__, result))
            return result
        except (Exception, asyncio.CancelledError) as error:
            log_call("取消" if isinstance(error, asyncio.CancelledError) else "失败",
                     self.spec, level=logging.ERROR, **context,
                     elapsed_ms=round((perf_counter() - started) * 1000),
                     **exception_details(error))
            raise
        finally:
            call_id_var.reset(token)
    return wrapped
