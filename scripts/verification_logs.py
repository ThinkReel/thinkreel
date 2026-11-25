# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""验证日志目录：每次运行独立保存，成功或失败都保留完整输出。

Verification log directories: save complete output separately for every run, on success or
failure.
"""
from datetime import datetime
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def create_log_directory(label):
    base = Path(os.environ.get("VERIFY_LOG_DIR") or ROOT / "data/logs/verification")
    if not base.is_absolute():
        base = ROOT / base
    base.mkdir(parents=True, exist_ok=True)
    prefix = f"{datetime.now():%Y%m%d-%H%M%S}-{label}-"
    return Path(tempfile.mkdtemp(prefix=prefix, dir=base)).resolve()


def temporary_directory(*, prefix="tmp"):
    """隔离验证数据；正常退出自动删除，中断残留也统一留在 data/tmp 下。

    Isolate verification data; delete it on normal exit and keep interrupted leftovers under
    data/tmp.
    """
    base = Path(os.environ.get("VERIFY_TMP_DIR") or ROOT / "data/tmp/verification")
    if not base.is_absolute():
        base = ROOT / base
    base.mkdir(parents=True, exist_ok=True)
    return tempfile.TemporaryDirectory(prefix=prefix, dir=base.resolve())
