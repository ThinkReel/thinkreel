# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""可复用的记忆内容存储工厂；不绑定 EMR 全局配置。

Reusable memory content storage factory without EMR global configuration coupling.
"""
class MemoryContentStorageFactory:
    _providers = {}

    @classmethod
    def register(cls, name, provider):
        cls._providers[name] = provider

    @classmethod
    def get_storage(cls, name="sqlite"):
        if name not in cls._providers:
            raise ValueError(f"记忆后端 {name} 尚未注册")
        return cls._providers[name]
