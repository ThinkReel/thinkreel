"""Same-project narration voice changes with validated provider controls."""
from app.domain import NarrationVoiceUpdate
from app.domain.narration import needs_voice
from app.domain.speech import NarrationVoiceOptions
from app.model.spec import ModelSpec
import re


def child_voice_cue(shot):
    """Require an authored voice cue; merely showing a child is insufficient."""
    return bool(re.search(
        r"童声|男童.{0,6}(?:声音|声线|画外音|说|喊)|女童.{0,6}(?:声音|声线|画外音|说|喊)"
        r"|孩子.{0,6}(?:声音|声线|画外音|说|喊)|(?:child|boy|girl).{0,12}voice",
        "；".join((shot.beat, shot.visual, shot.sound)), re.I))


class NarrationVoiceOperations:
    def restore_authored_speech_identity(self, project, episode, shot):
        """Restore one explicitly authored child off-screen line, never infer new dialogue."""
        from app.server.service.speech_plan_service import spoken_text

        if (shot.clip or shot.remote or shot.voice.get("status") == "submitting"
                or project.brief.native_audio or not needs_voice(shot, project.brief)
                or not child_voice_cue(shot) or not shot.speech_plan or len(shot.speech_plan) != 1):
            return False
        line = shot.speech_plan[0]
        if line.source != "voiceover" or line.speaker != "narrator" or line.delivery != "narration":
            return False
        # Both the confirmed script and this shot must explicitly request a child voice.
        authored = False
        for clause in episode.script.script.splitlines():
            parts = re.split(r"[：:]", clause, maxsplit=1)
            if (len(parts) == 2
                    and re.search(r"童声|(?:child|boy|girl).{0,12}voice", parts[0], re.I)
                    and not re.search(r"无童声|(?:不要|禁止|不用|不使用).{0,8}童声|no child voice",
                                      parts[0], re.I)
                    and spoken_text(line.text) == spoken_text(parts[1])):
                authored = True
                break
        characters = [a for a in project.assets if a.kind == "character" and a.id in shot.asset_ids
                      and re.search(r"男孩|女孩|男童|女童|少年|儿童|孩子|儿子|女儿|\b(?:boy|girl|child)\b",
                                    a.name, re.I)]
        if not authored or len(characters) != 1:
            return False
        candidate = shot.model_copy(deep=True)
        candidate.speech_plan = [line.model_copy(update={
            "speaker": characters[0].id, "delivery": "off_screen"})]
        candidate.visual = candidate.visual.replace("画外旁白", "画外童声").replace("旁白已落", "童声已落")
        self.validate_storyboard_speech(project, episode, [candidate])
        shot.speech_plan = candidate.speech_plan
        shot.visual = candidate.visual
        from app.server.service.speech_beat_service import canonical_video_prompt
        shot.video_prompt = canonical_video_prompt(project, shot)
        self.invalidate_shot_voice(episode, shot)
        return True

    def narration_spec(self, brief, shot=None):
        # #region debug-point A:speech-selection
        if __import__("os").environ.get("THINKREEL_SPEECH_DEBUG"):
            exec("try:\n import urllib.request, json, os\n urllib.request.urlopen(urllib.request.Request(os.environ['THINKREEL_SPEECH_DEBUG'],data=json.dumps({'sessionId':'speech-identity','runId':os.environ.get('THINKREEL_DEBUG_RUN','pre-fix'),'hypothesisId':'A','msg':'[DEBUG] resolve speech voice','data':{'voice_id':brief.voice_id,'model_code':brief.model_overrides.get('speech')}}).encode(),headers={'Content-Type':'application/json'}),timeout=.3).close()\nexcept Exception: pass")
        # #endregion
        if shot and shot.voice_config:
            brief = brief.model_copy(deep=True)
            config = shot.voice_config
            if config.model_code:
                brief.model_overrides["speech"] = config.model_code
                brief.voice_id = None
                brief.narration_voice = NarrationVoiceOptions()
            if config.voice_id:
                brief.voice_id = config.voice_id
            brief.narration_voice = NarrationVoiceOptions.model_validate({
                **brief.narration_voice.model_dump(), **config.model_dump(exclude_none=True,
                    exclude={"model_code", "voice_id"})})
        model_id, spec = self.settings.choose("speech", brief)
        overrides = brief.narration_voice.model_dump(exclude_none=True)
        settings = {key: value for key, value in overrides.items() if key != "instructions"}
        instructions = overrides.get("instructions", spec.speech_instructions)
        if instructions and spec.provider != "cosyvoice":
            raise ValueError("当前配音模型不支持风格指令，请选择支持指令的模型或调整音色、音调和语速")
        if spec.provider == "qwen-tts" and settings:
            raise ValueError("当前配音模型不支持语速、音量和音调调节")
        voice_id = brief.voice_id or spec.voice_id
        if shot and not (shot.voice_config and shot.voice_config.voice_id) and child_voice_cue(shot):
            candidates = [voice for voice in spec.voice_ids if re.search(
                r"男童|女童|童声|儿童|\bchild(?:ren)?\b|\bkid\b|\b(?:little|young) (?:boy|girl)\b",
                spec.voice_names.get(voice, ""), re.I)
                or (voice in {"clever_boy", "cute_boy", "lovely_girl"} and voice in spec.voice_ids)]
            cue = "；".join((shot.beat, shot.visual, shot.sound))
            if re.search(r"男童|男孩|儿子|boy", cue, re.I):
                candidates = [v for v in candidates if re.search(
                    r"男童|boy", spec.voice_names.get(v, "") + " " + v, re.I)]
            elif re.search(r"女童|女孩|女儿|girl", cue, re.I):
                candidates = [v for v in candidates if re.search(
                    r"女童|girl", spec.voice_names.get(v, "") + " " + v, re.I)]
            if candidates:
                voice_id = candidates[0]
        if voice_id not in (spec.voice_ids or [spec.voice_id]):
            raise ValueError("请从已配置的音色中选择，不能使用未知音色编号")
        effective = ModelSpec.model_validate({
            **spec.model_dump(), "voice_setting": {**spec.voice_setting.model_dump(), **settings},
            "speech_instructions": instructions, "voice_id": voice_id})
        # #region debug-point A:effective-speech-selection
        if __import__("os").environ.get("THINKREEL_SPEECH_DEBUG"):
            exec("try:\n import urllib.request, json, os\n urllib.request.urlopen(urllib.request.Request(os.environ['THINKREEL_SPEECH_DEBUG'],data=json.dumps({'sessionId':'speech-identity','runId':os.environ.get('THINKREEL_DEBUG_RUN','post-fix'),'hypothesisId':'A','msg':'[DEBUG] effective speech voice','data':{'shot_id':shot.id if shot else None,'voice_id':voice_id,'voice_name':spec.voice_names.get(voice_id),'model_code':model_id}}).encode(),headers={'Content-Type':'application/json'}),timeout=.3).close()\nexcept Exception: pass")
        # #endregion
        return model_id, effective

    def narration_voices(self, id, number=None, shot_id=None):
        project = self.project(id)
        shot = next((s for s in self.episode(project, number).shots if s.id == shot_id), None) if number else None
        if number and shot is None:
            raise ValueError("镜头不存在")
        current_id, current = self.narration_spec(project.brief, shot)
        models = []
        for model_id, spec in self.settings.models.items():
            if spec.kind != "speech" or (self.settings.mode == "real" and (
                    not self.settings.configured(spec) or spec.unit_price <= 0)):
                continue
            models.append({"model_code": model_id, "voice_ids": spec.voice_ids or [spec.voice_id],
                "model": spec.model,
                "voice_names": spec.voice_names,
                "default_voice_id": spec.voice_id, "controls": {
                    "speed": spec.provider != "qwen-tts", "pitch": spec.provider != "qwen-tts",
                    "vol": spec.provider != "qwen-tts", "instructions": spec.provider == "cosyvoice"},
                "unit_price": spec.unit_price})
        return {"project_id": id, "model_code": current_id,
                "preserve_original_audio": project.brief.preserve_original_audio,
                "voice_id": current.voice_id,
                "settings": current.voice_setting.model_dump(), "instructions": current.speech_instructions,
                "models": models, "notice": "只能选择已配置的音色与控制项；降低音调不能保证沙哑质感，需试听。"}

    def configure_shot_voice(self, id, number, shot_id, request):
        from app.domain.speech import ShotVoiceConfig
        request = NarrationVoiceUpdate.model_validate(request)
        project = self.project(id)
        self.editable(project)
        episode = self.episode(project, number)
        shot = next((s for s in episode.shots if s.id == shot_id), None)
        if shot is None:
            raise ValueError("镜头不存在")
        if not needs_voice(shot, project.brief) or project.brief.native_audio:
            raise ValueError("此镜头未使用后期配音，原生对白请修改分镜声音方案")
        if "preserve_original_audio" in request.model_fields_set:
            raise ValueError("原声混合属于项目设置，请使用项目声音入口")
        candidate = shot.model_copy(deep=True)
        options = candidate.voice_config.model_dump() if candidate.voice_config else {}
        if request.model_code and request.model_code != options.get("model_code"):
            options = {"model_code": request.model_code}
        options.update(request.model_dump(include=request.model_fields_set - {"regenerate"}))
        candidate.voice_config = ShotVoiceConfig.model_validate(options)
        _, effective = self.narration_spec(project.brief, candidate)
        fingerprint = self.voice_fingerprint(project, candidate)
        changed = fingerprint != self.voice_fingerprint(project, shot)
        if shot.voice.get("input_fingerprint") and shot.voice["input_fingerprint"] != fingerprint:
            changed = True
        elif shot.voice and not shot.voice.get("input_fingerprint") and child_voice_cue(shot):
            changed = changed or effective.voice_id != self.narration_spec(project.brief)[1].voice_id
        if (changed or request.regenerate) and shot.voice.get("status") == "submitting":
            raise ValueError("配音提交结果待核实，请先核实后再修改声音")
        shot.voice_config = candidate.voice_config
        if changed or request.regenerate:
            self.invalidate_shot_voice(episode, shot)
        self.save(project)
        return project

    def invalidate_shot_voice(self, episode, shot):
        if shot.voice:
            shot.voice_history.append(dict(shot.voice))
        shot.voice = {}
        shot.narration_timing = {key: value for key, value in shot.narration_timing.items()
                                if key not in {"actual_seconds", "actual_status", "audio_issue", "automatic_repair", "cue",
                                               "preparation_status"}}
        shot.speech_beats = []
        shot.preflight = {}
        episode.preflight = {}
        self.mark_export_pending(episode)

    def refresh_shot_voice_identity(self, project, episode, shot):
        """Migrate completed adult audio only for an explicit child voice cue."""
        if not needs_voice(shot, project.brief) or not child_voice_cue(shot):
            return
        if shot.voice.get("status") == "submitting":
            return
        _, spec = self.narration_spec(project.brief, shot)
        fingerprint = shot.voice.get("input_fingerprint")
        if shot.voice and fingerprint and fingerprint != self.voice_fingerprint(project, shot):
            self.invalidate_shot_voice(episode, shot)
        elif shot.voice and not fingerprint:
            _, original = self.narration_spec(project.brief)
            if spec.voice_id != original.voice_id:
                self.invalidate_shot_voice(episode, shot)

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
