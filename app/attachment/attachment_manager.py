# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""兼容原附件中间件，工具结果存入当前制作素材目录。

Support the original attachment middleware; store tool results in the current production asset
directory.
"""
class AttachmentManager:
    def __init__(self, media, max_chars=16000):
        self.media, self.max_chars = media, max_chars

    def decorate_tool_result(self, content):
        if len(content) <= self.max_chars:
            return content
        path = self.media.new(".txt")
        path.write_text(content, encoding="utf-8")
        self.media.artifact(path)
        return content[:self.max_chars] + f"\n完整结果附件：/api/files/{path.name}"
