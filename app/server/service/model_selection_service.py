# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Apply explicit model selections to future production while retaining submitted tasks."""
from app.storage.errors import Conflict


class ModelSelectionOperations:
    def apply_model_selection(self, project, overrides, generation=None):
        generation = dict(generation or {})
        fixed = {"shot_seconds", "ratio", "image_size", "native_audio", "voiceover", "content_language"}
        if any(getattr(project.brief, key) != value for key, value in generation.items() if key in fixed):
            raise Conflict("项目创建后画幅、时长和声音方案固定，请新建会话调整")
        values = {**project.brief.model_dump(), **generation, "model_overrides": dict(overrides)}
        video_id = overrides.get("video")
        video = self.settings.models.get(video_id)
        if video and values["resolution"] not in video.resolutions:
            if "resolution" in generation:
                raise ValueError(f"所选视频模型 {video_id} 不支持分辨率 {values['resolution']}；"
                                 f"可选：{'、'.join(video.resolutions)}")
            values["resolution"] = "720p" if "720p" in video.resolutions else video.resolutions[0]
        speech = self.settings.models.get(overrides.get("speech"))
        if (speech and overrides.get("speech") != project.brief.model_overrides.get("speech")
                and "voice_id" not in generation and values["voice_id"]
                and values["voice_id"] not in (speech.voice_ids or [speech.voice_id])):
            values["voice_id"] = None
        candidate = type(project.brief).model_validate(values)
        self.settings.validate_brief(candidate)
        if candidate == project.brief:
            return False
        self.editable(project)
        video_changed = (candidate.model_overrides.get("video"), candidate.resolution) != (
            project.brief.model_overrides.get("video"), project.brief.resolution)
        video_changed = video_changed or candidate.delivery.ambient_audio != project.brief.delivery.ambient_audio
        delivery_changed = candidate.delivery.subtitles != project.brief.delivery.subtitles
        if project.brief.voiceover:
            self.apply_narration_voice_configuration(project, candidate)
        elif project.brief.voice_id != candidate.voice_id:
            raise Conflict("原声项目不能通过后期配音设置替换对白")
        project.brief = candidate
        for episode in project.episodes:
            if video_changed:
                for shot in episode.shots:
                    if not shot.remote and not shot.clip:
                        # The saved draft remains recoverable; the common preflight and dispatch
                        # paths rebuild it with the selected model before any paid submission.
                        shot.preflight = {}
                episode.preflight = {}
            if delivery_changed:
                self.mark_export_pending(episode)
        return True
