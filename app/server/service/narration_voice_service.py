"""Same-project narration voice changes with validated provider controls."""
from app.domain import NarrationVoiceUpdate
from app.domain.narration import needs_voice
from app.domain.speech import NarrationVoiceOptions
from app.model.spec import ModelSpec


class NarrationVoiceOperations:
    def narration_spec(self, brief):
        model_id, spec = self.settings.choose("speech", brief)
        overrides = brief.narration_voice.model_dump(exclude_none=True)
        settings = {key: value for key, value in overrides.items() if key != "instructions"}
        instructions = overrides.get("instructions", spec.speech_instructions)
        if instructions and spec.provider != "cosyvoice":
            raise ValueError("当前配音模型不支持风格指令，请选择支持指令的模型或调整音色、音调和语速")
        effective = ModelSpec.model_validate({
            **spec.model_dump(), "voice_setting": {**spec.voice_setting.model_dump(), **settings},
            "speech_instructions": instructions})
        return model_id, effective

    def narration_voices(self, id):
        project = self.project(id)
        current_id, current = self.narration_spec(project.brief)
        models = []
        for model_id, spec in self.settings.models.items():
            if spec.kind != "speech" or (self.settings.mode == "real" and (
                    not self.settings.configured(spec) or spec.unit_price <= 0)):
                continue
            models.append({"model_code": model_id, "voice_ids": spec.voice_ids or [spec.voice_id],
                "voice_names": spec.voice_names,
                "default_voice_id": spec.voice_id, "controls": {
                    "speed": spec.provider != "qwen-tts", "pitch": spec.provider != "qwen-tts",
                    "vol": spec.provider != "qwen-tts", "instructions": spec.provider == "cosyvoice"},
                "unit_price": spec.unit_price})
        return {"project_id": id, "model_code": current_id,
                "preserve_original_audio": project.brief.preserve_original_audio,
                "voice_id": project.brief.voice_id or current.voice_id,
                "settings": current.voice_setting.model_dump(), "instructions": current.speech_instructions,
                "models": models, "notice": "只能选择已配置的音色与控制项；降低音调不能保证沙哑质感，需试听。"}

    def configure_narration_voice(self, id, request):
        request = NarrationVoiceUpdate.model_validate(request)
        project = self.project(id)
        self.editable(project)
        if not project.brief.voiceover or project.brief.native_audio:
            raise ValueError("此入口修改后期旁白配音，不能替换原生视频对白")
        candidate = project.brief.model_copy(deep=True)
        if request.model_code is not None:
            candidate.model_overrides["speech"] = request.model_code
            if "voice_id" not in request.model_fields_set:
                candidate.voice_id = None
        if "voice_id" in request.model_fields_set:
            candidate.voice_id = request.voice_id
        options = candidate.narration_voice.model_dump()
        for key in NarrationVoiceOptions.model_fields:
            if key in request.model_fields_set:
                options[key] = getattr(request, key)
        candidate.narration_voice = NarrationVoiceOptions.model_validate(options)
        if request.preserve_original_audio is not None:
            candidate.preserve_original_audio = request.preserve_original_audio
        changed = self.apply_narration_voice_configuration(project, candidate, request.regenerate)
        if changed:
            self.save(project)
        return project

    def apply_narration_voice_configuration(self, project, candidate, regenerate=False):
        """Validate before mutating, shared by tools and chat option updates; caller saves once."""
        new_id, effective = self.narration_spec(candidate)
        if candidate.voice_id and candidate.voice_id not in (effective.voice_ids or [effective.voice_id]):
            raise ValueError("请从已配置的音色中选择，不能使用未知音色编号")
        old_id, original = self.narration_spec(project.brief)
        changed = (new_id, candidate.voice_id or effective.voice_id, effective) != (
            old_id, project.brief.voice_id or original.voice_id, original)
        mix_changed = candidate.preserve_original_audio != project.brief.preserve_original_audio
        if changed or regenerate:
            targets = [(e, s) for e in project.episodes for s in e.shots if needs_voice(s, project.brief)]
            if any(s.voice.get("status") == "submitting" for _, s in targets):
                raise ValueError("配音提交结果待核实，请先核实后再修改声音")
            if not targets and regenerate:
                raise ValueError("尚无旁白文本，请先写入镜头旁白再重新配音")
            project.brief = candidate
            for episode, shot in targets:
                shot.voice = {}
                shot.narration_timing.pop("audio_issue", None)
                shot.preflight = {}
                episode.preflight = {}
                self.mark_export_pending(episode)
        if mix_changed:
            project.brief = candidate
            for episode in project.episodes:
                if episode.shots:
                    self.mark_export_pending(episode)
        return bool(changed or regenerate or mix_changed)
