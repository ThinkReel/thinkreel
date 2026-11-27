# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Validate generated storyboard structure and correct it before publishing."""
import json

from app.domain import ShotPlan
from app.prompt import production as prompts
from app.server.service.async_io import run_io


class StoryboardPlanOperations:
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
