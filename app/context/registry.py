# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""可复用的记忆后端注册表；不绑定全局配置。

Reusable memory backend registry without global configuration coupling.
"""
class MemoryBackendRegistry:
    _providers = {}

    @classmethod
    def register(cls, name, provider):
        cls._providers[name] = provider

    @classmethod
    def get_storage(cls, name="sqlite"):
        if name not in cls._providers:
            raise ValueError(f"记忆后端 {name} 尚未注册")
        return cls._providers[name]
