# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""分镜旁白局部修订与配音实测；不重新生成画面或整批分镜。

Local storyboard narration revision and measured audio duration without regenerating visuals or
entire storyboard batches.
"""
import logging
import math
import hashlib
import json

from app.domain.narration import AUDIO_TOLERANCE_SECONDS, TOKENS, estimate_narration, voice_window
from app.prompt import production as prompts
from app.server.service.async_io import run_io
from app.server.service.storyboard_capability_service import ReferenceCapabilityError

logger = logging.getLogger(__name__)


class NarrationOperations:
    async def optimize_quality(self, project, job, numbers):
        """显式优化入口；局部修复声音及未提交分镜，复查通过后继续。

        Explicit optimization entry point; locally repair audio and unsubmitted storyboards, then
        continue after rechecks pass.
        """
        job = {**job, "_quality_structural_repair": True}
        for number in numbers:
            episode = self.episode(project, number)
            needs_preflight_repair = any(s.preflight.get("status") == "blocked"
                                        and s.preflight.get("issues") for s in episode.shots)
            targets = [s for s in episode.shots if not s.clip and not s.remote]
            try:
                self.validate_storyboard_capabilities(project, targets)
            except ReferenceCapabilityError:
                await self.prepare_reference_capabilities(project, episode, targets, job)
            if any(not s.request for s in targets):
                await self.prepare_reference_capabilities(project, episode, targets, job)
            if episode.output.get("quality_status") == "review":
                episode.output = {}
            for shot in episode.shots:
                if shot.dialogue_check.get("status") == "review":
                    previous = dict(shot.dialogue_check)
                    shot.dialogue_check = {}
                    await self.audit_native_dialogue(project, shot)
                    if previous != shot.dialogue_check:
                        episode.output = {}
                needs = shot.voice.get("duration_status") == "over" or (
                    shot.preflight.get("status") == "blocked" and shot.narration
                    and estimate_narration(shot.narration, shot.duration)["estimate_status"] == "over")
                if not needs:
                    continue
                if shot.speech_plan and any(line.source == "native" for line in shot.speech_plan):
                    await run_io(self.checkpoint, job, f"镜头 {shot.order}：原生对白原文固定，请调整剧本或台词时间窗后重新审阅")
                    continue
                if not project.brief.voiceover and (shot.clip or shot.remote):
                    await run_io(self.checkpoint, job, f"镜头 {shot.order}：原生对白已进入生成，调整对白须制作新版本")
                    continue
                if shot.voice.get("status") in {"submitting", "failed"}:
                    await run_io(self.checkpoint, job, f"镜头 {shot.order}：配音状态待核实，已保留修复建议")
                    continue
                for attempt in range(2):
                    original, old_voice = shot.narration, dict(shot.voice)
                    measured = old_voice.get("seconds", shot.duration)
                    target = min(shot.duration * 0.75, shot.duration * shot.duration / max(measured, 0.1) * 0.75)
                    await run_io(self.checkpoint, job, f"第 {number} 集镜头 {shot.order}：压缩台词并重新实测配音")
                    try:
                        tokens = list(TOKENS.finditer(original))
                        limit = max(1, math.floor(target * 3))
                        mock = original[:tokens[min(limit, len(tokens)) - 1].end()] if tokens else original
                        revised = await self.text(project,
                            prompts.narration_revision_prompt(project, episode, shot, target),
                            prompts.NarrationRevision, {"narration": mock})
                        if revised.narration == original or estimate_narration(
                                revised.narration, shot.duration)["estimate_status"] == "over":
                            raise ValueError("自动压缩未得到可用台词，请手动修改本镜旁白")
                    except Exception as error:
                        self.failure_message(project, error, shot_id=shot.id, stage="narration_revision")
                        shot.narration_timing["revision_note"] = "自动压缩未完成，可手动修改旁白后继续"
                        await run_io(self.save, project)
                        break
                    shot.narration = revised.narration
                    self.sync_voice_plan(shot)
                    if not project.brief.voiceover:
                        marker = "\n本镜唯一对白："
                        base = shot.video_prompt.replace(original, shot.narration).split(marker)[0]
                        shot.video_prompt = base + marker + shot.narration + "；仅说本段，保留必要停顿。"
                    shot.narration_timing = {
                        **estimate_narration(shot.narration, shot.duration),
                        "original_narration": shot.narration_timing.get("original_narration", original),
                        "original_voice": shot.narration_timing.get("original_voice", old_voice),
                        "revision_status": "revised", "revision_round": attempt + 1}
                    shot.voice = {}
                    episode.output = {}
                    for item in episode.shots:
                        item.preflight = {}
                    episode.preflight = {}
                    await run_io(self.save, project)
                    if not project.brief.voiceover:
                        break
                    # voice() 先持久化提交状态；不自动重提未知供应商结果。
                    # voice() persists submission state first; never automatically resubmit unknown provider outcomes.
                    try:
                        await self.prepare_voice_timing(project, shot)
                        shot.narration_timing.pop("audio_issue", None)
                    except Exception as error:
                        shot.narration_timing["audio_issue"] = {
                            "fingerprint": self.voice_fingerprint(project, shot),
                            "message": self.failure_message(project, error, shot_id=shot.id, stage="voice")}
                        await run_io(self.save, project)
                        if shot.voice.get("status") == "submitting":
                            break
                    if shot.voice.get("duration_status") != "over":
                        break
            for shot in episode.shots:
                if not shot.clip and not shot.remote and shot.request:
                    model_id, _ = self.choose_shot_video_model(project, shot)
                    shot.request["_model_id"] = model_id
            await run_io(self.save, project)
            if needs_preflight_repair:
                await self.optimize_episode_preflight(project, episode, job)
            else:
                for shot in episode.shots:
                    if shot.preflight.get("status") == "blocked":
                        shot.preflight = {}
                episode.preflight = {}
                await run_io(self.save, project)
        await self.execute({**job, "stage": "auto", "episode_numbers": numbers,
                            "_quality_batch_done": numbers})
        latest = await run_io(self.project, project.id)
        self.require_quality_recovery_finished(latest, job, numbers)

    def require_quality_recovery_finished(self, project, job, numbers, shot_ids=None):
        """未收敛回队自动继续；达到上限明确失败，不能伪装制作完成。

        Requeue unconverged work automatically; fail explicitly at the limit rather than claiming
        production is complete.
        """
        from app.domain.errors import Pending
        pending = []
        for number in numbers:
            episode = self.episode(project, number)
            state = episode.storyboard_draft.get("quality_optimization", {})
            targets = [s for s in episode.shots if not shot_ids or s.id in shot_ids]
            if not any(not s.clip and not s.remote and s.preflight.get("status") == "blocked"
                       for s in targets):
                continue
            if state.get("status") == "paused" and state.get("job_id") == job["id"]:
                if state.get("rounds", 0) >= self.QUALITY_REPAIR_TOTAL_ROUNDS:
                    raise ValueError("自动优化达到本任务轮数上限，未通过的镜头和修复依据已保存；任务尚未完成")
                if not any(s.preflight.get("technical_issues") for s in targets):
                    raise ValueError("配音或素材状态尚未满足制作条件；任务尚未完成，现有结果已保留")
                pending.append(number)
        if pending:
            raise Pending("自动优化正在继续，修复进度已保存，无需再次点击")

    def voice_fingerprint(self, project, shot):
        model_id, spec = self.settings.choose("speech", project.brief)
        content = {"narration": shot.narration, "model_id": model_id, "model": spec.model,
                   "voice_id": project.brief.voice_id or spec.voice_id,
                   "voice_setting": spec.voice_setting.model_dump(),
                   "audio_setting": spec.audio_setting.model_dump(),
                   **({"language": spec.speech_language, "instructions": spec.speech_instructions}
                      if spec.provider in {"qwen-tts", "cosyvoice"} else {})}
        return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    async def revise_narrations(self, project, episode, job):
        for shot in episode.shots:
            if shot.speech_plan and any(line.source == "native" for line in shot.speech_plan):
                continue
            timing = shot.narration_timing
            if timing.get("estimate_status") != "over" or timing.get("revision_status"):
                continue
            original = shot.narration
            timing.update(original_narration=original, revision_status="submitting")
            await run_io(self.save, project)
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集镜头 {shot.order}：局部缩短旁白")
            # 仅 mock 的确定性示例；真实修订由文本模型保留信息与语义。
            # Deterministic mock example only; real revisions use text models to preserve information and
            # meaning.
            limit = max(1, math.floor(shot.duration * 0.85 * 3))
            tokens = list(TOKENS.finditer(original))
            mock = original[:tokens[min(limit, len(tokens)) - 1].end()] if tokens else ""
            try:
                result = await self.text(project, prompts.narration_revision_prompt(project, episode, shot),
                                         prompts.NarrationRevision, {"narration": mock})
                revised = result.narration.strip()
                estimate = estimate_narration(revised, shot.duration)
                if not revised or estimate["estimate_status"] == "over":
                    raise ValueError("修订后的旁白仍存在超时风险")
            except Exception as error:
                # 文本失败/无效结果仍保留整批分镜供人工审阅；不自动付费重试。
                # Text failures or invalid results retain all storyboards for manual review without automatic paid
                # retries.
                self.failure_message(project, error, shot_id=shot.id, stage="narration_revision")
                timing.update(revision_status="review",
                              revision_note="旁白修订未完成，请手动调整")
            else:
                shot.narration = revised
                self.sync_voice_plan(shot)
                timing.update(estimate, revision_status="revised")
            await run_io(self.save, project)
            if timing.get("estimate_status") == "over":
                await run_io(self.checkpoint, job,
                             f"镜头 {shot.order} 旁白估算 {timing['estimated_seconds']} 秒，已保留分镜供审阅")

    async def measure_voice(self, project, shot):
        path = await self.media.path_async(shot.voice["file"])
        seconds = await self.media.duration(path)
        over = seconds > voice_window(shot) + AUDIO_TOLERANCE_SECONDS
        shot.voice.update(status="ready", seconds=seconds, duration_status="over" if over else "fits")
        shot.narration_timing.update(actual_seconds=seconds, actual_status="over" if over else "fits")
        await run_io(self.save, project)
        return over
