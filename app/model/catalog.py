# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""模型目录选择与公开能力视图，独立于配置来源。

Model catalog selection and public capability views independent of configuration sources.
"""
import os
from app.model.provenance import portrait_image_model
from app.domain.narration import generated_audio


class ModelCatalog:
    @staticmethod
    def configured(spec):
        return bool(os.getenv(spec.key_env)) and all(os.getenv(name) for name in spec.required_env)

    def __init__(self, models, mode="mock", default_models=None):
        self.models = models
        self.mode = mode
        self.default_models = dict(default_models or {})
        for kind, model_id in self.default_models.items():
            if kind not in {"text", "image", "video", "speech"}:
                raise ValueError(f"未知默认模型类型：{kind}")
            if model_id not in models or models[model_id].kind != kind:
                raise ValueError(f"默认 {kind} 模型 {model_id} 不存在或能力不匹配")

    def preferred_choice(self, choices):
        # 先筛选密钥、价格与能力，再从可用模型中应用默认偏好。
        # Filter credentials, prices and capabilities before applying default preferences among available
        # models.
        defaults = getattr(self, "default_models", {})
        return min(choices, key=lambda item: (
            item[0] != defaults.get(item[1].kind), item[1].unit_price, item[0]))

    def choose(self, kind, brief):
        override = brief.model_overrides.get(kind)
        choices = [(k, v) for k, v in self.models.items() if v.kind == kind]
        if kind in {"image", "video"}:
            choices = [(k, v) for k, v in choices if brief.ratio in v.aspect_ratios]
        if kind == "image":
            choices = [(k, v) for k, v in choices if self.image_supported(v, brief)]
        if kind == "speech" and brief.voice_id:
            choices = [(k, v) for k, v in choices if not v.voice_ids or brief.voice_id in v.voice_ids]
        if kind == "video":
            choices = [(k, v) for k, v in choices if brief.shot_seconds in v.durations
                       and brief.resolution in v.resolutions and (not brief.native_audio or v.native_audio)]
        if override:
            choices = [(k, v) for k, v in choices if k == override]
        if self.mode == "real":
            choices = [(k, v) for k, v in choices if self.configured(v) and v.unit_price > 0]
        if not choices:
            raise ValueError(f"{kind} 无可用模型：检查密钥、正数价格、画幅、时长、分辨率及能力配置")
        if kind == "video":
            return min(choices, key=lambda item: (
                item[0] != self.default_models.get(kind),
                item[1].price_for_resolution(brief.resolution, generated_audio(brief, item[1])), item[0]))
        return self.preferred_choice(choices)

    @staticmethod
    def reference_capacity(spec):
        return min(1, spec.max_reference_images) if spec.reference_mode == "first_frame" else spec.max_reference_images

    def video_adaptations(self, brief, preferred=None, *, duration=None):
        """同供应商、同连接、单价不增加的能力适配；项目模型偏好不变。

        Adapt capabilities within the same provider and connection without increasing unit price; retain
        project model preferences.
        """
        if preferred and (preferred not in self.models or self.models[preferred].kind != "video"):
            raise ValueError("原视频模型不存在或类型不匹配，请检查模型配置")
        primary_id, primary = (preferred, self.models[preferred]) if preferred else self.choose("video", brief)
        if self.mode == "real" and (not self.configured(primary) or primary.unit_price <= 0):
            raise ValueError("视频模型未配置密钥或正数价格，请检查模型配置")
        duration = brief.shot_seconds if duration is None else duration
        if brief.model_overrides.get("video"):
            # An explicit choice is a contract, including when the shot cannot fit its capabilities.
            return [(primary_id, primary)]
        price = primary.price_for_resolution(brief.resolution, generated_audio(brief, primary))
        alternatives = []
        for key, spec in self.models.items():
            if (key == primary_id or spec.kind != "video" or spec.provider != primary.provider
                    or spec.base_url != primary.base_url or spec.key_env != primary.key_env
                    or brief.ratio not in spec.aspect_ratios or duration not in spec.durations
                    or brief.resolution not in spec.resolutions or (brief.native_audio and not spec.native_audio)):
                continue
            if self.mode == "real" and (not self.configured(spec) or spec.unit_price <= 0):
                continue
            if spec.price_for_resolution(brief.resolution, generated_audio(brief, spec)) <= price:
                alternatives.append((key, spec))
        return [(primary_id, primary), *sorted(alternatives, key=lambda pair: (
            pair[1].price_for_resolution(brief.resolution, generated_audio(brief, pair[1])), pair[0]))]

    def storyboard_video_constraints(self, brief):
        models = self.video_adaptations(brief)
        return {"preferred_model": models[0][0],
                "max_characters_per_shot": max(self.reference_capacity(spec) for _, spec in models),
                "models": [{"id": key, "reference_mode": spec.reference_mode,
                            "max_reference_images": self.reference_capacity(spec),
                            "max_prompt_chars": spec.max_prompt_chars} for key, spec in models],
                "rule": "人物绑定不得超过参考容量；单首帧优先单人拍法，"
                        "多人镜头仅使用列出的同供应商且单价不增加的兼容模型。"}

    @staticmethod
    def image_supported(spec, brief):
        if spec.provider == "minimax-image":
            return not brief.image_size
        try:
            spec.image_dimensions(brief.ratio, brief.image_size)
            return True
        except ValueError:
            return False

    def validate_brief(self, brief):
        for kind in ("text", "image", "video", "speech"):
            if kind == "speech" and not brief.voiceover:
                continue
            self.choose(kind, brief)

    def public_models(self):
        groups = {}
        for key, spec in self.models.items():
            # 环境变量绑定名不同不影响调用；地址、凭证来源、能力、参数和价格均须相同。
            # Different environment binding names do not affect calls; addresses, credential sources,
            # capabilities, parameters and prices must match.
            identity = spec.model_dump_json(exclude={"model_env", "display_version"})
            groups.setdefault(identity, []).append((key, spec))
        visible = []
        aliases = {}
        for group in groups.values():
            key, spec = self.preferred_choice(group)
            visible.append((key, spec))
            aliases[key] = [other for other, _ in group if other != key]
        return [{"id": k, "aliases": aliases[k], "kind": v.kind, "model": v.model,
                 "version": v.model_version, "unit_price": v.unit_price,
                 "unit_prices_by_resolution": v.unit_prices_by_resolution,
                 "silent_unit_prices_by_resolution": v.silent_unit_prices_by_resolution,
                 "default": k == getattr(self, "default_models", {}).get(v.kind),
                 "configured": self.configured(v), "priced": v.unit_price > 0,
                 "portrait_text_to_image": portrait_image_model(v),
                 "durations": v.durations, "resolutions": v.resolutions,
                 "reference_mode": v.reference_mode, "native_audio": v.native_audio,
                 "supports_vision": v.supports_vision,
                 "aspect_ratios": v.aspect_ratios, "image_sizes": list(v.size_profiles),
                 "sizes_by_ratio": v.sizes_by_ratio, "size_profiles": v.size_profiles,
                 "image_size": v.image_size, "max_reference_images": v.max_reference_images,
                 "voice_id": v.voice_id, "voice_ids": v.voice_ids or [v.voice_id],
                 "voice_names": v.voice_names,
                 "max_speech_chars": v.max_speech_chars,
                 "voice_setting": v.voice_setting.model_dump(), "audio_setting": v.audio_setting.model_dump()}
                for k, v in visible]
