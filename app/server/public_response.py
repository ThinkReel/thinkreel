# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""统一 JSON 响应投影，不缓冲文件或 SSE 流。

Unified JSON response projection without buffering files or SSE streams.
"""
import json

from fastapi.routing import APIRoute

from app.utils.public_errors import public_payload


class PublicRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def public_response(request):
            response = await handler(request)
            if response.headers.get("content-type", "").startswith("application/json"):
                payload = json.loads(response.body)
                response.body = json.dumps(public_payload(payload), ensure_ascii=False,
                                           allow_nan=False, separators=(",", ":")).encode()
                response.headers["content-length"] = str(len(response.body))
            return response

        return public_response
