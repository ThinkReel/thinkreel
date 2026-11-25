# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import logging
import logging.config
import os
import sys
from contextvars import ContextVar
from pathlib import Path

import yaml
from app.config.env_placeholders import resolve_placeholder


TEST_LOG_FILE_ENV = "LOG_FILE"


def setup_logging(log_file=None):
    """初始化日志配置

    Initialize logging configuration.
    """
    config_path = Path(__file__).parent.parent.parent / "config" / "logging.yaml"
    if not config_path.exists():
        config_path = Path(sys.prefix) / "config/logging.yaml"
    if config_path.exists():
        with open(config_path) as f:
            config = yaml.safe_load(f)
            file_handler = config.get("handlers", {}).get("file")
            if file_handler:
                file_handler["filename"] = resolve_placeholder(file_handler["filename"])
                test_log_file = os.getenv(TEST_LOG_FILE_ENV) or (str(log_file) if log_file else None)
                if test_log_file:
                    file_handler["filename"] = test_log_file
                log_path = Path(file_handler["filename"])
                if not log_path.is_absolute():
                    log_path = config_path.parent.parent / log_path
                    file_handler["filename"] = str(log_path)
                log_path.parent.mkdir(parents=True, exist_ok=True)

            # 之前导入 app 失败时，避免再次解析 app.*。
            # Avoid resolving app.* again if an earlier app import failed.
            request_id_filter = config.get("filters", {}).get("request_id")
            if request_id_filter:
                request_id_filter["()"] = RequestIdFilter
            logging.config.dictConfig(config)
    else:
        # 默认配置
        # Default configuration.
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )


# 1. 定义一个上下文变量，用于存储当前请求的 request_id
# 1. Define a context variable for the current request_id.
request_id_var = ContextVar("request_id", default="")

# 2. 自定义日志过滤器，将 request_id 注入到日志记录中
# 2. Inject request_id into log records with a custom filter.
class RequestIdFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id_var.get()
        return True
