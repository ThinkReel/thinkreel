# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""已明确返回的图片拒绝与未知提交分开，不以错误文案猜测请求结果。

Distinguish confirmed image rejections from unknown submissions; do not infer outcomes from
error wording.
"""


IMAGE_CONTENT_REJECTIONS = {
    "InputTextSensitiveContentDetected",
    "InputImageSensitiveContentDetected",
    "OutputTextSensitiveContentDetected",
    "OutputImageSensitiveContentDetected",
}


def image_content_rejected(code):
    return isinstance(code, str) and code.split(".", 1)[0] in IMAGE_CONTENT_REJECTIONS


def image_error_kind(fields):
    if fields.get("http_status") in {400, 403, 422} and image_content_rejected(fields.get("error_code")):
        return "content_rejected"
    return "submission_unknown"


def confirmed_image_rejection(record):
    error = record.get("error") or {}
    if not isinstance(error, dict) or not image_content_rejected(error.get("code")):
        return False
    status = error.get("http_status")
    # 旧版本只存了供应商错误码与请求编号；这两项来自明确收到的拒绝响应。
    # Legacy versions stored only provider error codes and request IDs, both from explicitly received
    # rejections.
    return status in {400, 403, 422} or status is None and bool(error.get("request_id"))
