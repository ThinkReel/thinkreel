# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""旧导入路径兼容；媒体登记与归档属于应用用例。

Legacy import compatibility; media registration and archiving are application use cases.
"""
from app.server.service.media_service import MediaRegistry, digest

__all__ = ["MediaRegistry", "digest"]
