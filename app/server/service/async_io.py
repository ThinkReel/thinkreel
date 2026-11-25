# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""异步业务调用同步 SQL/SDK 的取消边界。

Cancellation boundary for asynchronous business calls into synchronous SQL/SDK operations.
"""
import asyncio


async def run_io(function, *args, **kwargs):
    # to_thread 取消不会终止底层 I/O；退出前等待它完成，避免目录锁先释放。
    # Cancelling to_thread does not stop underlying I/O; wait before exiting so directory locks are
    # not released early.
    task = asyncio.create_task(asyncio.to_thread(function, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        try:
            await task
        except Exception:
            pass
        raise
