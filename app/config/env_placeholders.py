# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""配置值的显式环境变量绑定；原始 YAML 保留占位符用于导入和部署。

Explicit environment bindings for configuration values; retain placeholders in raw YAML for
import and deployment.
"""
import os
import re

ENV_PLACEHOLDER = re.compile(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^{}]*))?\}$")


def resolve_placeholder(value):
    """解析完整字段；环境值始终作为原始字符串，不重新解析 YAML 或递归展开。

    Resolve complete fields; treat environment values as raw strings without reparsing YAML or
    recursive expansion.
    """
    if not isinstance(value, str):
        return value
    match = ENV_PLACEHOLDER.fullmatch(value)
    if not match:
        if "${" in value:
            raise ValueError("环境变量占位符必须是完整字段：${NAME} 或 ${NAME:-默认值}")
        return value
    name, fallback = match.groups()
    return os.getenv(name) or (fallback if fallback is not None else "")
