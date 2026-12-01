# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""有限的视频失败字段；不保存供应商完整响应或素材地址。

Limited video failure fields; do not store complete provider responses or asset URLs.
"""
from app.utils.diagnostics import failure_reason, safe_reason
import re


def video_rejection_kind(fields):
    code = str(fields.get("error_code") or fields.get("code") or "")
    message = str(fields.get("error_message") or fields.get("message") or "")
    if re.search(r"InputImageSensitiveContentDetected|input image.*(?:real person|sensitive)", code + " " + message, re.I):
        return "input_image_rejected"
    if re.search(r"(?:Input|Output)(?:Text|Image)SensitiveContentDetected", code, re.I):
        return "content_rejected"
    return None


def rejected_reference(fields, inputs):
    """Map only explicit provider content indexes; never guess which image failed."""
    match = re.search(r"content\[(\d+)\]", str(fields.get("error_message") or fields.get("message") or ""))
    if not match:
        return None
    index = int(match[1])
    return next((dict(item) for item in inputs if item.get("content_index") == index), None)


def rejected_references(fields, inputs):
    indexes = {int(i) for i in re.findall(r"content\[(\d+)\]",
                                        str(fields.get("error_message") or fields.get("message") or ""))}
    return [dict(item) for item in inputs if item.get("content_index") in indexes]


def confirmed_video_rejection(fields):
    """Only explicit rejection responses prove that no video task was created."""
    status = fields.get("http_status")
    return (status in {400, 401, 402, 403, 404, 422, 429}
            or status == 200 and bool(fields.get("error_code")))


def video_error(value):
    if not isinstance(value, dict):
        return {}
    fields = {key: safe_reason(value[key])
              for key in ("code", "message") if isinstance(value.get(key), (str, int))}
    return fields


def video_error_text(error):
    reason = failure_reason(error)
    if reason == "供应商账户余额不足":
        return "供应商账户余额不足，请充值供应商账户后再处理失败镜头"
    return reason
