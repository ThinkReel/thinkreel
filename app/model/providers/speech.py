# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from app.model.providers.base import BaseProvider
from app.model.call_logging import logged_model_call
import base64
from urllib.parse import urlparse


class MiniMaxSpeechProvider(BaseProvider):
    @logged_model_call
    async def speech(self, text, voice_id=None):
        if len(text) > self.spec.max_speech_chars:
            raise ValueError("单段语音超过模型长度上限")
        voice_id = voice_id or self.spec.voice_id
        if self.spec.voice_ids and voice_id not in self.spec.voice_ids:
            raise ValueError("语音模型不支持所选音色")
        result = await self.request("POST", "/t2a_v2", {
            "model": self.spec.model, "text": text, "stream": False, "output_format": "hex",
            "voice_setting": {"voice_id": voice_id, **self.spec.voice_setting.model_dump()},
            "audio_setting": self.spec.audio_setting.model_dump()})
        data = result.get("data") or {}
        if not data.get("audio"):
            raise ValueError("供应商未返回语音数据")
        return bytes.fromhex(data["audio"]), result.get("extra_info", {})


class DashScopeSpeechProvider(BaseProvider):
    """非流式 HTTP；URL 结果由制作服务先存档，再下载，下载失败不重提 TTS。

    Non-streaming HTTP; production archives URL results before downloading and does not resubmit TTS
    when downloads fail.
    """
    @logged_model_call
    async def speech(self, text, voice_id=None):
        if len(text) > self.spec.max_speech_chars:
            raise ValueError("单段语音超过模型长度上限")
        voice = voice_id or self.spec.voice_id
        if self.spec.voice_ids and voice not in self.spec.voice_ids:
            raise ValueError("语音模型不支持所选音色")
        body = {"text": text, "voice": voice}
        if self.spec.provider == "qwen-tts":
            body["language_type"] = self.spec.speech_language
            path = "/services/aigc/multimodal-generation/generation"
        else:
            body.update(format=self.spec.audio_setting.format, sample_rate=self.spec.audio_setting.sample_rate,
                        rate=self.spec.voice_setting.speed, volume=round(self.spec.voice_setting.vol * 50),
                        pitch=2 ** (self.spec.voice_setting.pitch / 12))
            if self.spec.speech_instructions:
                body["instruction"] = self.spec.speech_instructions
            path = "/services/audio/tts/SpeechSynthesizer"
        result = await self.request("POST", path, {"model": self.spec.model, "input": body})
        output = result.get("output")
        audio = output.get("audio") if isinstance(output, dict) else None
        if not isinstance(audio, dict):
            raise ValueError("供应商未返回语音数据")
        info = {"characters": (result.get("usage") or {}).get("characters"),
                "request_id": result.get("request_id")}
        if audio.get("data"):
            data = base64.b64decode(audio["data"], validate=True)
            if not data:
                raise ValueError("供应商返回空语音")
            return data, info
        url = audio.get("url")
        if not isinstance(url, str) or urlparse(url).scheme not in {"http", "https"}:
            raise ValueError("供应商未返回有效语音地址")
        # 官方 OSS 示例返回 HTTP；只用 HTTPS 下载，并由媒体层检查地址与每跳重定向。
        # Official OSS examples return HTTP URLs; download over HTTPS only, with the media layer
        # validating every redirect hop.
        info["remote_audio_url"] = "https://" + url.split("://", 1)[1]
        return b"", info
