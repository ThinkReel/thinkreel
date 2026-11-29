# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""存储并发错误，不依赖具体 SQL 适配。

Storage concurrency errors independent of SQL adapters.
"""


class Conflict(ValueError):
    pass
