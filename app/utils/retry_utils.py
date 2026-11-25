# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from functools import wraps
from tenacity import retry

def async_safe_retry(*retry_args, **retry_kwargs):
    """简单的异步安全重试装饰器

    Simple asynchronous-safe retry decorator.
    """

    def decorator(func):
        @wraps(func)
        async def wrapper(*func_args, **func_kwargs):
            # 直接使用标准的@retry装饰器，但确保在正确的异步上下文中
            # Use the standard @retry decorator directly in the correct asynchronous context.
            @retry(*retry_args, **retry_kwargs)
            async def _retry_func():
                return await func(*func_args, **func_kwargs)

            return await _retry_func()

        return wrapper

    return decorator
