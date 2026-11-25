# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from app.model.providers.base import BaseProvider
from app.model.call_logging import logged_model_call


class GLMImageProvider(BaseProvider):
    @logged_model_call
    async def image(self, prompt, ratio="9:16", references=None, image_size=None):
        if len(prompt) > self.spec.max_prompt_chars:
            raise ValueError("图像提示词超出模型字符上限")
        size = self.spec.image_dimensions(ratio, image_size)
        result = await self.request("POST", "/images/generations", {
            "model": self.spec.model, "prompt": prompt,
            "size": size})
        return result["data"][0]["url"]


class SeedreamProvider(BaseProvider):
    @logged_model_call
    async def image(self, prompt, ratio="9:16", references=None, image_size=None):
        if len(prompt) > self.spec.max_prompt_chars:
            raise ValueError("图像提示词超出模型字符上限")
        body = {"model": self.spec.model, "prompt": prompt, "size": self.spec.image_dimensions(ratio, image_size),
                "response_format": "url", "watermark": False}
        if references:
            body["image"] = references[:self.spec.max_reference_images]
        result = await self.request("POST", "/images/generations", body)
        return result["data"][0]["url"]


class MiniMaxImageProvider(BaseProvider):
    @logged_model_call
    async def image(self, prompt, ratio="9:16", references=None, image_size=None):
        if len(prompt) > self.spec.max_prompt_chars:
            raise ValueError("图像提示词超出模型字符上限")
        if ratio not in self.spec.aspect_ratios or image_size:
            raise ValueError("图片模型不支持所选画幅或尺寸档位")
        body = {"model": self.spec.model, "prompt": prompt, "aspect_ratio": ratio,
                "response_format": "url", "n": 1}
        # MiniMax 仅支持单个人物主体参考，调用方必须明确提供人物图。
        # MiniMax supports a single character reference; callers must explicitly provide a character
        # image.
        if references and self.spec.max_reference_images:
            body["subject_reference"] = [{"type": "character", "image_file": references[0]}]
        result = await self.request("POST", "/image_generation", body)
        return result["data"]["image_urls"][0]
