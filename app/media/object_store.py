# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""旧导入路径兼容；对象存储适配由持久化层负责。

Legacy import compatibility; the persistence layer owns object storage adapters.
"""
from app.persistence.object_storage import ObjectStore

__all__ = ["ObjectStore"]
