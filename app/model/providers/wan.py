# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""阿里百炼万相异步视频协议；仅提交项目已确认的图片参考。

Alibaba Bailian Wan asynchronous video protocol; submit only project-confirmed image references.
"""
from urllib.parse import quote

from app.model.call_logging import logged_model_call
from app.model.providers.base import BaseProvider
from app.model.providers.video_error import video_error
from app.utils.diagnostics import DiagnosticError, failure_reason


class WanProvider(BaseProvider):
    def request_headers(self, method):
        headers = super().request_headers(method)
        if method == "POST":
            headers["X-DashScope-Async"] = "enable"
        return headers

    def reference_label(self, index):
        return f"图{index}" if self.spec.model.startswith("wan2.7") else f"character{index}"

    def build_video(self, prompt, urls, brief, duration):
        if len(prompt) > self.spec.max_prompt_chars:
            raise ValueError("视频提示词超出模型字符上限")
        if duration not in self.spec.durations or brief.resolution not in self.spec.resolutions:
            raise ValueError("万相不支持当前镜头时长或分辨率")
        if brief.ratio not in self.spec.aspect_ratios:
            raise ValueError("万相不支持当前画幅")
        if not urls or len(urls) > self.spec.max_reference_images:
            raise ValueError("万相需要有效参考图且不能超过模型参考容量")
        parameters = {"duration": duration, "watermark": False}
        inputs = {"prompt": prompt}
        if self.spec.reference_mode == "first_frame":
            inputs["img_url"] = urls[0]
            parameters.update(resolution=brief.resolution.upper(), audio=brief.native_audio,
                              prompt_extend=False, shot_type="single")
        elif self.spec.model.startswith("wan2.7"):
            inputs["media"] = [{"type": "reference_image", "url": url} for url in urls]
            parameters.update(resolution=brief.resolution.upper(), ratio=brief.ratio, prompt_extend=False)
        else:
            inputs["reference_urls"] = list(urls)
            sizes = {"720p": {"16:9": "1280*720", "9:16": "720*1280", "1:1": "960*960"},
                     "1080p": {"16:9": "1920*1080", "9:16": "1080*1920", "1:1": "1440*1440"}}
            parameters.update(size=sizes[brief.resolution][brief.ratio],
                              audio=brief.native_audio, shot_type="single")
        return {"model": self.spec.model, "input": inputs, "parameters": parameters}

    @staticmethod
    def check_response(result):
        if result.get("code"):
            error = video_error(result)
            raise DiagnosticError("万相请求失败：" + failure_reason(error),
                                  error_code=error.get("code"), error_message=error.get("message"),
                                  supplier_request_id=result.get("request_id"))
        output = result.get("output")
        if not isinstance(output, dict):
            raise DiagnosticError("万相返回缺少任务信息")
        return output

    @logged_model_call
    async def video(self, request):
        output = self.check_response(await self.request(
            "POST", "/services/aigc/video-generation/video-synthesis", request))
        task_id = output.get("task_id")
        if not isinstance(task_id, str) or not task_id.strip():
            raise DiagnosticError("万相未返回视频 task_id，请核实原请求")
        return task_id

    @logged_model_call
    async def poll(self, task_id):
        result = await self.request("GET", "/tasks/" + quote(task_id, safe=""))
        output = self.check_response(result)
        statuses = {"PENDING": "pending", "RUNNING": "running", "SUCCEEDED": "succeeded",
                    "FAILED": "failed", "CANCELED": "cancelled", "UNKNOWN": "unknown"}
        return {"status": statuses.get(output.get("task_status"), "unknown"),
                "content": {"video_url": output.get("video_url")},
                "usage": result.get("usage") if isinstance(result.get("usage"), dict) else {},
                "error": video_error(output)}
