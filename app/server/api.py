# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""旧 ASGI 入口延迟装配；推荐 bootstrap:create_app --factory。

Lazily assemble the legacy ASGI entry point; prefer bootstrap:create_app --factory.
"""
from functools import lru_cache
from app.server.bootstrap import create_app

__all__ = ["create_app"]


@lru_cache(maxsize=1)
def _legacy_app():
    return create_app()


def __getattr__(name):
    if name == "app":
        return _legacy_app()
    raise AttributeError(name)
