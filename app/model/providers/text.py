# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import json

from app.model.providers.base import BaseProvider
from app.model.call_logging import logged_model_call
from app.prompt.loader import load
from app.model.providers.text_output import validate_text_output


class TextProvider(BaseProvider):
    @property
    def request_timeout(self):
        return 600 if self.spec.thinking == "enabled" else 180

    @logged_model_call
    async def text(self, prompt, schema):
        body = {
            "model": self.spec.model, "messages": [
                {"role": "system", "content": load("production/structured_output.md")},
                {"role": "user", "content": prompt + "\nJSON Schema:\n" +
                 json.dumps(schema.model_json_schema(), ensure_ascii=False)}],
            "max_tokens": self.spec.max_tokens, "temperature": self.spec.temperature,
            "response_format": {"type": "json_object"}}
        if self.spec.thinking:
            body["thinking"] = {"type": self.spec.thinking}
        result = await self.request("POST", "/chat/completions", body)
        choice = result["choices"][0]
        output = choice["message"].get("content") or ""
        usage = result.get("usage", {})
        return validate_text_output(output, schema, usage, choice.get("finish_reason")), usage
