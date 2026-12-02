# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""导出前检查声音来源与原声字幕缓存；不重新生成视频。

Check audio sources and native subtitle caches before export without regenerating video.
"""
from app.domain.narration import audio_source, needs_voice
from app.server.service.async_io import run_io
import hashlib
import json
from app.domain.commands import Cue


class AudioExportOperations:
    @staticmethod
    def export_fingerprint(project, episode):
        from app.media.subtitle_layout import VERSION

        def normalize(value):
            # JSON 组件存储复用 Python 相等的 7 与 7.0；它们必须得到同一输入指纹。
            # JSON component storage treats Python-equal 7 and 7.0 alike; they must have the same input
            # fingerprint.
            if isinstance(value, float) and value.is_integer():
                return int(value)
            if isinstance(value, dict):
                return {key: normalize(item) for key, item in value.items()}
            if isinstance(value, list):
                return [normalize(item) for item in value]
            return value
        content = {"audio_mix_version": 4, "subtitle_coverage_version": 1, "brief": project.brief.model_dump(),
                   "postproduction": episode.postproduction, "shots": [
            {**shot.model_dump(include={"id", "duration", "narration", "narration_start", "audio_source",
                                       "speech_plan", "clip", "voice", "dialogue_check"}),
             **({"subtitle_cues": [c.model_dump() for c in shot.subtitle_cues]} if shot.subtitle_cues else {})}
            for shot in episode.shots]}
        if project.brief.delivery.subtitles == "bilingual":
            content["subtitle_layout_version"] = VERSION
        return hashlib.sha256(json.dumps(normalize(content), ensure_ascii=False, sort_keys=True).encode()).hexdigest()

    async def prepare_export_audio(self, project, episode):
        issues = []
        if any(audio_source(shot, project.brief) == "voiceover" for shot in episode.shots) \
                and not any(shot.narration.strip() or shot.subtitle_cues for shot in episode.shots):
            issues.append({
                "kind": "narration", "blocking": False,
                "message": "本集开启了后期配音，但所有镜头的旁白文本为空。"
                           "如需旁白，请填写镜头旁白后重新合成"
                           + ("；当前也没有旁白字幕可生成" if project.brief.delivery.subtitles != "none" else ""),
            })
        for shot in episode.shots:
            await self.audit_native_dialogue(project, shot)
            if shot.dialogue_check.get("status") == "review":
                issues.append({"shot_id": shot.id, "order": shot.order, "kind": "native_dialogue",
                               "message": "；".join(shot.dialogue_check.get("issues", [])), "blocking": False})
        for shot in episode.shots:
            if needs_voice(shot, project.brief):
                try:
                    # 缺少配音先补齐；轻微超时调速，已有音频不重复请求。
                    # Fill missing narration first, adjust speed for minor overruns and never request existing audio
                    # again.
                    await self.prepare_voice_timing(project, shot)
                except Exception as error:
                    issues.append({"shot_id": shot.id, "order": shot.order, "kind": "voice",
                                   "message": self.failure_message(project, error, shot_id=shot.id, stage="voice"), "blocking": True})
                    continue
            if audio_source(shot, project.brief) not in {"native", "native_then_voiceover"} \
                    or project.brief.delivery.subtitles == "none":
                continue
            try:
                if project.brief.delivery.subtitles != "zh":
                    raise ValueError("原声翻译字幕尚未逐句校准，本镜预览暂不显示字幕")
                path = await self.media.path_async(shot.clip["file"])
                record = shot.clip.get("transcription", {})
                cutoff = shot.narration_start if audio_source(shot, project.brief) == "native_then_voiceover" else shot.duration
                # 人工校准的历史 cue 继续可用；自动识别缓存必须对应当前原片。
                # Retain manually calibrated legacy cues; automatic recognition caches must match the current
                # original clip.
                if "subtitle_cues" in shot.clip and not record:
                    cues = shot.clip["subtitle_cues"]
                else:
                    digest = await run_io(self.transcriber.fingerprint, path)
                    if record.get("status") == "ready" and record.get("sha256") == digest \
                            and record.get("seconds") == cutoff:
                        cues = shot.clip.get("subtitle_cues", [])
                    else:
                        # 同一核对结果可供预览；对白差异仍保持 review。
                        # Reuse the same audit result for preview; dialogue discrepancies remain in review.
                        check = shot.dialogue_check
                        if check.get("sha256") == digest and "cues" in check:
                            cues = [c for c in check["cues"] if c["end"] <= cutoff]
                        elif check.get("sha256") == digest and check.get("status") == "review":
                            raise ValueError("本镜原声识别未完成，预览暂不显示字幕；可局部重查或校准")
                        else:
                            cues = await run_io(self.transcriber.transcribe, path, cutoff)
                        shot.clip["subtitle_cues"] = cues
                        shot.clip["transcription"] = {"status": "ready", "sha256": digest,
                                                      "seconds": cutoff, "model": self.transcriber.model_name,
                                                      "alignment": "asr_word_timestamps"}
                        await run_io(self.save, project)
                previous = 0
                for raw in cues:
                    cue = Cue.model_validate(raw)
                    if cue.start < previous or cue.end > cutoff:
                        raise ValueError("本镜字幕时间轴越界或重叠，请校准")
                    previous = cue.end
            except Exception as error:
                issues.append({"shot_id": shot.id, "order": shot.order, "kind": "subtitle",
                               "message": self.failure_message(project, error, shot_id=shot.id, stage="subtitles"), "blocking": False})
        return issues
