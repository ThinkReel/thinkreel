# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""供应商协议适配。付费 POST 不隐式重试，避免超时后重复计费。

Provider protocol adapters. Never implicitly retry paid POST requests to avoid duplicate charges
after timeouts.
"""
import os
from urllib.parse import urlparse

import httpx
from app.model.call_logging import call_id_var, log_call
from app.utils.diagnostics import DiagnosticError, failure_reason, safe_reason


class BaseProvider:
    request_timeout = 180

    def request_headers(self, method):
        return {"Authorization": f"Bearer {os.environ[self.spec.key_env]}"}

    def __init__(self, spec):
        self.spec = spec

    async def request(self, method, path, body=None):
        async with httpx.AsyncClient(timeout=self.request_timeout, follow_redirects=False) as client:
            headers = self.request_headers(method)
            log_call("请求发送", self.spec, call_id=call_id_var.get(), method=method,
                     api_host=urlparse(self.spec.base_url).hostname, api_path=path.split("?", 1)[0])
            try:
                response = await client.request(
                    method, self.spec.base_url.rstrip("/") + path, headers=headers, json=body)
            except httpx.TimeoutException as error:
                raise DiagnosticError("供应商请求超时，请核实原请求状态", method=method) from error
            except httpx.RequestError as error:
                raise DiagnosticError("供应商连接失败，请核实原请求状态", method=method,
                                      network_error=type(error).__name__) from error
            log_call("HTTP返回", self.spec, call_id=call_id_var.get(), http_status=response.status_code)
            # 只取已知错误字段；非 JSON 正文、完整响应和签名地址不进入日志。
            # Extract only known error fields; exclude non-JSON bodies, complete responses and signed URLs
            # from logs.
            try:
                data = response.json()
            except ValueError:
                if not response.is_error:
                    raise DiagnosticError("供应商返回非 JSON 数据", http_status=response.status_code) from None
                data = {}
            if not isinstance(data, dict):
                if not response.is_error:
                    raise DiagnosticError("供应商返回结构不是 JSON 对象", http_status=response.status_code)
                data = {}
            status = data.get("base_resp") if isinstance(data.get("base_resp"), dict) else {}
            structured = data.get("error") if isinstance(data.get("error"), dict) else {}
            code = status.get("status_code") or structured.get("code") or data.get("code")
            message = safe_reason(status.get("status_msg") or structured.get("message") or data.get("message"))
            supplier_request_id = safe_reason(response.headers.get("x-request-id") or response.headers.get("request-id")
                                              or data.get("request_id")) or None
            if response.is_error:
                reason = failure_reason({"message": message})
                raise DiagnosticError(f"供应商 HTTP {response.status_code}：{reason}",
                                      http_status=response.status_code, error_code=code, error_message=message,
                                      supplier_request_id=supplier_request_id)
            if status.get("status_code", 0) != 0:
                log_call("业务错误", self.spec, call_id=call_id_var.get(),
                         business_status=status["status_code"], error_message=message or None,
                         reason=failure_reason({"message": message}), supplier_request_id=supplier_request_id)
                raise DiagnosticError(f"供应商业务错误 {status['status_code']}：{failure_reason({'message': message})}",
                                      http_status=response.status_code, error_code=code, error_message=message,
                                      supplier_request_id=supplier_request_id)
            return data
