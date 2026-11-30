# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""视频付费提交前的质量门禁；不修改已确认剧情，不影响原任务查询。

Quality gate before paid video submission; preserve confirmed plots and existing task queries.
"""
import hashlib
import json
import math
import base64
import mimetypes

from app.domain.narration import AUDIO_TOLERANCE_SECONDS, estimate_narration, narration_cue, voice_window, needs_voice
from app.domain.errors import Pending
from app.model.providers.factory import create_provider as Provider
from app.server.service.async_io import run_io
from app.utils.time import now
from app.server.service.speech_beat_service import ensure_speech_beats, canonical_video_prompt


class ProductionPreflightOperations:
    def preflight_fingerprint(self, project, episode, shot):
        spec = self.settings.models[shot.request["_model_id"]]
        speech = self.settings.choose("speech", project.brief)[1] if project.brief.voiceover else None
        fields = {"id", "order", "duration", "visual", "camera", "start_state", "end_state", "continuity", "beat", "narration",
                  "sound", "audio_source", "narration_start", "speech_plan", "speech_beats", "asset_ids", "asset_variants", "video_prompt"}
        content = {"version": 2, "brief": project.brief.model_dump(), "mode": self.settings.mode,
                   "script": episode.script.model_dump(), "approved": episode.storyboard_approved,
                   "shots": [s.model_dump(include=fields) for s in episode.shots],
                   "assets": [a.model_dump() for a in project.assets],
                   "model": spec.model_dump(), "speech": speech.model_dump() if speech else None,
                   "shot": shot.id, "voice": shot.voice}
        return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    async def build_shot_video(self, project, shot, prompt=None, model_id=None, validate_references=True,
                               continuity_frame=False, submission=False):
        """所有调用阶段采用同一参考顺序，并补充供应商角色标识。

        Use the same reference order at every call stage and add provider character identifiers.
        """
        model_id = model_id or shot.request["_model_id"]
        spec = self.settings.models[model_id]
        if validate_references or spec.provider == "wan":
            urls, ids = await self.video_references(project, shot, model_id=model_id, submission=submission)
        else:
            references = [self.asset(project, aid).variants[shot.asset_variants[aid]]
                          if aid in shot.asset_variants else self.asset(project, aid).reference
                          for aid in shot.asset_ids]
            urls = [url for ref in references if (url := await run_io(self.media.remote_url, ref))]
            if self.settings.mode == "real" and not urls:
                raise ValueError("图生视频模型需要有效参考图片 URL")
        provider = Provider(spec)
        if continuity_frame and shot.continuity == "continue" and spec.reference_mode == "first_frame":
            episode = next(e for e in project.episodes if any(s.id == shot.id for s in e.shots))
            previous = next((s for s in episode.shots if s.order == shot.order - 1), None)
            if not previous:
                raise ValueError("首镜不能延续上一镜尾帧，请将 continuity 设为 cut")
            if not previous.clip.get("file"):
                raise Pending(f"镜头 {shot.order} 等待上一镜完成，以实际尾帧承接动作")
            frame = previous.clip.get("continuity_frame")
            if not frame:
                frame = await self.media.last_frame(previous.clip["file"], previous.duration)
                previous.clip["continuity_frame"] = frame
                await run_io(self.save, project)
            url = await self.video_reference_input(spec, frame, submission=submission)
            if not url:
                raise ValueError("上一镜尾帧尚无可用参考 URL，请恢复媒体云归档后继续")
            urls = [url]
        prompt = shot.video_prompt if prompt is None else prompt
        prompt = self.compile_speech_prompt(project, shot, spec, prompt)
        if spec.provider == "wan" and spec.reference_mode == "reference_images":
            mapping = "；".join(f"{provider.reference_label(i)}对应{self.asset(project, aid).name}"
                               for i, aid in enumerate(ids, 1))
            prompt = "参考素材对应关系：" + mapping + "。\n" + prompt
        request = provider.build_video(prompt, urls, project.brief, shot.duration)
        if submission and spec.provider == "minimax-video" and len(json.dumps(request).encode()) > 64 * 1024 * 1024:
            raise ValueError("参考图片过大，无法直接传入，请配置媒体云归档后继续")
        return request

    async def video_reference_input(self, spec, record, *, submission=False):
        """MiniMax 提交时传本地图片；二进制不进入项目快照或文本审稿。

        MiniMax submits local images; binaries stay out of project snapshots and text reviews.
        """
        if submission and spec.provider == "minimax-video" and record.get("file"):
            path = await self.media.path_async(record["file"])
            if path.is_file():
                mime = mimetypes.guess_type(path.name)[0]
                if mime not in {"image/png", "image/jpeg", "image/webp", "image/heic", "image/heif"}:
                    raise ValueError("参考图片格式不支持直接传入，请使用 PNG、JPEG 或 WebP")
                if path.stat().st_size > 30 * 1024 * 1024:
                    raise ValueError("参考图片过大，无法直接传入，请配置媒体云归档后继续")
                content = await run_io(path.read_bytes)
                if record.get("sha256") and hashlib.sha256(content).hexdigest() != record["sha256"]:
                    raise ValueError("参考图片文件校验失败，请恢复已确认的原图")
                return f"data:{mime};base64," + base64.b64encode(content).decode("ascii")
        return await run_io(self.media.remote_url, record)

    async def video_references(self, project, shot, model_id=None, *, submission=False):
        """人物主参考优先；容量不足不让供应商静默截掉人物。

        Prioritize main character references; never let providers silently truncate characters when
        capacity is insufficient.
        """
        spec = self.settings.models[model_id or shot.request["_model_id"]]
        assets = [self.asset(project, aid) for aid in shot.asset_ids]
        characters = [a for a in assets if a.kind == "character"]
        capacity = min(1, spec.max_reference_images) if spec.reference_mode == "first_frame" else spec.max_reference_images
        if len(characters) > capacity:
            raise ValueError(f"模型只能接收 {capacity} 张参考，本镜有 {len(characters)} 个人物；"
                             "请用「优化并继续」调整为单人反打拍法，或选择支持全部人物参考的模型")
        records = []
        # 多参考模型保留每个人的已确认主图，再添加已绑定变体和场景。
        # Multi-reference models retain each character's confirmed main image, then add bound variants and
        # scenes.
        if spec.reference_mode == "reference_images":
            records.extend((a.id, a.reference) for a in characters)
        for asset in characters + [a for a in assets if a.kind != "character"]:
            # 万相按素材编号定义主体；同一人物的变体不能占用另一个角色编号。
            # Wan defines subjects by asset number; variants of one character must not occupy another
            # character's number.
            if spec.provider == "wan" and spec.reference_mode == "reference_images" and asset.kind == "character":
                continue
            index = shot.asset_variants.get(asset.id)
            record = asset.variants[index] if index is not None else asset.reference
            if not any(record == saved for _, saved in records):
                records.append((asset.id, record))
        urls, ids = [], []
        for aid, record in records[:capacity]:
            if self.settings.mode == "mock":
                url = "https://offline.invalid/reference/" + aid
            else:
                url = await self.video_reference_input(spec, record, submission=submission)
            if not url:
                raise ValueError(f"素材 {self.asset(project, aid).name} 缺少有效参考图，请恢复素材后再生成")
            urls.append(url)
            ids.append(aid)
        if not urls:
            raise ValueError("图生视频需要有效参考图片")
        return urls, ids

    async def prepare_voice_timing(self, project, shot):
        if shot.voice.get("input_fingerprint") and (
                shot.voice["input_fingerprint"] != self.voice_fingerprint(project, shot)):
            raise ValueError("配音台词或音色配置已改变，请重新审阅并生成对应配音")
        await self.voice(project, shot)
        seconds = shot.voice["seconds"]
        window = voice_window(shot)
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("配音时长无效，请检查原音频")
        if seconds > window + AUDIO_TOLERANCE_SECONDS:
            speed = seconds / max(window - 0.05, 0.01)
            if speed > 1.15 or shot.voice.get("original_audio"):
                raise ValueError(f"配音实测 {seconds:.2f} 秒，超过镜头可用的 {window:.2f} 秒；"
                                 "无法在 15% 调速内完整容纳，请缩短本镜旁白或重新审阅镜头安排")
            original = dict(shot.voice)
            path = await self.media.path_async(original["file"])
            output = self.media.new(".wav")
            await self.media.run("-i", path, "-vn", "-af", f"atempo={speed:.8f}", output)
            artifact = await run_io(self.media.artifact, output)
            shot.voice.update(artifact, original_audio=original, speed_adjustment=round(speed, 6))
            await run_io(self.save, project)
            if await self.measure_voice(project, shot):
                raise ValueError("调速后的配音仍超时，请审阅本镜旁白；原音频已保留")
        cue = narration_cue(shot.narration, window, shot.voice["seconds"])
        path = await self.media.path_async(shot.voice["file"])
        start, end = await self.media.speech_span(path, shot.voice["seconds"], mock=shot.voice.get("mock", False))
        cue.update(start=shot.narration_start + start, end=min(shot.narration_start + end, shot.duration))
        shot.narration_timing["cue"] = cue
        ensure_speech_beats(shot)
        await run_io(self.save, project)

    async def production_preflight(self, project, job, selections, strict=True):
        """所有目标集完成检查后才放行；查询中的镜头不进入此流程。

        Allow submission only after checking all target episodes; shots being queried bypass this
        workflow.
        """
        # Check every selected episode before the first paid review or audio call.
        for episode, targets in selections:
            self.require_quality_text_results(project, episode, targets)
            self.require_narration_text_results(project, episode, targets)
        errors = []
        for episode, targets in selections:
            if not targets:
                continue
            await self.recover_reference_quality_patch(project, episode, targets, job)
            await self.prepare_reference_capabilities(project, episode, targets, job)
            # Validate the confirmed audio contract before purchasing narration. Compression may
            # repair timing, but cannot turn an invalid on-screen voiceover into valid dialogue.
            for shot in targets:
                _, spec = self.choose_shot_video_model(project, shot)
                self.validate_speech_plan(project, shot, spec)
            await self.prepare_narrations(project, episode, targets, job)
            reusable = all(s.preflight.get("status") == "passed" and
                           s.preflight.get("fingerprint") == self.preflight_fingerprint(project, episode, s)
                           for s in targets)
            previous_fingerprints = {s.id: s.preflight.get("fingerprint") for s in targets}
            episode.preflight = {"status": "checking", "shot_ids": [s.id for s in targets], "at": now()}
            await run_io(self.save, project)
            for shot in targets:
                await run_io(self.checkpoint, job,
                             f"第 {episode.script.number} 集镜头 {shot.order}：生成前检查配音、字幕与人物参考")
                shot.preflight = {"status": "checking", "issues": [], "warnings": []}
                try:
                    previous_model = shot.request["_model_id"]
                    _, spec = await self.prepare_shot_video_model(project, shot, job)
                    if shot.request["_model_id"] != previous_model:
                        shot.preflight = {"status": "checking", "issues": [], "warnings": [
                            "人物参考已自动适配同供应商多人模型，单价不增加，人物与素材绑定保留。"]}
                    self.compile_speech_prompt(project, shot, spec, shot.video_prompt)
                    if project.brief.native_audio and shot.speech_plan is None and not shot.narration.strip():
                        # 已确认无台词的历史草稿，在新提交前登记静默计划；已完成片段不迁移。
                        # Register silent plans for confirmed dialogue-free legacy drafts before new submissions; do not
                        # migrate completed clips.
                        shot.speech_plan = []
                    _, ids = await self.video_references(project, shot)
                    shot.preflight["reference_asset_ids"] = ids
                    if needs_voice(shot, project.brief):
                        await self.prepare_voice_timing(project, shot)
                        shot.preflight["audio_seconds"] = shot.voice["seconds"]
                        shot.preflight["cue"] = shot.narration_timing["cue"]
                    elif shot.narration.strip():
                        if not project.brief.native_audio:
                            raise ValueError("本镜有台词但未启用配音或原生声音，请确认声音方案")
                        if estimate_narration(shot.narration, shot.duration)["estimate_status"] == "over":
                            raise ValueError("原生对白估算超出镜头时长，请缩短台词或重新审阅镜头安排")
                        shot.preflight["warnings"].append("原生声音仅估算对白时长；实际语音、口型与字幕须生成后复核")
                    if job.get("_quality_structural_repair"):
                        canonical = canonical_video_prompt(project, shot)
                        if shot.video_prompt.split("\n人物固定设定：")[0] != canonical:
                            reusable = False
                        shot.video_prompt = canonical
                        self.compile_speech_prompt(project, shot, spec, canonical)
                    if any(self.asset(project, aid).kind == "character" for aid in shot.asset_ids):
                        shot.preflight["warnings"].append("已检查人物参考覆盖与固定设定；实际面容、服装及口型须生成后复核")
                        spec = self.settings.models[shot.request["_model_id"]]
                        if spec.reference_mode == "first_frame" and shot.asset_variants:
                            shot.preflight["warnings"].append("单首帧模式使用绑定变体；变体与人物主图的视觉一致性需要审阅")
                    if shot.continuity == "continue":
                        previous = next((s for s in episode.shots if s.order == shot.order - 1), None)
                        if not previous or not shot.start_state or shot.start_state != previous.end_state \
                                or set(shot.asset_ids) != set(previous.asset_ids):
                            raise ValueError("连续动作起始状态或素材与上一镜不一致，请修订分镜后再生成")
                        if self.settings.models[shot.request["_model_id"]].reference_mode != "first_frame":
                            shot.preflight["warnings"].append("当前模型使用多参考模式，动作承接依赖提示词；首帧模型可使用上一镜实际尾帧")
                    missing = [self.asset(project, aid).name for aid in shot.asset_ids if aid not in ids]
                    if missing:
                        shot.preflight["warnings"].append("模型参考容量有限，未传入：" + "、".join(missing))
                except ValueError as error:
                    shot.preflight["issues"].append(str(error))
                if shot.voice.get("seconds") is not None:
                    shot.preflight["audio_seconds"] = shot.voice["seconds"]
                if project.brief.voiceover and shot.narration.strip() and shot.voice.get("file") \
                        and not shot.voice.get("input_fingerprint"):
                    shot.preflight["warnings"].append("历史配音缺少台词与音色记录；已实测时长，请试听确认内容")
                await run_io(self.save, project)
            # 硬约束不合格时不浪费额外文本审稿费用。
            # Do not spend extra text-review fees when hard constraints already fail.
            ready = [s for s in targets if not s.preflight["issues"]]
            if ready:
                reusable = reusable and all(
                    previous_fingerprints[s.id] == self.preflight_fingerprint(project, episode, s)
                    for s in ready)
                issues = [] if reusable else await self.video_preflight(project, episode, job, ready)
                if issues:
                    for shot in ready:
                        applicable = [issue for issue in issues if shot.id in self.quality_issue_shot_ids(
                            episode, issue, {s.id for s in ready})]
                        shot.preflight["technical_issues"] = applicable
                        shot.preflight["issues"].extend(
                            f"{i['location']}：{i['evidence']}；优化建议：{i.get('fix', '修改对应镜头后重新检查')}" for i in applicable)
                for shot in ready:
                    if not shot.preflight["issues"]:
                        try:
                            # 在字符限制内加统一人物锚点；不能容纳时明确阻断。
                            # Add shared character anchors within character limits; block explicitly when they cannot fit.
                            anchors = "；".join(f"{self.asset(project, aid).name}：{self.asset(project, aid).invariants}"
                                               for aid in shot.asset_ids if self.asset(project, aid).kind == "character")
                            marker = "\n人物固定设定："
                            base = shot.video_prompt.split(marker)[0]
                            prompt = base + marker + anchors if anchors else base
                            request = await self.build_shot_video(project, shot, prompt)
                            shot.video_prompt = prompt
                            shot.request = {**request, "_model_id": shot.request["_model_id"]}
                        except ValueError as error:
                            shot.preflight["issues"].append(str(error))
            for shot in targets:
                shot.preflight["status"] = "blocked" if shot.preflight["issues"] else "passed"
                if shot.preflight["issues"]:
                    shot.preflight["remedies"] = [
                        {"action": "optimize", "label": "优化并继续",
                         "description": "自动修复未提交分镜的衔接与动作时长，处理超时旁白并复查后继续"},
                        {"action": "edit", "label": "修改镜头",
                         "description": "调整旁白，或提交具体分镜/素材修改意见；不重新生成已完成片段"}]
                shot.preflight["at"] = now()
                errors.extend(f"第 {episode.script.number} 集镜头 {shot.order}：{i}" for i in shot.preflight["issues"])
            episode.preflight.update(status="blocked" if any(s.preflight["issues"] for s in targets) else "passed")
            await run_io(self.save, project)
        # 最后记录稳定指纹；前一个镜头不能因本批后续优化而提前失效。
        # Record stable fingerprints last; later optimization in the batch must not prematurely invalidate
        # earlier shots.
        for episode, targets in selections:
            for shot in targets:
                shot.preflight["checked_fingerprint"] = self.preflight_fingerprint(project, episode, shot)
                shot.preflight["structural_review"] = bool(job.get("_quality_structural_repair"))
                if shot.preflight["status"] == "passed" and (not strict or not errors):
                    shot.preflight["fingerprint"] = shot.preflight["checked_fingerprint"]
            optimization = episode.storyboard_draft.get("quality_optimization", {})
            if (optimization.get("status") in {"paused", "needs_edit"}
                    and optimization.get("fingerprint") == self.quality_optimization_fingerprint(project, episode)):
                message = self.quality_pause_message(optimization)
                for shot in targets:
                    if shot.preflight["status"] == "blocked":
                        shot.preflight["optimization"] = {
                            "status": optimization["status"], "message": message}
                        shot.preflight["remedies"] = [
                            {"action": "edit" if optimization["status"] == "needs_edit" else "optimize",
                             "label": "修改镜头" if optimization["status"] == "needs_edit" else "继续自动优化",
                             "description": message}]
            await run_io(self.save, project)
        if errors:
            if strict:
                raise ValueError("生成前检查未通过，可优化后继续：" + "；".join(errors[:8]))
            await run_io(self.checkpoint, job, "部分镜头待优化，检查通过的镜头继续制作：" + "；".join(errors[:8]))
            return
        await run_io(self.checkpoint, job, "生成前检查通过，开始生成视频；实际画面与口型仍须生成后复核")

    def require_video_preflight(self, project, shot):
        episode = next(e for e in project.episodes if any(s.id == shot.id for s in e.shots))
        if shot.preflight.get("status") != "passed" or (
                shot.preflight.get("fingerprint") != self.preflight_fingerprint(project, episode, shot)):
            raise ValueError("生成前检查缺失或内容已改变，请重新执行视频制作检查")
