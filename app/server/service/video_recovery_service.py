# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""单镜头恢复：重试先查原任务，确认终止后才同事务清除断点。

Single-shot recovery: query the original task first, then clear checkpoints transactionally only
after confirmed termination.
"""
from app.domain import Stage, uid
from app.domain.errors import Pending
from app.persistence.local_store import Conflict
from app.server.service.async_io import run_io
from app.utils.time import now
from app.utils.diagnostics import DiagnosticError


class VideoRecoveryOperations:
    async def prepare_video_retry(self, project, episode, shot, job):
        """查询已确认失败后，沿用有限自动修复；合格前保留原任务。

        After querying confirms failure, use bounded automatic repairs while retaining the original task
        until validation passes.
        """
        repair_job = {**job, "_quality_structural_repair": True}
        await self.production_preflight(project, repair_job, [(episode, [shot])], strict=False)
        if shot.preflight.get("status") == "blocked":
            await self.optimize_episode_preflight(
                project, episode, repair_job, shot_ids=[shot.id], confirmed_failed_ids={shot.id})
        if shot.preflight.get("status") == "blocked":
            state = episode.storyboard_draft.get("quality_optimization", {})
            if (state.get("status") == "paused" and state.get("job_id") == job["id"]
                    and shot.preflight.get("technical_issues")
                    and state.get("rounds", 0) < self.QUALITY_REPAIR_TOTAL_ROUNDS):
                await run_io(self.video_retry_notice, job, "repairing",
                             "原任务已确认失败，正在自动修复生成前问题；尚未重新生成或再次计费。")
                raise Pending("自动修复进度已保存，系统会继续，无需再次点击")
            await run_io(self.video_retry_notice, job, "blocked",
                         "生成前问题尚未解决，原任务已保留，本次未重新生成；请查看镜头的优化建议。")
            raise ValueError("生成前问题尚未解决，原任务已保留，本次未重新生成；请查看镜头的优化建议。"
                             + "诊断：" + "；".join(shot.preflight.get("issues", [])[:3]))
        self.require_video_preflight(project, shot)

    def queue_video_operation(self, project, number, shot, operation, key, **options):
        if not key or len(key) > 150:
            raise ValueError("请提供 1–150 字符的 Idempotency-Key")
        payload = {"stage": Stage.VIDEO.value, "episode_numbers": [number],
                   "shot_ids": [shot.id], "video_operation": operation, **options}
        for existing in self.jobs(project.id):
            existing_payload = {k: v for k, v in existing["payload"].items() if k != "retry_started"}
            if existing["key"] == key:
                if existing_payload != payload:
                    raise Conflict("同一幂等键不能提交不同任务")
                return existing
            if existing["status"] in {"queued", "running"} and not existing["cancel_requested"] \
                    and existing_payload == payload:
                return existing
        timestamp = now()
        job = {"id": uid(), "revision": 0, "project_id": project.id, "key": key,
               "payload": payload, "stage": Stage.VIDEO.value, "episode_numbers": [number],
               "status": "queued", "created_at": timestamp, "updated_at": timestamp,
               "cancel_requested": False, "error": "", "events": [{
                   "at": timestamp, "stage": "video",
                   "message": f"第 {number} 集镜头 {shot.order}："
                              + {"check": "查看最新进度", "generate": "生成此镜头",
                                 "retry": "先查询原任务，确认失败后重新生成"}[operation]}]}
        # 只写任务，执行时才改镜头；不会使正在执行的项目快照失效。
        # Write only the task; modify shots during execution so active project snapshots remain valid.
        self.storage.save("jobs", job)
        return job

    def generate_video(self, id, number, shot_id, key):
        project = self.project(id)
        _, shot = self.recovery_shot(project, number, shot_id)
        self.validate_stage(project, Stage.VIDEO, [number])
        if shot.remote.get("status") in {"failed", "submitting"}:
            raise Conflict("此镜头需要确认重新生成")
        return self.queue_video_operation(project, number, shot, "generate", key)

    def recovery_shot(self, project, number, shot_id):
        episode = self.episode(project, number)
        shot = next((s for s in episode.shots if s.id == shot_id), None)
        if shot is None:
            raise ValueError("镜头不存在")
        return episode, shot

    async def check_video(self, id, number, shot_id, task_id=None):
        project = await run_io(self.project, id)
        _, shot = self.recovery_shot(project, number, shot_id)
        if shot.clip:
            return {"project": project, "notice": "镜头已完成，可直接预览"}
        if any(j["status"] in {"queued", "running"} for j in await run_io(self.jobs, id)):
            if task_id and task_id != shot.remote.get("task_id") \
                    and (shot.remote.get("status") != "submitting" or shot.remote.get("task_id")):
                raise Conflict("已有任务编号不能替换，请查询原任务")
            target = shot.remote.get("task_id") or task_id
            if not target:
                raise ValueError("提交结果未确认，可在高级选项关联已有任务或确认重新生成")
            job = await run_io(self.queue_video_operation, project, number, shot, "check",
                               uid(), task_id=target)
            return {"project": project, "job": job,
                    "notice": "已安排查看最新进度，系统会查询已有任务并更新镜头结果。"}
        if task_id and task_id != shot.remote.get("task_id"):
            if shot.remote.get("status") != "submitting" or shot.remote.get("task_id"):
                raise Conflict("已有任务编号不能替换，请查询原任务")
            shot.remote.update(task_id=task_id, status="submitted")
            await run_io(self.save, project)
        if not shot.remote.get("task_id"):
            raise ValueError("提交结果待核实，请从供应商控制台补录任务编号")
        try:
            await self.video(project, shot, check_only=True)
            notice = "原任务已完成，片段已保存"
        except Pending:
            notice = "镜头仍在生成，稍后可再次查看最新进度"
        except DiagnosticError:
            if shot.remote.get("status") != "failed":
                raise
            notice = self.video_failure(project, shot)
        return {"project": project, "notice": notice}

    def retry_video(self, id, number, shot_id, allow_paid_retry, key, *, allow_unconfirmed_retry=False):
        if not allow_paid_retry:
            raise ValueError("请明确确认仅此镜头重新生成可能再次计费")
        if not key or len(key) > 150:
            raise ValueError("请提供 1–150 字符的 Idempotency-Key")
        payload = {"stage": Stage.VIDEO.value, "episode_numbers": [number],
                   "shot_ids": [shot_id], "allow_paid_retry": True}
        if allow_unconfirmed_retry:
            payload["allow_unconfirmed_retry"] = True
        for existing in self.jobs(id):
            if existing["key"] == key:
                comparison = {k: v for k, v in existing["payload"].items()
                              if k not in {"video_operation", "previous_remote", "retry_started"}}
                if comparison != payload:
                    raise Conflict("同一幂等键不能提交不同任务")
                return existing
        project = self.project(id)
        _, shot = self.recovery_shot(project, number, shot_id)
        rejected = shot.remote.get("status") == "failed" and shot.remote.get("submission_state") == "rejected"
        unknown = shot.remote.get("status") == "submitting"
        if (not shot.clip and not shot.remote.get("task_id")
                and not rejected and not (unknown and allow_unconfirmed_retry)):
            raise Conflict("无法查询原任务，本次未重新生成；请先关联已有任务编号")
        self.validate_stage(project, Stage.VIDEO, [number])
        options = {"allow_paid_retry": True, "previous_remote": dict(shot.remote)}
        if allow_unconfirmed_retry:
            options["allow_unconfirmed_retry"] = True
        return self.queue_video_operation(project, number, shot, "retry", key, **options)

    def video_retry_notice(self, job, outcome, message, *, project=None, previous=None):
        latest = self.storage.get("jobs", job["id"])
        event = {"at": now(), "stage": "video", "message": message, "retry_outcome": outcome}
        if previous is not None:
            event["previous_remote"] = previous
        if outcome == "regenerating":
            latest["payload"]["retry_started"] = True
        latest["events"].append(event)
        if project is None:
            self.save_job(latest)
        else:
            expected = latest["revision"]
            latest.update(revision=expected + 1, updated_at=now())
            self.save(project, extra_writes=[("jobs", latest, expected)])

    async def execute_video_retry(self, project, shot, job):
        latest = await run_io(self.storage.get, "jobs", job["id"])
        started = latest["payload"].get("retry_started", False)
        resuming = started
        if not started:
            if shot.clip:
                await run_io(self.video_retry_notice, job, "completed", "原任务已完成，片段已保存，本次未重新生成。")
                return
            original = job["payload"]["previous_remote"].get("task_id")
            if not original:
                previous = job["payload"]["previous_remote"]
                rejected = previous.get("status") == "failed" and previous.get("submission_state") == "rejected"
                authorized_unknown = (previous.get("status") == "submitting"
                                      and job["payload"].get("allow_unconfirmed_retry") is True)
                if shot.remote != previous or not (rejected or authorized_unknown):
                    await run_io(self.video_retry_notice, job, "changed",
                                 "镜头任务已更新，本次未重新生成，请查看最新进度。")
                    return
                episode = next(e for e in project.episodes if any(s.id == shot.id for s in e.shots))
                await self.prepare_video_retry(project, episode, shot, job)
                shot.remote = {}
                await run_io(self.video_retry_notice, job, "regenerating",
                             "正在重新提交此镜头；已完成片段保留。",
                             project=project, previous=previous)
                started = True
            else:
                await self.execute_existing_video_retry(project, shot, job, original)
                latest = await run_io(self.storage.get, "jobs", job["id"])
                if not latest["payload"].get("retry_started"):
                    return
                started = True
        if not shot.remote and resuming:
            episode = next(e for e in project.episodes if any(s.id == shot.id for s in e.shots))
            await self.prepare_video_retry(project, episode, shot, job)
        await self.video(project, shot)
        if shot.clip:
            await run_io(self.video_retry_notice, job, "regenerated", "此镜头已重新生成并保存，已完成片段保留。")

    async def execute_existing_video_retry(self, project, shot, job, original):
        """Existing tasks are always queried before any regeneration."""
        if shot.remote.get("task_id") != original:
            await run_io(self.video_retry_notice, job, "changed", "镜头任务已更新，本次未重新生成，请查看最新进度。")
            return
        await run_io(self.checkpoint, job, "正在查询原任务，确认失败后才重新生成")
        checked_at = shot.remote.get("checked_at")
        try:
            await self.video(project, shot, check_only=True)
        except Pending:
            await run_io(self.video_retry_notice, job, "running", "原任务仍在运行，已继续等待，本次未重新生成。")
            return
        except DiagnosticError:
            # Require a terminal result confirmed by this query, not cached failure.
            if shot.remote.get("status") != "failed" or shot.remote.get("checked_at") == checked_at:
                await run_io(self.video_retry_notice, job, "unconfirmed", "未能确认原任务状态，本次未重新生成，请稍后再试。")
                return
        except Exception:
            await run_io(self.video_retry_notice, job, "unconfirmed", "查询原任务未成功，本次未重新生成，请稍后再试。")
            return
        else:
            await run_io(self.video_retry_notice, job, "completed", "原任务已完成，片段已保存，本次未重新生成。")
            return
        episode = next(e for e in project.episodes if any(s.id == shot.id for s in e.shots))
        await self.prepare_video_retry(project, episode, shot, job)
        previous = dict(shot.remote)
        shot.remote = {}
        # Persist reset with the started marker so recovery cannot clear a new task.
        await run_io(self.video_retry_notice, job, "regenerating", "原任务已确认失败，正在重新生成此镜头。",
                     project=project, previous=previous)
