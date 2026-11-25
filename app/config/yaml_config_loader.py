# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""加载原始 YAML；占位符由组件解析，导入配置目录时保留原始模板。

Load raw YAML; components resolve placeholders, while catalog imports retain the original
template.
"""
import os
from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class YamlConfigLoader:
    def __init__(self, config_path="config"):
        self.config_path = Path(config_path)
        if not self.config_path.is_absolute():
            self.config_path = Path(__file__).resolve().parents[2] / self.config_path
        self.environment = {"SCOPE": os.getenv("SCOPE", "local"), "ENV": os.getenv("ENV", "dev")}

    def load(self, filename=None):
        path = self.config_path / (filename or f"{self.environment['SCOPE']}-{self.environment['ENV']}.yaml")
        if not path.exists() and filename is None:
            path = self.config_path / "studio.yaml"
        value = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(value, dict):
            raise ValueError("YAML 配置必须是对象")
        return value


class AppSettings(BaseModel):
    models: dict = Field(default_factory=dict)
    server: dict = Field(default_factory=dict)
    environment: dict = Field(default_factory=dict)
    lancedb: dict = Field(default_factory=dict)


def get_settings():
    loader = YamlConfigLoader()
    return AppSettings(**loader.load(), environment=loader.environment)
