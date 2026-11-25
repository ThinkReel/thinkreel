# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""有限错误摘要：记录定位信息，不记录响应正文、请求内容或密钥。

Bounded error summaries record locations without response bodies, request content or secrets.
"""
import os
import re
import traceback


SENSITIVE_ENV_NAME = re.compile(
    r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|AUTH|(?:^|[_-])(?:AK|SK)(?:$|[_-])", re.I)
SENSITIVE_ASSIGNMENT = re.compile(
    r"""(?<![\w])((?:api[_-]?key|access[_-]?key(?:[_-]?id)?|"""
    r"""secret[_-]?(?:access[_-]?)?key|client[_-]?secret|"""
    r"""(?:access|refresh|session|auth)[_-]?token|password|passwd|secret|signature|token|ak|sk)"""
    r"""["']?\s*[=:]\s*)("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s,;}\]]+)""", re.I)


def redact_assignment(match):
    value = match[2]
    hidden = "[已隐藏]"
    if value.startswith(('"', "'")):
        hidden = value[0] + hidden + value[0]
    return match[1] + hidden


def safe_reason(value):
    if not isinstance(value, (str, int)):
        return ""
    text = str(value)
    secrets = {secret for name, secret in os.environ.items() if secret and SENSITIVE_ENV_NAME.search(name)}
    for secret in sorted(secrets, key=len, reverse=True):
        text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"https?://\S+", "[地址已隐藏]", text, flags=re.I)
    text = re.sub(r"Bearer\s+\S+", "Bearer [已隐藏]", text, flags=re.I)
    text = SENSITIVE_ASSIGNMENT.sub(redact_assignment, text)
    return " ".join(text.split())[:800]


def failure_reason(error):
    message = safe_reason(error.get("message"))
    if "insufficient balance" in message.lower():
        return "供应商账户余额不足"
    return message or "供应商未提供具体失败原因"


class DiagnosticError(ValueError):
    def __init__(self, message, **fields):
        super().__init__(safe_reason(message))
        self.diagnostic_fields = fields


def exception_details(error):
    fields = {"error_type": type(error).__name__}
    if isinstance(error, DiagnosticError):
        fields.update({key: value if type(value) is int else safe_reason(value) for key, value in error.diagnostic_fields.items()
                       if value is not None})
        fields["reason"] = safe_reason(str(error))
    elif isinstance(error, ValueError):
        # 第一行保留校验摘要，不展开 Pydantic 的 input_value 或模型返回。
        # Keep the validation summary on the first line without expanding Pydantic input_value or model
        # responses.
        fields["reason"] = safe_reason(str(error).splitlines()[0] if str(error) else "") or "输入或返回值校验失败"
    else:
        fields["reason"] = "内部处理异常，请结合异常类型和位置排查"
        response = getattr(error, "response", None)
        if type(getattr(response, "status_code", None)) is int:
            fields["http_status"] = response.status_code
        request = getattr(error, "request", None)
        if request is not None:
            fields["method"] = safe_reason(getattr(request, "method", ""))
            url = getattr(request, "url", None)
            fields["api_host"] = safe_reason(getattr(url, "host", ""))
            fields["api_path"] = safe_reason(getattr(url, "path", ""))
    frames = traceback.extract_tb(error.__traceback__)
    if frames:
        fields["error_location"] = [{"file": os.path.basename(frame.filename), "line": frame.lineno,
                                     "function": frame.name} for frame in frames[-3:]]
    if error.__cause__ is not None:
        fields["cause_type"] = type(error.__cause__).__name__
    return fields
