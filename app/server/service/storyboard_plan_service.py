# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Validate generated storyboard structure and correct it before publishing."""
import json
import hashlib

from app.domain import ShotPlan
from app.prompt import production as prompts
from app.server.service.async_io import run_io
from app.model.providers.partial import storyboard_prefix
from app.model.providers.text_output import TextOutputError
from app.model.text_tasks import storyboard_batch_size


class StoryboardPlanOperations:
    async def storyboard_text(self, project, episode, job, start, remaining, notes, constraints, mock_factory):
        """Reuse the old batch before changing its range; retain only complete prefix objects."""
        _, spec = self.settings.choose("text", project.brief)
        size = min(storyboard_batch_size(spec), remaining)
        # Match persisted requests from the previous twenty-shot batching policy, too.
        for candidate in dict.fromkeys([min(20, remaining), size]):
            prompt = prompts.storyboard_prompt(
                project, episode, start, candidate, notes=notes, video_constraints=constraints)
            keys = {hashlib.sha256((value + ShotPlan.__name__).encode()).hexdigest()
                    for value in prompts.legacy_prompt_variants(prompt, ShotPlan)}
            if any(key in keys or cache.get("input_key") in keys
                   for key, cache in project.text_cache.items()):
                size = candidate
                break
        while True:
            prompt = prompts.storyboard_prompt(
                project, episode, start, size, notes=notes, video_constraints=constraints)
            try:
                result = await self.text(project, prompt, ShotPlan, mock_factory(size))
                return result, prompt, size
            except TextOutputError as error:
                if error.finish_reason != "length":
                    raise
                prefix = storyboard_prefix(error.output, start, size, project.brief.shot_seconds)
                if prefix is not None:
                    await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                                 f"已复用截断响应中的 {len(prefix.shots)} 个完整镜头，"
                                 "未完成镜头将分批设计")
                    # Keep the raw invalid cache and its original billing. The prefix must still pass
                    # the usual structure, capability, speech and creative checks before publication.
                    prompt = prompts.storyboard_prompt(
                        project, episode, start, len(prefix.shots), notes=notes,
                        video_constraints=constraints)
                    return prefix, prompt, len(prefix.shots)
                if size == 1:
                    raise
                size = max(1, size // 2)
                await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                             f"分镜响应截断，改为每批 {size} 个镜头；原响应与用量已保存")

    async def ensure_storyboard_plan(self, project, episode, job, result, task, start=None, count=None):
        original = result.model_copy(deep=True)
        start = start if start is not None else original.shots[0].order if original.shots else 1
        count = len(original.shots) if count is None else count
        previous = next((s for s in episode.shots if s.order == start - 1), None)
        allowed = {"visual", "camera", "beat", "sound", "start_state", "end_state",
                   "continuity", "asset_ids", "asset_variants"}
        feedback = ""
        for round_number in range(3):
            try:
                if [(s.id, s.order, s.duration) for s in result.shots] != [
                        (s.id, s.order, s.duration) for s in original.shots]:
                    raise ValueError("分镜结构修复不能改变镜头标识、顺序或时长")
                for before, after in zip(original.shots, result.shots, strict=True):
                    if before.model_dump(exclude=allowed) != after.model_dump(exclude=allowed):
                        raise ValueError("分镜结构修复不能改变台词、声音计划或制作结果")
                self.validate_plan(project, result.shots, start, count, previous=previous)
                return result
            except ValueError as error:
                feedback = str(error)
            if round_number == 2:
                raise ValueError("分镜结构经两轮自动纠正仍未通过，已完成内容已保留：" + feedback)
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                         f"正在修正分镜结构与跨镜衔接，第 {round_number + 1} 轮")
            prompt = prompts.render(
                "production/storyboard_plan_repair.md", task=task,
                content=result.model_dump_json(), issues=feedback,
                previous=previous.model_dump_json() if previous else "无上一镜",
                assets=json.dumps([a.model_dump(include={
                    "id", "kind", "name", "description", "invariants", "variants"})
                    for a in project.assets if a.approved], ensure_ascii=False))
            result = await self.text(project, prompt, ShotPlan, original.model_dump())
        return result
