# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""分镜规划、确认与视频准备共享的模型能力约束。

Model capability constraints shared by storyboard planning, confirmation and video preparation.
"""
import json
import re

from app.domain import ShotPlan
from app.domain.narration import estimate_narration, voice_window
from app.prompt import production as prompts
from app.server.service.async_io import run_io


class ReferenceCapabilityError(ValueError):
    """仅内容与参考容量冲突可通过调整分镜解决。

    Only content and reference-capacity conflicts can be resolved by editing storyboards.
    """


def character_names(name):
    """素材主名及括号内别名都参与人物绑定检查。

    Check character bindings against both asset main names and parenthesized aliases.
    """
    return [part.strip() for part in re.split(r"[（）()]", name) if part.strip()]


def visible_character_text(shot, assets):
    """视线括注只指示空间方向；其他字段中的人物描写仍须绑定。

    Gaze annotations indicate spatial direction only; character descriptions in other fields still
    require binding.
    """
    visible = "\n".join((shot.visual, shot.camera, shot.start_state, shot.end_state))
    for asset in assets:
        if asset.kind == "character":
            for name in character_names(asset.name):
                visible = re.sub(r"[（(]\s*" + re.escape(name) + r"方向\s*[）)]", "", visible)
    return visible


class StoryboardCapabilityOperations:
    def choose_shot_video_model(self, project, shot, preferred=None):
        preferred = preferred or shot.request.get("_model_id")
        models = self.settings.video_adaptations(project.brief, preferred)
        characters = sum(self.asset(project, aid).kind == "character" for aid in shot.asset_ids)
        if not shot.asset_ids:
            raise ReferenceCapabilityError("分镜须绑定至少一项已确认参考素材")
        visible = visible_character_text(shot, project.assets)
        missing = [a.name for a in project.assets if a.kind == "character"
                   and a.id not in shot.asset_ids and any(name in visible for name in character_names(a.name))]
        if missing:
            raise ReferenceCapabilityError("画面出现未绑定的人物：" + "、".join(missing) + "；不能只删除人物参考而保留原多人画面")
        _, primary = models[0]
        if project.brief.native_audio and not primary.native_audio:
            raise ValueError("原生对白要求视频模型支持原生声音")
        if shot.duration not in primary.durations or project.brief.resolution not in primary.resolutions \
                or project.brief.ratio not in primary.aspect_ratios:
            raise ValueError("视频模型不支持当前分镜时长、分辨率或画幅")
        if shot.remote or shot.clip:
            # 已提交视频只能查询原模型，不能为了恢复再发付费请求。
            # Submitted videos can query only their original model; recovery must not issue another paid
            # request.
            models = models[:1]
        for model_id, spec in models:
            if (self.settings.reference_capacity(spec) >= max(1, characters)
                    and shot.duration in spec.durations and project.brief.ratio in spec.aspect_ratios
                    and project.brief.resolution in spec.resolutions
                    and (not project.brief.native_audio or spec.native_audio)):
                return model_id, spec
        raise ReferenceCapabilityError(f"镜头 {shot.order} 绑定 {characters} 个人物，当前模型仅支持 "
                         f"{self.settings.reference_capacity(primary)} 张参考，"
                         "没有同供应商且单价不增加的兼容模型；请调整单人拍法或选择支持多人参考的模型")

    def validate_storyboard_capabilities(self, project, shots):
        for shot in shots:
            self.choose_shot_video_model(project, shot)

    async def ensure_storyboard_capabilities(self, project, episode, job, result, task, shot_ids=None):
        """在草稿保存与确认前自动调整，最多两轮；有效替换前保留原稿。

        Automatically adapt before saving or confirming drafts, at most twice; retain originals until a
        valid replacement exists.
        """
        original = result
        for round_number in range(3):
            issues = []
            for shot in result.shots:
                if shot_ids is not None and shot.id not in shot_ids:
                    continue
                try:
                    self.choose_shot_video_model(project, shot)
                except ReferenceCapabilityError as error:
                    issues.append({"order": shot.order, "reason": str(error)})
            if not issues:
                return result
            if round_number == 2:
                raise ValueError("分镜模型能力自动调整未通过，原分镜已保留：" + issues[0]["reason"])
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                         f"正在按模型参考容量调整分镜，第 {round_number + 1} 轮")
            prompt = prompts.render(
                "production/storyboard_capability_repair.md", task=task,
                constraints=json.dumps(self.settings.storyboard_video_constraints(project.brief), ensure_ascii=False),
                content=result.model_dump_json(), issues=json.dumps(issues, ensure_ascii=False))
            revised = await self.text(project, prompt, ShotPlan, result.model_dump())
            if [(s.id, s.order, s.duration) for s in revised.shots] != [
                    (s.id, s.order, s.duration) for s in original.shots]:
                raise ValueError("能力调整改变了镜头标识、顺序或时长，原分镜已保留")
            if project.brief.native_audio:
                def lines(shots):
                    return [(line.text, line.speaker, line.delivery) for shot in shots
                            for line in (shot.speech_plan or []) if line.source == "native"]
                if lines(revised.shots) != lines(original.shots):
                    raise ValueError("能力调整不能删改原生台词或说话人物，原分镜已保留")
            self.validate_plan(project, revised.shots, revised.shots[0].order, len(revised.shots))
            for before, after in zip(original.shots, revised.shots, strict=True):
                if (before.remote or before.clip or (shot_ids is not None and before.id not in shot_ids)) \
                        and before != after:
                    raise ValueError("能力调整不能修改已制作或本次范围外的镜头，原分镜已保留")
                if set(before.asset_ids) - set(after.asset_ids) and (
                        before.visual, before.camera, before.start_state, before.end_state) == (
                        after.visual, after.camera, after.start_state, after.end_state):
                    raise ValueError("能力调整只删除了参考素材而没有调整画面，原分镜已保留")
            result = revised
        return result

    async def prepare_shot_video_model(self, project, shot, job):
        """恢复未提交的旧提示词请求；不修改已制作镜头或调用供应商。

        Recover old unsubmitted prompt requests without changing produced shots or calling providers.
        """
        preferred = shot.request["_model_id"]
        model_id, spec = self.choose_shot_video_model(project, shot, preferred)
        if model_id != preferred:
            await run_io(self.checkpoint, job, f"镜头 {shot.order}：参考容量自动适配 "
                         f"{preferred} → {model_id}，单价不增加")
            request = await self.build_shot_video(project, shot, model_id=model_id)
            shot.request = {**request, "_model_id": model_id}
            shot.preflight = {}
            await run_io(self.save, project)
        return model_id, spec

    async def prepare_reference_capabilities(self, project, episode, targets, job):
        """旧项目续做时先完成能力修复及提示词准备，配音与视频调用均在其后。

        For legacy project continuation, finish capability repairs and prompt preparation before
        narration or video calls.
        """
        blocked = []
        for shot in targets:
            try:
                self.choose_shot_video_model(project, shot)
            except ReferenceCapabilityError:
                blocked.append(shot)
        if blocked:
            allowed = {s.id for s in targets if not s.remote and not s.clip}
            task = prompts.storyboard_prompt(
                project, episode, video_constraints=self.settings.storyboard_video_constraints(project.brief),
                notes=self.creative_notes(project.id))
            task += "\n只允许调整本次目标镜头的拍法，其余镜头逐字段保留。本次目标 id：" + json.dumps(sorted(allowed))
            result = await self.ensure_storyboard_capabilities(
                project, episode, job, ShotPlan(shots=episode.shots), task, shot_ids=allowed)
            revised = {s.id: s for s in result.shots}
            changed = [shot for shot in targets if shot != revised[shot.id]]
            self.validate_storyboard_speech(project, episode, [revised[s.id] for s in targets])
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                         "模型参考容量调整已通过检查，正在重新准备提示词；尚未调用配音或视频模型")
            for shot in changed:
                replacement = revised[shot.id]
                same_voice = (shot.narration, shot.narration_start, shot.speech_plan) == (
                    replacement.narration, replacement.narration_start, replacement.speech_plan)
                if shot.voice.get("status") == "submitting" and not same_voice:
                    raise ValueError("原配音结果待核实，不能自动改动已提交的台词")
            for shot in changed:
                replacement = revised[shot.id]
                voice = shot.voice if (shot.narration, shot.narration_start, shot.speech_plan) == (
                    replacement.narration, replacement.narration_start, replacement.speech_plan) else {}
                replacement.narration_timing = (shot.narration_timing if voice else
                                                estimate_narration(replacement.narration, voice_window(replacement)))
                replacement.video_prompt, replacement.request, replacement.preflight = "", {}, {}
                replacement.voice, replacement.remote, replacement.clip = voice, shot.remote, shot.clip
                # 保持 targets 与 episode.shots 引用一致，避免续做落到旧镜头对象。
                # Keep targets and episode.shots references consistent so continuation does not use stale shot
                # objects.
                for field in type(shot).model_fields:
                    setattr(shot, field, getattr(replacement, field))
            await run_io(self.save, project)
        missing = [s for s in targets if not s.request and not s.remote and not s.clip]
        while missing:
            current = missing[:20]
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集：正在重新准备镜头 "
                         + "、".join(str(s.order) for s in current) + " 的可执行提示词")
            batch = episode.model_copy(update={"shots": current})
            mock = {"prompts": [{"shot_id": s.id, "prompt": f"{s.visual}，{s.camera}，{project.brief.style}"}
                                for s in current]}
            if job.get("_quality_structural_repair"):
                from app.server.service.speech_beat_service import canonical_video_prompt
                result = prompts.PromptResult(prompts=[
                    prompts.PromptItem(shot_id=s.id, prompt=canonical_video_prompt(project, s)) for s in current])
            else:
                result = await self.text(project, prompts.execution_prompt(project, batch, episode), prompts.PromptResult, mock)
            if len(result.prompts) != len(current) or {p.shot_id for p in result.prompts} != {s.id for s in current}:
                raise ValueError("能力调整后的提示词与分镜不一一对应")
            by_id = {p.shot_id: p for p in result.prompts}
            for shot in current:
                item = by_id[shot.id]
                if item.duration is not None and item.duration != shot.duration:
                    raise ValueError("能力调整后的提示词时长与分镜不一致")
                model_id, _ = self.choose_shot_video_model(project, shot)
                shot.video_prompt = item.prompt
                request = await self.build_shot_video(project, shot, model_id=model_id)
                shot.request = {**request, "_model_id": model_id}
            await run_io(self.save, project)
            missing = missing[20:]
