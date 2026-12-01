# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Create immutable-source video versions and resume only their selected shots."""
import hashlib

from app.domain import Stage, uid
from app.domain.errors import Pending
from app.storage.errors import Conflict
from app.server.service.async_io import run_io
from app.server.service.speech_beat_service import canonical_video_prompt
from app.utils.time import now


class VideoRemakeOperations:
    def remake_video(self, id, numbers, shot_id, model_id, resolution, key, session=None,
                     *, ambient_audio=None):
        if not key or len(key) > 150:
            raise ValueError("请提供有效的幂等键")
        signature = {"source_project_id": id, "episode_numbers": numbers, "shot_id": shot_id,
                     "model_id": model_id, "resolution": resolution}
        if ambient_audio is not None:
            signature["ambient_audio"] = ambient_audio
        # Versions use a deterministic identity so a lost response cannot create another paid job.
        version_id = hashlib.sha256(f"video-remake:{id}:{key}".encode()).hexdigest()[:32]
        try:
            existing = self.project(version_id)
        except KeyError:
            existing = None
        if existing:
            if existing.video_remake.get("selection") != signature:
                raise Conflict("同一幂等键不能提交不同重做任务")
            return existing, self.storage.get("jobs", existing.video_remake["job_id"])
        source = self.project(id)
        self.editable(source)
        if source.mode != self.settings.mode:
            raise ValueError("项目运行模式不同，不能混用测试与真实素材")
        if not numbers or len(set(numbers)) != len(numbers) or (shot_id and len(numbers) != 1):
            raise ValueError("请指定不重复的分集；重做单片段须指定一集")
        spec = self.settings.models.get(model_id)
        if not spec or spec.kind != "video":
            raise ValueError("请选择有效的视频模型")
        if ambient_audio is True and not spec.native_audio:
            raise ValueError("所选视频模型不支持生成环境声音，请选择支持声音的视频模型或添加后期音轨")
        if resolution not in spec.resolutions:
            raise ValueError(f"所选模型不支持 {resolution}，可选：{'、'.join(spec.resolutions)}")
        # Do not clone remote work or unresolved text requests into a second billing context.
        if any(cache.get("status") in {"submitting", "invalid", "received"}
               for cache in source.text_cache.values()):
            raise Conflict("原项目还有待核实的文本结果，请先完成恢复")
        for episode in source.episodes:
            unfinished = [s for s in episode.shots if not s.clip]
            self.require_quality_text_results(source, episode, unfinished)
            self.require_narration_text_results(source, episode, unfinished)
            if any(s.remote and not s.clip and (
                    s.remote.get("status") != "failed" or s.remote.get("task_id"))
                   for s in episode.shots):
                raise Conflict("原项目还有未核实的视频请求，请先查看进度或完成恢复")
        targets = []
        for number in numbers:
            episode = self.episode(source, number)
            self.validate_stage(source, Stage.VIDEO, [number])
            selected = [s for s in episode.shots if not shot_id or s.id == shot_id]
            if not selected or any(not s.clip.get("file") for s in selected):
                raise ValueError("重做适用于已保存的视频片段；未完成镜头请使用生成或重试")
            targets.extend(s.id for s in selected)
        project = source.model_copy(deep=True)
        project.id, project.revision = version_id, 0
        project.brief.title = source.brief.title[:108] + "（视频新版本）"
        project.brief.model_overrides["video"] = model_id
        project.brief.resolution = resolution
        if ambient_audio is not None:
            project.brief.delivery.ambient_audio = ambient_audio
        self.settings.validate_brief(project.brief)
        project.reserved_cny, project.ledger = 0, []
        # Reuse completed local text results; unresolved requests were rejected above.
        project.text_cache = {k: {field: value for field, value in cache.items() if field != "billing"}
                              for k, cache in source.text_cache.items() if cache.get("status") == "ready"}
        project.script_draft, project.script_revisions = {}, []
        for episode in project.episodes:
            episode.storyboard_draft = {}
            if episode.script.number in numbers:
                if episode.output.get("file") and not any(
                        output.get("file") == episode.output["file"] for output in episode.output_history):
                    episode.output_history.append(dict(episode.output))
                episode.output, episode.preflight = {}, {}
            for shot in episode.shots:
                if shot.voice.get("status") == "submitting" or shot.voice.get("remote_audio_url") \
                        and not shot.voice.get("file"):
                    raise Conflict("原项目还有待核实或待归档的配音，请先完成恢复")
                for record in (shot.voice, shot.remote, shot.clip):
                    record.pop("billing", None)
                if shot.id in targets:
                    shot.remote, shot.clip, shot.preflight, shot.dialogue_check = {}, {}, {}, {}
                    shot.video_prompt = canonical_video_prompt(project, shot)
                    shot.request = {"_model_id": model_id}
                    # Reject incompatible duration/reference/audio contracts before queuing work.
                    self.choose_shot_video_model(project, shot, model_id)
                    self.validate_speech_plan(project, shot, spec)
        timestamp, job_id = now(), uid()
        payload = {"video_operation": "remake", "shot_ids": targets}
        job = {"id": job_id, "revision": 0, "project_id": version_id, "key": key,
               "stage": Stage.VIDEO.value, "episode_numbers": numbers, "payload": payload,
               "status": "queued", "created_at": timestamp, "updated_at": timestamp,
               "cancel_requested": False, "error": "", "events": [{
                   "at": timestamp, "stage": "video", "message": f"按 {model_id} 重做视频，原作品保留"}]}
        project.video_remake = {"selection": signature, "source_project_id": id,
                               "shot_ids": targets, "episode_numbers": numbers,
                               "job_id": job_id, "created_at": timestamp}
        body = project.model_dump()
        from app.server.service.production_service import artifact_changes
        writes = [("projects", body, None), ("jobs", job, None), ("artifacts", {
            "id": f"{version_id}:0", "revision": 0, "project_id": version_id,
            "project_revision": 0, "base_revision": None, "created_at": timestamp,
            "content": artifact_changes({}, body)}, None)]
        if session:
            revision = session["revision"]
            updated = {**session, "project_id": version_id, "revision": revision + 1,
                       "updated_at": timestamp, "delivery": project.brief.delivery.model_dump()}
            writes.append(("sessions", updated, revision))
            for project_id in (id, version_id):
                link_id = hashlib.sha256(f"{session['id']}:{project_id}".encode()).hexdigest()
                try:
                    self.storage.get("session_projects", link_id)
                except KeyError:
                    writes.append(("session_projects", {"id": link_id, "revision": 0,
                        "session_id": session["id"], "project_id": project_id,
                        "created_at": timestamp}, None))
        # Assert the source revision too: concurrent edits must not create a stale version.
        self.storage.commit(writes, expected_reads=[("projects", id, source.revision)])
        return project, job

    async def execute_video_remake(self, project, job, numbers=None):
        selection = project.video_remake
        numbers, ids = numbers or selection["episode_numbers"], selection["shot_ids"]
        for number in numbers:
            episode = self.episode(project, number)
            for shot in episode.shots:
                if shot.id in ids and not shot.clip and not shot.remote:
                    await self.prepare_shot_video_model(project, shot, job)
        await self.execute({**job, "stage": Stage.VIDEO.value, "episode_numbers": numbers,
                            "_remake_step": True,
                            "payload": {"video_operation": "generate", "shot_ids": ids}})
        project = await run_io(self.project, project.id)
        if any(not s.clip for e in project.episodes if e.script.number in numbers
               for s in e.shots if s.id in ids):
            raise Pending("重做片段尚未完成")
        exports = [n for n in numbers if all(s.clip for s in self.episode(project, n).shots)]
        if exports:
            await self.execute({**job, "stage": Stage.EDIT.value, "episode_numbers": exports,
                                "_remake_step": True, "payload": {}})
            project = await run_io(self.project, project.id)
            if any(not self.episode(project, n).output
                   or self.episode(project, n).preflight.get("export_issue") for n in exports):
                raise ValueError("新片段已保存，成片合成尚未完成；请查看合成问题后重新合成")
        else:
            await run_io(self.checkpoint, job, "重做片段已保存；本集其他片段完成后可合成成片")
