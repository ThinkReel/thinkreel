# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""保存过长的工具结果，并为模型提供预览与完整文件引用。

Store oversized tool results and return a preview with a reference to the complete file.
"""
class ToolResultStore:
    def __init__(self, media, max_chars=16000):
        self.media, self.max_chars = media, max_chars

    def prepare_for_model(self, content):
        if len(content) <= self.max_chars:
            return content
        path = self.media.new(".txt")
        path.write_text(content, encoding="utf-8")
        self.media.artifact(path)
        return content[:self.max_chars] + f"\n完整结果附件：/api/files/{path.name}"
