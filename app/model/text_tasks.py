# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""后台文本任务策略；局部模型副本不改变聊天或其他项目的配置。

Background text-task policy; local model copies do not alter chat or other project
configurations.
"""
from contextlib import contextmanager
from contextvars import ContextVar


current_text_task = ContextVar("production_text_task", default="default")


@contextmanager
def text_task(task):
    token = current_text_task.set(task)
    try:
        yield
    finally:
        current_text_task.reset(token)


def text_task_spec(spec, schema):
    if schema.__name__ == "ShotPlan":
        effective = spec.model_copy(update={
            "max_tokens": spec.storyboard_max_tokens or spec.max_tokens})
        return effective, {"task": "storyboard", "thinking": effective.thinking,
                           "max_tokens": effective.max_tokens, "model": effective.model,
                           "base_url": effective.base_url, "temperature": effective.temperature}
    task = "script" if schema.__name__ == "ScriptResult" else current_text_task.get()
    if task != "script":
        return spec, None
    updates = {}
    if spec.script_thinking is not None:
        updates["thinking"] = spec.script_thinking
    if spec.script_max_tokens is not None:
        updates["max_tokens"] = spec.script_max_tokens
    effective = spec.model_copy(update=updates)
    profile = {"task": task, "thinking": effective.thinking, "max_tokens": effective.max_tokens,
               "model": effective.model, "base_url": effective.base_url, "temperature": effective.temperature}
    return effective, profile


def storyboard_batch_size(spec):
    """Leave space for verbose speech/state fields; never assume twenty shots fit."""
    effective_tokens = getattr(spec, "storyboard_max_tokens", None) or spec.max_tokens
    return max(1, min(8, (effective_tokens - 1024) // 2048))
