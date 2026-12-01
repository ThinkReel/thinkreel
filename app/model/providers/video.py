# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from app.model.providers.base import BaseProvider
from app.model.call_logging import logged_model_call
from app.model.providers.video_error import video_error
from app.domain.narration import generated_audio


class SeedanceProvider(BaseProvider):
    @logged_model_call
    async def video(self, request):
        result = await self.request("POST", "/contents/generations/tasks", request)
        if not result.get("id"):
            raise ValueError("供应商未返回视频 task_id")
        return result["id"]

    @logged_model_call
    async def poll(self, task_id):
        return await self.request("GET", "/contents/generations/tasks/" + task_id)

    def build_video(self, prompt, urls, brief, duration):
        if len(prompt) > self.spec.max_prompt_chars:
            raise ValueError("视频提示词超出模型字符上限")
        urls = urls[:min(1, self.spec.max_reference_images)] if self.spec.reference_mode == "first_frame" else urls[:self.spec.max_reference_images]
        content = [{"type": "text", "text": prompt}]
        content += [{"type": "image_url", "image_url": {"url": url},
                     "role": self.spec.reference_mode.rstrip("s")} for url in urls]
        body = {"model": self.spec.model, "content": content, "duration": duration,
                "ratio": brief.ratio, "resolution": brief.resolution}
        if self.spec.native_audio:
            body["generate_audio"] = generated_audio(brief, self.spec)
        return body


class MiniMaxVideoProvider(BaseProvider):
    def build_video(self, prompt, urls, brief, duration):
        if len(prompt) > self.spec.max_prompt_chars:
            raise ValueError("视频提示词超出模型字符上限")
        content = [{"type": "text", "text": prompt}]
        urls = urls[:min(1, self.spec.max_reference_images)] if self.spec.reference_mode == "first_frame" else urls[:self.spec.max_reference_images]
        content += [{"type": "image_url", "image_url": {"url": url},
                     "role": "first_frame" if self.spec.reference_mode == "first_frame" else "reference_image"}
                    for url in urls]
        return {"model": self.spec.model, "content": content, "duration": duration,
                "resolution": "480P" if brief.resolution == "480p" else brief.resolution,
                "ratio": "adaptive" if urls else brief.ratio}

    @logged_model_call
    async def video(self, request):
        result = await self.request("POST", "/v2/video_generation", request)
        if not result.get("task_id"):
            raise ValueError("MiniMax 未返回视频 task_id")
        return result["task_id"]

    @logged_model_call
    async def poll(self, task_id):
        result = await self.request("GET", "/v2/query/video_generation/" + task_id)
        task = result.get("task") or {}
        return {"status": task.get("status"), "content": {"video_url": (task.get("content") or {}).get("url")},
                "usage": result.get("usage", task.get("usage", {})), "error": video_error(task.get("error"))}
