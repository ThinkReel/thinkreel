# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""按用户要求修订单个完整候选；分集断点与最终替换各自原子保存。

Revise a single complete candidate as requested; atomically save episode checkpoints and final
replacement separately.
"""
import json

from app.domain import ScriptCandidate, ScriptResult, Stage, uid
from app.storage.errors import Conflict
from app.prompt import production as prompts
from app.server.service.async_io import run_io
from app.utils.time import now


class ScriptRevisionOperations:
    @staticmethod
    def normalize_script_revision(result, candidate, number):
        """单候选单集的归属由请求决定，模型只负责可编辑的分集内容。

        The request determines candidate and episode ownership; the model edits only episode content.
        """
        if len(result.candidates) != 1:
            raise ValueError("修订必须只返回指定候选的当前集")
        revised = result.candidates[0]
        if len(revised.episodes) != 1 or revised.episodes[0].number != number:
            raise ValueError("修订必须只包含指定集号，不得增加、删除或重编号分集")
        normalized = result.model_copy(deep=True)
        normalized.candidates[0].id = candidate.id
        normalized.candidates[0].title = candidate.title
        normalized.candidates[0].rationale = candidate.rationale
        return normalized

    async def ensure_script_revision(self, project, job, task, result, candidate, number, mock):
        """结构错误最多纠正两轮；已有请求仍由文本缓存防止重复提交。

        Correct structural errors at most twice; text caches still prevent duplicate submissions of
        existing requests.
        """
        for attempt in range(3):
            try:
                normalized = self.normalize_script_revision(result, candidate, number)
            except ValueError as error:
                if attempt == 2:
                    raise ValueError("剧本修改的分集结构经两轮自动纠正仍不符合要求；原稿和已完成分集已保留") from error
                await run_io(self.checkpoint, job,
                             f"第 {number} 集：正在自动纠正剧本修改范围，第 {attempt + 1}/2 轮")
                repair = prompts.render(
                    "production/script_revision_repair.md", task=task,
                    content=result.model_dump_json(), error=str(error), attempt=attempt + 1)
                result = await self.text(project, repair, ScriptResult, mock)
                continue
            if normalized != result:
                await run_io(self.checkpoint, job,
                             f"第 {number} 集：已自动还原候选固定信息，保留剧本正文修改")
            return normalized

    def revision_candidate(self, project, candidate_id):
        self.unproduced(project)
        if project.selected_script:
            raise Conflict("剧本已选择；请创建新项目版本后调整")
        candidate = next((c for c in project.candidates if c.id == candidate_id), None)
        if not candidate:
            raise ValueError("剧本候选不存在")
        self.validate_scripts(project, [candidate])
        return candidate

    def revise_script(self, id, request, key):
        if not key or len(key) > 150:
            raise ValueError("请提供有效 Idempotency-Key")
        payload = {**request.model_dump(mode="json"), "script_operation": "revise"}
        for existing in self.jobs(id):
            if existing["key"] == key:
                if {k: v for k, v in existing["payload"].items()
                    if k not in {"original", "strategy", "request_context"}} != payload:
                    raise Conflict("同一幂等键不能提交不同任务")
                return existing
        project = self.project(id)
        self.editable(project)
        candidate = self.revision_candidate(project, request.candidate_id)
        numbers = sorted(set(request.episode_numbers or [e.number for e in candidate.episodes]))
        if not set(numbers).issubset({e.number for e in candidate.episodes}):
            raise ValueError("修改集数不属于当前候选剧本")
        job = {"id": uid(), "revision": 0, "project_id": id, "key": key,
               "payload": {**payload, "original": candidate.model_dump(),
                           "strategy": self.creative_notes(id), "request_context": prompts.context(project)},
               "stage": Stage.SCRIPT.value,
               "episode_numbers": numbers, "status": "queued", "created_at": now(), "updated_at": now(),
               "cancel_requested": False, "error": "", "events": []}
        self.storage.save("jobs", job)
        return job

    async def execute_script_revision(self, project, job):
        if any(item["job_id"] == job["id"] for item in project.script_revisions):
            return
        payload = job["payload"]
        candidate = self.revision_candidate(project, payload["candidate_id"])
        if candidate.model_dump() != payload["original"]:
            raise Conflict("原候选已改变，请根据当前版本重新提出修改")
        working = candidate.model_copy(deep=True)
        state = project.script_draft if project.script_draft.get("job_id") == job["id"] else {}
        completed = dict(state.get("completed", {}))
        for index, episode in enumerate(working.episodes):
            if str(episode.number) in completed:
                working.episodes[index] = type(episode).model_validate(completed[str(episode.number)])
        notes = payload.get("strategy", [])
        source = await self.source(project, job)
        for index, episode in enumerate(working.episodes):
            number = episode.number
            if number not in job["episode_numbers"] or str(number) in completed:
                continue
            await run_io(self.checkpoint, job, f"按修改要求调整「{candidate.title}」第 {number} 集")
            context = {
                "revision_id": job["id"], "feedback": payload["feedback"],
                "source": source,
                "candidate_id": candidate.id, "title": candidate.title, "rationale": candidate.rationale,
                "current_episode": episode.model_dump(),
                "episode_outline": [{"number": e.number, "synopsis": e.synopsis,
                                     "hook": e.hook, "cliffhanger": e.cliffhanger} for e in working.episodes],
                "neighbors": [e.model_dump() for e in working.episodes[max(0, index - 1):index + 2]],
                "strategy": notes,
            }
            task = prompts.render("production/script_revision.md",
                                  request=payload.get("request_context", prompts.context(project)),
                                  content=json.dumps(context, ensure_ascii=False))
            mock_candidate = ScriptCandidate(id=candidate.id, title=candidate.title,
                                             rationale=candidate.rationale, episodes=[episode.model_copy(deep=True)])
            mock_candidate.episodes[0].script += "\n（离线修订示例）" + payload["feedback"]
            result = self.completed_script(project, task, ScriptResult)
            if result is None:
                result = await self.text(project, task, ScriptResult,
                                         {"candidates": [mock_candidate.model_dump()]})

            def validate(result, number=number):
                if len(result.candidates) != 1:
                    raise ValueError("修订必须只返回指定候选的当前集")
                revised = result.candidates[0]
                if (revised.id, revised.title, revised.rationale, [e.number for e in revised.episodes]) != (
                        candidate.id, candidate.title, candidate.rationale, [number]):
                    raise ValueError("修订改变了候选标识或分集结构")
                return revised.episodes[0]

            result = await self.ensure_script_revision(
                project, job, task, result, candidate, number,
                {"candidates": [mock_candidate.model_dump()]})

            async def prepare_revision(draft, number=number):
                normalized = self.normalize_script_revision(draft, candidate, number)
                if normalized != draft:
                    await run_io(self.checkpoint, job,
                                 f"第 {number} 集：已自动还原候选固定信息，保留审稿优化内容")
                return normalized

            async def publish(draft, round_number, number=number, validate=validate):
                validate(draft)
                project.script_draft = {
                    "operation": "revise", "job_id": job["id"], "candidate_id": candidate.id,
                    "feedback": payload["feedback"], "episode_number": number, "round": round_number,
                    "completed": completed, "candidates": [c.model_dump() for c in draft.candidates],
                }
                await run_io(self.save, project)

            result = await self.refine_creative(project, job, f"用户修订第 {number} 集", task,
                                                result, context, on_draft=publish,
                                                prepare_revision=prepare_revision, require_acceptance=True)
            working.episodes[index] = validate(result)
            completed[str(number)] = working.episodes[index].model_dump()
            project.script_draft["completed"] = dict(completed)
            await run_io(self.save, project)
        self.validate_scripts(project, [working])
        await run_io(self.checkpoint, job, "剧本修改完成，等待选择；上一版已保留")
        project.script_revisions.append({"job_id": job["id"], "candidate_id": candidate.id,
                                        "feedback": payload["feedback"], "episode_numbers": job["episode_numbers"],
                                        "created_at": now(), "previous": candidate.model_dump(),
                                        "revised": working.model_dump()})
        project.candidates = [working if c.id == candidate.id else c for c in project.candidates]
        project.script_draft = {}
        await run_io(self.save, project)
