# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import json
from contextvars import ContextVar

from app.model.providers.base import BaseProvider
from app.model.call_logging import logged_model_call
from app.prompt.loader import load
from app.model.providers.text_output import TextOutputError, validate_text_output


# Production supplies an async receipt writer; provider-only calls remain independent of storage.
response_sink = ContextVar("text_response_sink", default=None)


class TextProvider(BaseProvider):
    @property
    def request_timeout(self):
        return 600 if self.spec.thinking == "enabled" else 180

    @logged_model_call
    async def text(self, prompt, schema, *, images=None):
        content = prompt + "\nJSON Schema:\n" + json.dumps(schema.model_json_schema(), ensure_ascii=False)
        if images:
            if not self.spec.supports_vision:
                raise ValueError("当前文本模型未配置图片输入能力")
            content = [{"type": "text", "text": content},
                       *[{"type": "image_url", "image_url": {"url": image}} for image in images]]
        body = {
            "model": self.spec.model, "messages": [
                {"role": "system", "content": load("production/structured_output.md")},
                {"role": "user", "content": content}],
            "max_tokens": self.spec.max_tokens, "temperature": self.spec.temperature,
            "response_format": {"type": "json_object"}}
        if self.spec.thinking:
            body["thinking"] = {"type": self.spec.thinking}
        result = await self.request("POST", "/chat/completions", body)
        usage = result.get("usage", {})
        usage = usage if isinstance(usage, dict) else {}
        choices = result.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        output = message.get("content") if isinstance(message, dict) else None
        if not isinstance(output, str):
            raise TextOutputError("文本服务已返回，但缺少可解析的正文；完整响应已保留",
                                  json.dumps(result, ensure_ascii=False), usage)
        sink = response_sink.get()
        if sink is not None:
            await sink(output, usage, choice.get("finish_reason"))
        return validate_text_output(output, schema, usage, choice.get("finish_reason")), usage
