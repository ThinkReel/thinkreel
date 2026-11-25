# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""与原工程一致的 Markdown 模板目录；一次渲染，素材不参与模板执行。

Original Markdown template directory; render once without executing asset content as templates.
"""
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).parent


@lru_cache(maxsize=32)
def load(name):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT.resolve()) or path.suffix != ".md":
        raise ValueError("无效提示词模板")
    return path.read_text(encoding="utf-8")


def render(name, **values):
    return load(name).format_map(values)
