# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""兼容工程脚本入口；安装后可直接使用 thinkreel-sql。

Compatible project script entry point; installed users can call thinkreel-sql directly.
"""
from app.persistence.database.migrate import main

if __name__ == "__main__":
    main()
