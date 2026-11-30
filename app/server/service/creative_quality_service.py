# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""独立文本审稿与自动优化；编辑意见不阻断创作。

Independent text review and automatic optimization; editorial suggestions do not block creation.
"""
import hashlib
import json
import re

from app.prompt import production as prompts
from app.domain.errors import TextSubmissionUnconfirmed
from app.server.service.async_io import run_io
from app.model.text_tasks import text_task
from app.model.providers.text_output import TextOutputError
from app.server.service.quality_direction_service import QualityDirectionOperations
from app.server.service.speech_beat_service import ensure_speech_beats, canonical_video_prompt, beat_window


class ScriptRevisionError(ValueError):
    """A patch cannot safely be applied to the original script."""


class CreativeQualityOperations(QualityDirectionOperations):
    QUALITY_VISUAL_FIELDS = {"visual", "camera", "start_state", "end_state", "continuity", "beat", "sound", "speech_beats"}
    QUALITY_PLAN_FIELDS = QUALITY_VISUAL_FIELDS | {
        "id", "order", "duration", "narration", "narration_start", "audio_source", "speech_plan",
        "asset_ids", "asset_variants"}
    QUALITY_REPAIR_FIELDS = QUALITY_VISUAL_FIELDS | {"asset_ids", "asset_variants"}
    QUALITY_REPAIR_ROUNDS = 6
    QUALITY_REPAIR_TOTAL_ROUNDS = 18
    QUALITY_REVIEW_FORMAT_ROUNDS = 2
    QUALITY_OPTIMIZATION_VERSION = 4
    QUALITY_STAGNATION_LIMIT = 3
    QUALITY_CAPABILITY_VERSION = 2

    @staticmethod
    def quality_pause_message(state):
        """History may predate pause messages; optional display fields cannot stop production."""
        message = state.get("message")
        return (message.strip() if isinstance(message, str) and message.strip()
                else "优化进度已保存，请继续制作；已完成内容保留。")

    def quality_text_key(self, project, episode):
        state = episode.storyboard_draft.get("quality_optimization", {})
        if state.get("pending_input_key"):
            return state["pending_input_key"]
        # Recover legacy lost pointers only when the ledger and episode scope are unambiguous.
        candidates = []
        for key, cache in project.text_cache.items():
            index = cache.get("billing", {}).get("entry_index")
            purpose = (project.ledger[index].get("purpose") if isinstance(index, int)
                       and 0 <= index < len(project.ledger) else "")
            scope = cache.get("scope", {})
            if (cache.get("status") in {"submitting", "invalid"}
                    and (cache.get("schema") == "StoryboardVisualRepair" or purpose == "text:StoryboardVisualRepair")
                    and (scope.get("episode_number") == episode.script.number
                         or not scope and len(project.episodes) == 1)):
                candidates.append(key)
        if (not candidates and state.get("status") in {"repairing", "paused"}
                and len(project.episodes) == 1 and not state.get("pending_input_key")):
            archived = {c.get("original_key") for c in project.text_cache.values()
                        if c.get("status") == "superseded"}
            rows = self.storage.query("generation_operations", filters={"project_id": project.id})
            active = {row["purpose"] for row in rows if row["active"]}
            for row in rows:
                cache = dict(row["state"])
                index = cache.get("billing", {}).get("entry_index")
                purpose = (project.ledger[index].get("purpose") if isinstance(index, int)
                           and 0 <= index < len(project.ledger) else "")
                key = row["purpose"][5:]
                if (row["purpose"].startswith("text:") and row["purpose"] not in active
                        and key not in archived and cache.get("status") in {"submitting", "invalid"}
                        and purpose == "text:StoryboardVisualRepair"):
                    candidates.append((key, cache))
            if len(candidates) == 1:
                key, cache = candidates[0]
                if "result_payload" in cache:
                    cache["result"] = self.storage.projects.contents.unpack_many([cache.pop("result_payload")])[0]
                project.text_cache[key] = cache
                return key
            return None
        return candidates[0] if len(candidates) == 1 else None

    def require_quality_text_results(self, project, episode, targets):
        """在任何新审稿或配音前检查旧修复请求；仅约束其涉及的待制作镜头。"""
        if not targets:
            return
        state = episode.storyboard_draft.get("quality_optimization", {})
        key = self.quality_text_key(project, episode)
        cache = project.text_cache.get(key, {})
        if (state.get("status") == "needs_edit"
                and cache.get("status") not in {"received", "ready", "submitting", "invalid"}
                and self.quality_convergence_state(project, episode, state).get("input_key")
                == state.get("convergence", {}).get("input_key")):
            affected = {sid for direction in state.get("directions", [])
                        for sid in direction.get("editable_shot_ids", [])}
            if not affected or affected.intersection(s.id for s in targets):
                raise ValueError(self.quality_pause_message(state))
        if (cache.get("status") in {"received", "ready"}
                and state.get("fingerprint") != self.quality_optimization_fingerprint(project, episode)):
            raise TextSubmissionUnconfirmed(
                "自动优化文本结果待核实；原分镜已改变，旧补丁不能直接应用，需要明确确认后重新修订")
        if cache.get("status") not in {"submitting", "invalid"}:
            return
        affected = set(state.get("pending_shot_ids", []))
        if not affected:
            affected = {sid for direction in state.get("directions", [])
                        for sid in direction.get("editable_shot_ids", [])}
        if affected and not affected.intersection(s.id for s in targets):
            return
        raise TextSubmissionUnconfirmed(
            "自动优化文本结果待核实；上次分镜优化请求未收到完整结果，"
            "本次尚未调用新的审稿、配音或视频生成。原请求保留，核实前不会重复付费提交")

    @staticmethod
    def quality_shot_content(shot, fields):
        return {**shot.model_dump(include=fields),
                "speech_window": {"start": beat_window(shot)[0], "end": beat_window(shot)[1],
                                  "alignment": shot.narration_timing.get("cue", {}).get("alignment", "estimated")}}

    @staticmethod
    def quality_continuity_constraints(shots, allowed):
        """Include factual boundaries across cuts as well as exact continuations."""
        constraints = []
        for previous, shot in zip(shots, shots[1:], strict=False):
            if not {previous.id, shot.id} & allowed:
                continue
            constraints.append({
                "previous_shot_id": previous.id, "shot_id": shot.id,
                "previous_editable": previous.id in allowed, "shot_editable": shot.id in allowed,
                "previous_end_state": previous.end_state, "shot_start_state": shot.start_state,
                "previous_asset_ids": previous.asset_ids, "shot_asset_ids": shot.asset_ids,
                "continuity": shot.continuity,
                "previous_visual": previous.visual, "shot_visual": shot.visual,
                "rule": ("若保留 continue，两端状态逐字一致且素材集合一致；"
                         "不可修改端的原值固定。需要改变动作起点或素材时，"
                         "只在可修改的后镜采用有剧情依据的 cut，并同步修改画面和起止状态。"
                         "cut 仍须继承同一事件已经发生的事实，不能撤销前镜的动作或道具变化。"
                         "前镜已经渗水、加压或完成操作时，后镜不得声称仍干燥、压力归零或首次操作。"),
            })
        return constraints

    def quality_convergence_state(self, project, episode, previous):
        """Keep failed attempts across jobs only for unchanged inputs and edit permissions."""
        fingerprint = self.quality_optimization_fingerprint(project, episode)
        scope = [[s.id, bool(s.clip), s.remote.get("status", ""), bool(s.remote.get("checked_at"))]
                 for s in episode.shots]
        key = hashlib.sha256(json.dumps(
            [fingerprint, scope, self.QUALITY_CAPABILITY_VERSION], sort_keys=True).encode()).hexdigest()
        old = previous.get("convergence", {})
        if (previous.get("version") == self.QUALITY_OPTIMIZATION_VERSION
                and old.get("input_key") == key):
            return dict(old)
        return {"input_key": key, "stagnant_attempts": 0, "attempts": []}

    @staticmethod
    def quality_record_failed_attempt(convergence, result, feedback):
        payload = result.model_dump(exclude_none=True) if result is not None else None
        convergence["stagnant_attempts"] += 1
        convergence["attempts"] = [*convergence.get("attempts", []), {
            "patch_hash": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
            "reason": feedback, "patches": payload}][-3:]

    def merge_quality_patches(self, project, episode, result, allowed, directions=None, confirmed_failed_ids=()):
        """固定字段取原值；仅合并未提交镜头的可修改字段，然后校验完整候选。

        Retain original fixed fields, merge only editable fields of unsubmitted shots, then validate the
        full candidate.
        """
        # #region debug-point A:merge-entry
        import os
        if os.getenv("QUALITY_DEBUG_URL"):
            import urllib.request
            try:
                urllib.request.urlopen(urllib.request.Request(os.environ["QUALITY_DEBUG_URL"], data=json.dumps({"sessionId": "quality-convergence", "runId": os.getenv("QUALITY_DEBUG_RUN", "pre-fix"), "hypothesisId": "A", "msg": "[DEBUG] merge-entry", "data": {"allowed": sorted(allowed), "patches": [p.shot_id for p in result.patches]}}).encode(), headers={"Content-Type": "application/json"}), timeout=2).read()
            except (OSError, ValueError):
                pass
        # #endregion
        originals = {s.id: s for s in episode.shots}
        patches = {}
        directions_by_id = {d["direction_id"]: d for d in (directions or [])}
        for patch in result.patches:
            if patch.shot_id not in originals:
                raise ValueError("修复引用了不存在的镜头：" + patch.shot_id)
            if patch.shot_id in patches:
                raise ValueError("修复重复返回了同一镜头：" + patch.shot_id)
            for direction_id in patch.direction_ids:
                if direction_id not in directions_by_id:
                    raise ValueError("修复引用了不存在的优化方向：" + direction_id)
                if patch.shot_id not in directions_by_id[direction_id]["editable_shot_ids"]:
                    raise ValueError("该镜头不在对应优化方向的修改范围：" + patch.shot_id)
            patches[patch.shot_id] = patch
        candidate, changes = [], []
        for before in episode.shots:
            patch = patches.get(before.id)
            update = {}
            retryable = (before.id in confirmed_failed_ids
                         and (before.remote.get("status") == "failed" and before.remote.get("checked_at")
                              or before.remote.get("status") == "submitting"))
            if patch and before.id in allowed and not before.clip and (not before.remote or retryable):
                update = patch.model_dump(exclude_none=True, include=self.QUALITY_REPAIR_FIELDS)
                if patch.speech_beats is not None:
                    update["speech_beats"] = [beat.model_copy(deep=True) for beat in patch.speech_beats]
                # 保留原已选变体；新绑定只采用模型提出的有效变体，不重置现有角度。
                # Retain selected variants; new bindings use only valid model-proposed variants without resetting
                # existing angles.
                ids = update.get("asset_ids", before.asset_ids)
                variants = {aid: index for aid, index in before.asset_variants.items() if aid in ids}
                variants.update({aid: index for aid, index in (update.get("asset_variants") or {}).items()
                                 if aid in ids and aid not in before.asset_ids})
                if "asset_ids" in update or "asset_variants" in update:
                    update["asset_variants"] = variants
            updated = before.model_copy(deep=True, update=update)
            candidate.append(updated)
            if updated != before:
                changes.append(before.id)
        # Remove only a redundant equality annotation whose remaining state is
        # already an exact match. Never infer semantic equivalence or change a
        # frozen shot to accommodate a patch.
        for previous, shot in zip(candidate, candidate[1:], strict=False):
            if shot.id not in changes or shot.continuity != "continue":
                continue
            prefix = rf"与(?:镜头|镜)\s*{previous.order}\s*结束状态(?:逐字)?一致[：:]\s*"
            state = re.sub("^" + prefix, "", shot.start_state, count=1)
            if state == previous.end_state:
                shot.start_state = state
        changes = [after.id for before, after in zip(episode.shots, candidate, strict=True) if after != before]
        # #region debug-point B:merge-validation
        if os.getenv("QUALITY_DEBUG_URL"):
            try:
                urllib.request.urlopen(urllib.request.Request(os.environ["QUALITY_DEBUG_URL"], data=json.dumps({"sessionId": "quality-convergence", "runId": os.getenv("QUALITY_DEBUG_RUN", "pre-fix"), "hypothesisId": "B", "msg": "[DEBUG] merge-validation", "data": {"changes": changes, "beats": {s.id: [b.model_dump() for b in s.speech_beats] for s in candidate if s.id in changes}}}).encode(), headers={"Content-Type": "application/json"}), timeout=2).read()
            except (OSError, ValueError):
                pass
        # #endregion
        self.validate_plan(project, candidate)
        self.validate_storyboard_capabilities(project, candidate)
        self.validate_storyboard_speech(project, episode, candidate)
        # #region debug-point A:merge-accepted
        if os.getenv("QUALITY_DEBUG_URL"):
            try:
                urllib.request.urlopen(urllib.request.Request(os.environ["QUALITY_DEBUG_URL"], data=json.dumps({"sessionId": "quality-convergence", "runId": os.getenv("QUALITY_DEBUG_RUN", "pre-fix"), "hypothesisId": "A", "msg": "[DEBUG] merge-accepted", "data": {"changes": changes}}).encode(), headers={"Content-Type": "application/json"}), timeout=2).read()
            except (OSError, ValueError):
                pass
        # #endregion
        return candidate, changes

    def quality_optimization_fingerprint(self, project, episode):
        content = {
            "brief": project.brief.model_dump(), "script": episode.script.model_dump(),
            "shots": [s.model_dump(include=self.QUALITY_PLAN_FIELDS | {"video_prompt"}) for s in episode.shots],
            "assets": [a.model_dump() for a in project.assets],
            "models": {key: spec.model_dump() for key, spec in self.settings.models.items()},
            "mode": self.settings.mode,
        }
        def canonical(value):
            if isinstance(value, dict):
                return {key: canonical(item) for key, item in value.items()}
            if isinstance(value, list):
                return [canonical(item) for item in value]
            if isinstance(value, float) and value.is_integer():
                return int(value)
            return value
        return hashlib.sha256(json.dumps(canonical(content), sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    async def apply_quality_candidate(self, project, episode, candidate, changes, directions, rounds,
                                      confirmed_failed_ids=()):
        """Apply validated fields identically for fresh and locally recovered patches."""
        from app.domain import ShotPlan

        original = ShotPlan(shots=[s.model_copy(deep=True) for s in episode.shots])
        changed_fields = {
            after.id: sorted(field for field in self.QUALITY_REPAIR_FIELDS
                             if getattr(before, field) != getattr(after, field))
            for before, after in zip(original.shots, candidate, strict=True) if after.id in changes}
        for direction in directions:
            applied = direction.setdefault("applied_changes", {})
            for sid, fields in changed_fields.items():
                if sid in direction["editable_shot_ids"]:
                    applied[sid] = sorted(set(applied.get(sid, [])) | set(fields))
        await run_io(self.save_note, project.id, "quality", {
            "scope": f"第 {episode.script.number} 集自动分镜修复", "round": rounds,
            "original": original.model_dump(), "changed_shot_ids": changes,
            "changed_fields": changed_fields, "directions": directions})
        for shot, updated in zip(episode.shots, candidate, strict=True):
            if shot.id in changes:
                for field in self.QUALITY_REPAIR_FIELDS:
                    setattr(shot, field, getattr(updated, field))
                shot.video_prompt = canonical_video_prompt(project, shot)
                if shot.id not in confirmed_failed_ids:
                    shot.request = {}
                shot.preflight = {}
        episode.output = {}
        state = episode.storyboard_draft.setdefault("quality_optimization", {})
        state["pending_input_key"] = None
        state["convergence"] = self.quality_convergence_state(project, episode, {})
        await run_io(self.save, project)

    async def recover_reference_quality_patch(self, project, episode, targets, job):
        """Revalidate saved reference failures locally before any new paid review or audio."""
        from pydantic import ValidationError

        previous = episode.storyboard_draft.get("quality_optimization", {})
        if previous.get("fingerprint") != self.quality_optimization_fingerprint(project, episode):
            return
        key = self.quality_text_key(project, episode)
        if project.text_cache.get(key, {}).get("status") in {"submitting", "invalid", "received", "ready"}:
            return
        allowed = {s.id for s in targets if not s.remote and not s.clip}
        if not allowed:
            return
        for attempt in reversed(previous.get("convergence", {}).get("attempts", [])):
            if "画面出现未绑定的人物" not in attempt.get("reason", "") or not attempt.get("patches"):
                continue
            try:
                result = prompts.StoryboardVisualRepair.model_validate(attempt["patches"])
                directions = [dict(d) for d in previous.get("directions", [])]
                candidate, changes = self.merge_quality_patches(project, episode, result, allowed, directions)
            except (ValueError, ValidationError):
                continue
            if not changes:
                continue
            await self.apply_quality_candidate(
                project, episode, candidate, changes, directions, previous.get("rounds", 0))
            previous.update(status="repairing", directions=directions, feedback="已本地复用通过校验的历史修订。",
                            fingerprint=self.quality_optimization_fingerprint(project, episode))
            await run_io(self.save, project)
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                         "历史人物参考误判已解除，已复用保存的修订，未重复请求文本模型")
            return

    async def optimize_episode_preflight(self, project, episode, job, shot_ids=None, confirmed_failed_ids=()):
        """一次操作内依次采用局部修复、定向修复、简化拍法，直到复查通过。

        Apply local fixes, targeted fixes and simplified filming sequentially within one operation until
        the recheck passes.
        """
        from app.domain import ShotPlan
        job = {**job, "_quality_structural_repair": True}

        targets = [s for s in episode.shots if not s.clip and s.request
                   and (not shot_ids or s.id in shot_ids)
                   and (not s.remote or s.id in confirmed_failed_ids and s.remote.get("status") == "failed"
                        and s.remote.get("checked_at")
                        or s.id in confirmed_failed_ids and s.remote.get("status") == "submitting"
                        and job.get("payload", {}).get("allow_unconfirmed_retry") is True)]
        if not targets:
            return
        previous = episode.storyboard_draft.get("quality_optimization", {})
        pending_key = self.quality_text_key(project, episode)
        # There is one optimization record per episode: disjoint repairs must not replace
        # an unresolved record belonging to another shot.
        if project.text_cache.get(pending_key, {}).get("status") in {"submitting", "invalid"}:
            self.require_quality_text_results(project, episode, episode.shots)
        pending_scope = set(previous.get("pending_shot_ids", []))
        if (project.text_cache.get(previous.get("pending_input_key"), {}).get("status") in {"received", "ready"}
                and pending_scope and not pending_scope.intersection(s.id for s in targets)):
            raise TextSubmissionUnconfirmed("自动优化文本结果待核实；请先恢复已有优化补丁，不能覆盖其记录")
        self.require_quality_text_results(project, episode, targets)
        reusable_pending = (
            pending_key if project.text_cache.get(pending_key, {}).get("status") in {"ready", "received"}
            and previous.get("fingerprint") == self.quality_optimization_fingerprint(project, episode) else None)
        convergence = self.quality_convergence_state(project, episode, previous)
        if convergence["stagnant_attempts"] >= self.QUALITY_STAGNATION_LIMIT and not reusable_pending:
            raise ValueError(self.quality_pause_message(previous))
        # Apply a received visual repair against its original narration before changing that narration.
        audio_changed = (set() if reusable_pending
                         else await self.repair_narration_timing(
                             project, episode, targets, job, confirmed_failed_ids=confirmed_failed_ids))
        if not reusable_pending:
            self.require_narration_repairs_ready(targets)
        # 同任务恢复沿用已持久化轮数；文本层负责未知提交状态和结果缓存。
        # Task recovery reuses persisted round counts; the text layer handles unknown submissions and
        # result caching.
        rounds = (previous.get("rounds", 0)
                  if previous.get("job_id") == job["id"]
                  and previous.get("version") == self.QUALITY_OPTIMIZATION_VERSION else 0)
        round_limit = min(rounds + self.QUALITY_REPAIR_ROUNDS, self.QUALITY_REPAIR_TOTAL_ROUNDS)
        feedback = previous.get("feedback", "")
        message = "本次自动优化尚未收敛，进度已保存，可继续自动优化。"
        allowed = {s.id for s in targets}
        # 旧建议可能包含不可执行的 speech_plan 拆分，重新编译为兼容的节拍方向。
        # Old suggestions may contain unsupported speech_plan splits; recompile them into compatible beat
        # directions.
        directions = (previous.get("directions", []) if reusable_pending else self.normalize_quality_directions(
            episode, [d for d in previous.get("directions", []) if d.get("status") != "resolved"
                      and not audio_changed.intersection(d.get("target_shot_ids", []))],
            {s.id for s in targets}))
        for shot in targets:
            ensure_speech_beats(shot)
        convergence = self.quality_convergence_state(
            project, episode, {"version": self.QUALITY_OPTIMIZATION_VERSION, "convergence": convergence})
        await run_io(self.save, project)
        # Reuse the immediate structural preflight, including blocked results. A failed
        # patch does not change inputs and needs another repair, not another review.
        checked_fingerprints = None
        if (any(s.preflight.get("technical_issues") for s in targets)
                and all(s.preflight.get("status") in {"passed", "blocked"}
                        and s.preflight.get("structural_review")
                        and s.preflight.get("checked_fingerprint") == self.preflight_fingerprint(project, episode, s)
                        and (s.preflight["status"] == "blocked"
                             or s.preflight.get("fingerprint") == s.preflight["checked_fingerprint"])
                        for s in targets)):
            checked_fingerprints = [self.preflight_fingerprint(project, episode, s) for s in targets]
        while True:
            review_job = {**job, "_quality_structural_repair": True, "_quality_directions": directions}
            current_fingerprints = [self.preflight_fingerprint(project, episode, s) for s in targets]
            if not reusable_pending and current_fingerprints != checked_fingerprints:
                await self.production_preflight(project, review_job, [(episode, targets)], strict=False)
                checked_fingerprints = [self.preflight_fingerprint(project, episode, s) for s in targets]
                # Preflight can normalize audio plans and canonical prompts. Track
                # the actual repair input after that normalization, not its old draft.
                convergence["input_key"] = self.quality_convergence_state(
                    project, episode, {})["input_key"]
            blocked = (targets if reusable_pending
                       else [s for s in targets if s.preflight.get("status") == "blocked"])
            if not blocked:
                episode.storyboard_draft["quality_optimization"] = {
                    "version": self.QUALITY_OPTIMIZATION_VERSION, "status": "passed",
                    "rounds": rounds, "job_id": job["id"], "convergence": convergence,
                    "directions": [{**d, "status": "resolved"} for d in directions]}
                await run_io(self.save, project)
                return
            issues = [{**d, "fix": d["instruction"]} for d in directions] if reusable_pending else []
            for shot in blocked:
                for issue in shot.preflight.get("technical_issues", []):
                    if issue not in issues:
                        issues.append(issue)
            if not issues and not reusable_pending:
                message = "预检仍有声音或素材状态待处理，修复进度已保存，可继续自动优化。"
                break
            if not reusable_pending and (
                    rounds >= round_limit or convergence["stagnant_attempts"] >= self.QUALITY_STAGNATION_LIMIT):
                break
            original = ShotPlan(shots=[s.model_copy(deep=True) for s in episode.shots])
            previous_directions = {d["direction_id"]: d for d in directions}
            if not reusable_pending:
                directions = self.build_quality_directions(episode, issues, {s.id for s in targets})
            for direction in directions:
                direction["applied_changes"] = previous_directions.get(
                    direction["direction_id"], {}).get("applied_changes", {}).copy()
            allowed = ({s.id for s in targets} & set(previous.get("pending_shot_ids") or [s.id for s in targets])
                       if reusable_pending else {sid for d in directions for sid in d["editable_shot_ids"]})
            if not allowed:
                message = "当前问题没有可修改的未提交镜头；已完成镜头保留，请调整制作方案。"
                break
            if reusable_pending and previous.get("fingerprint") != self.quality_optimization_fingerprint(
                    project, episode):
                reusable_pending = None
            context_ids = allowed | {sid for d in directions for sid in d["context_shot_ids"]}
            for index, shot in enumerate(original.shots):
                if shot.id in allowed:
                    context_ids.update(s.id for s in original.shots[max(0, index - 1):index + 2])
            context_assets = {aid for s in original.shots if s.id in context_ids for aid in s.asset_ids}
            task = (
                "修复生成前技术问题，直接修改分镜的画面、运镜、起始/结束状态、衔接方式、节拍和声效。"
                "补足有依据的空间/时间转场，简化动作密度并明确动作时间，保持剧本事实和剧情结果。"
                "镜头 id/order/duration、所有台词和逐句声音计划严格保留。"
                "speech_window 是现有配音有声范围，不得将 speech_beats 延长到窗外。"
                "优先调整 visual 的切镜/动作时刻配合配音，允许配音结束后留静默反应或环境声。"
                "已提交或已完成镜头以及范围外镜头逐字段保留，围绕它们调整相邻未提交镜头。"
                "只允许修改这些镜头：" + json.dumps(sorted(allowed), ensure_ascii=False)
                + "\n已确认剧本：" + episode.script.model_dump_json()
                + "\n参考素材固定设定：" + json.dumps([
                    a.model_dump(include={"id", "kind", "name", "description", "invariants"})
                    for a in project.assets if a.id in context_assets or a.kind == "character"],
                    ensure_ascii=False)
                + "\n全集剧情节拍（用于远距离伏笔与结果核对）："
                + json.dumps([s.model_dump(include={"id", "order", "beat", "narration"})
                              for s in original.shots], ensure_ascii=False)
                + "\n来源：" + project.brief.source[:12000]
                + ("（来源已截断，以已确认剧本为准）" if len(project.brief.source) > 12000 else "")
                + "\n模型约束：" + json.dumps(self.settings.storyboard_video_constraints(project.brief),
                                             ensure_ascii=False)
                + "\n逐对衔接硬约束（不可修改端原值必须保留）："
                + json.dumps(self.quality_continuity_constraints(original.shots, allowed), ensure_ascii=False)
                + "\n执行优先级：固定字段、已完成镜头的真实状态和模型能力高于审稿具体措辞。"
                "不新增旁白，不假设已完成镜头会被修改。建议与固定边界冲突时改用等效画面。"
                "具名人物实际出镜必须绑定其已确认人物参考；不得只写姓名而省略参考。"
            )
            strategy = (
                "一次落实全部优化方向：关联镜头共同修复，同镜的画面、运镜和起止状态同步统一；"
                "仅修改对应镜头及必要的相邻衔接。" if rounds < 1 else
                "针对剩余问题重做连接依据；改变此前未解决问题的拍法，逐对核对相邻状态。" if rounds < 2 else
                "简化拍法：每镜最多一个主动作和一段反应，减少平行事件与镜内切换；"
                "以现有日期、门口、视线等建立时间与空间桥接，保留核心事实、结果和已确认台词。")
            if convergence["stagnant_attempts"]:
                strategy = (
                    "上一方案没有有效进展。本轮先对照固定邻镜的完整画面和起止状态，"
                    "舍弃要求改旁白或重写固定邻镜的建议措辞，保留待解决的事实与结果。"
                    "用可修改镜头内的单一动作、构图、道具变化和反应重新设计拍法。"
                    "不能仅重复原字段，也不能撤销前镜已发生的变化；"
                    "具名人物出镜同时补全其已确认参考绑定。"
                    + ("最后一次策略：进一步简化动作，不再沿用前两次失败的拍法。"
                       if convergence["stagnant_attempts"] > 1 else ""))
            prompt = prompts.render("production/storyboard_visual_repair.md", context=task,
                                    strategy=strategy, editable=json.dumps(sorted(allowed), ensure_ascii=False),
                                    round_number=rounds + 1, feedback=feedback,
                                    content=json.dumps({"shots": [
                                        self.quality_shot_content(s, self.QUALITY_PLAN_FIELDS)
                                        for s in original.shots if s.id in context_ids]},
                                        ensure_ascii=False),
                                    issues=json.dumps({"directions": directions}, ensure_ascii=False))
            input_key = reusable_pending or hashlib.sha256(
                (prompt + prompts.StoryboardVisualRepair.__name__).encode()).hexdigest()
            episode.storyboard_draft["quality_optimization"] = {
                "version": self.QUALITY_OPTIMIZATION_VERSION, "status": "repairing",
                "job_id": job["id"], "rounds": rounds, "convergence": convergence,
                "attempt_round": rounds + 1, "feedback": feedback, "pending_input_key": input_key,
                "pending_shot_ids": sorted(allowed),
                "directions": directions,
                "fingerprint": self.quality_optimization_fingerprint(project, episode)}
            await run_io(self.save, project)
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集：{strategy} 自动优化第 {rounds + 1} 轮")
            try:
                if reusable_pending:
                    key, reusable_pending = reusable_pending, None
                    revised = await self.cached_text_result(project, key, prompts.StoryboardVisualRepair)
                else:
                    revised = await self.text(project, prompt, prompts.StoryboardVisualRepair, {"patches": []})
            except TextOutputError:
                # 已收到无效响应可以换更小的补丁重做；未知 POST/预算错误由文本层原样中止。
                # Retry received invalid responses with smaller patches; the text layer stops unknown POSTs and
                # budget errors unchanged.
                rounds += 1
                feedback = "上一轮输出未能解析；只返回涉及问题镜头的补丁，删除固定字段和无关镜头。"
                self.quality_record_failed_attempt(convergence, None, feedback)
                episode.storyboard_draft["quality_optimization"].update(
                    rounds=rounds, feedback=feedback, pending_input_key=None)
                await run_io(self.checkpoint, job, feedback)
                await run_io(self.save, project)
                continue
            rounds += 1
            episode.storyboard_draft["quality_optimization"].update(rounds=rounds)
            await run_io(self.save, project)
            try:
                candidate, changes = self.merge_quality_patches(
                    project, episode, revised, allowed, directions, confirmed_failed_ids=confirmed_failed_ids)
            except ValueError as error:
                feedback = (
                    "上一轮拍法未通过执行校验，原分镜保留。请直接解决：" + str(error)
                    + "\n被拒绝的补丁（未应用）："
                    + revised.model_dump_json(exclude_none=True)
                    + "\n修正这份补丁中的冲突，保留其中已解决各优化方向的修改；"
                    "不要从原分镜重新猜测，不重复提交同一冲突。")
                self.quality_record_failed_attempt(convergence, revised, str(error))
                episode.storyboard_draft["quality_optimization"]["feedback"] = feedback
                episode.storyboard_draft["quality_optimization"]["pending_input_key"] = None
                await run_io(self.save, project)
                await run_io(self.checkpoint, job, feedback + "；系统将自动重新修订")
                continue
            if not changes:
                feedback = (
                    "上一轮未改变任何有效字段，原问题未解决。对照固定邻镜真实状态重新设计"
                    "可修改镜头的画面/起止状态/衔接；不新增旁白，不要求修改已完成镜头。"
                    "\n上一轮无效补丁：" + revised.model_dump_json(exclude_none=True))
                self.quality_record_failed_attempt(convergence, revised, "未改变任何有效字段")
                episode.storyboard_draft["quality_optimization"]["feedback"] = feedback
                episode.storyboard_draft["quality_optimization"]["pending_input_key"] = None
                await run_io(self.save, project)
                await run_io(self.checkpoint, job, feedback + "；系统将自动切换修复策略")
                continue
            await self.apply_quality_candidate(
                project, episode, candidate, changes, directions, rounds, confirmed_failed_ids)
            convergence = episode.storyboard_draft["quality_optimization"]["convergence"]
            await self.repair_narration_timing(
                project, episode, targets, job, confirmed_failed_ids=confirmed_failed_ids)
            self.require_narration_repairs_ready(targets)
            await self.prepare_reference_capabilities(project, episode, targets, job)
            feedback = "上一轮补丁已应用。请依据重新审查的剩余问题继续，不重复已解决的修改。"
        fingerprint = self.quality_optimization_fingerprint(project, episode)
        stalled = convergence["stagnant_attempts"] >= self.QUALITY_STAGNATION_LIMIT or not allowed
        if stalled:
            message = (
                "自动优化未取得有效进展，已停止重复提交，已完成内容保留。"
                "请调整对应镜头的拍法或修改意见后继续；相同输入不会再次付费尝试。"
                "具体原因：" + (convergence["attempts"][-1]["reason"][:400]
                              if convergence.get("attempts") else message))
        elif any(s.preflight.get("technical_issues") for s in targets):
            message = ("本批修复进度已保存，系统会自动继续优化，无需再次点击。"
                       if rounds < self.QUALITY_REPAIR_TOTAL_ROUNDS else
                       "自动优化达到本任务轮数上限，尚存问题和修复依据已保存，任务尚未完成。")
        episode.storyboard_draft["quality_optimization"] = {
            "version": self.QUALITY_OPTIMIZATION_VERSION, "status": "needs_edit" if stalled else "paused",
            "job_id": job["id"], "rounds": rounds, "convergence": convergence,
            "fingerprint": fingerprint, "message": message, "feedback": feedback, "directions": directions}
        for shot in targets:
            if shot.preflight.get("status") == "blocked":
                shot.preflight["optimization"] = {
                    "status": "needs_edit" if stalled else "paused", "message": message}
                shot.preflight["remedies"] = [
                    {"action": "edit" if stalled else "optimize",
                     "label": "修改镜头" if stalled else "继续自动优化", "description": message}]
        await run_io(self.save, project)
        await run_io(self.checkpoint, job, message)

    @staticmethod
    def quality_reasons(review, limit=2):
        return "；".join(f"{i.location}：{i.evidence[:100]}" for i in review.optimization_issues[:limit])

    @staticmethod
    def creative_changes(before, after):
        """以实际字段差异描述已应用的修改，不把修改建议当作修改结果。

        Describe applied changes from actual field differences, never treating suggestions as completed
        edits.
        """
        if "candidates" in before:
            fields = {"script": "剧本正文", "hook": "开场", "synopsis": "梗概", "cliffhanger": "结尾悬念"}
            old_items = [e for c in before["candidates"] for e in c["episodes"]]
            new_items = [e for c in after["candidates"] for e in c["episodes"]]
            labels = [label for key, label in fields.items()
                      if any(old[key] != new[key] for old, new in zip(old_items, new_items, strict=False))]
            if any(old["rationale"] != new["rationale"]
                   for old, new in zip(before["candidates"], after["candidates"], strict=False)):
                labels.append("创作方向")
            return labels
        key = "shots" if "shots" in before else "prompts"
        fields = ({"visual": "镜头画面", "beat": "镜头节拍", "camera": "运镜",
                   "start_state": "镜头起始状态", "end_state": "镜头结束状态", "continuity": "动作承接方式", "narration": "对白/旁白",
                   "narration_start": "旁白开始时间", "audio_source": "声音来源",
                   "speech_plan": "逐句声音计划",
                   "sound": "声效", "asset_ids": "素材绑定", "asset_variants": "素材变体"}
                  if key == "shots" else {"prompt": "视频提示词"})
        return [label for field, label in fields.items()
                if any(old.get(field) != new.get(field) for old, new in zip(before[key], after[key], strict=False))]

    async def review_creative(self, project, job, scope, content, *, script_reasoning=False):
        prompt = prompts.render("production/creative_review.md", request=prompts.context(project),
                                content=json.dumps({"scope": scope, **content}, ensure_ascii=False))
        directions = content.get("confirmed", {}).get("repair_directions", [])
        if directions:
            prompt += (
                "\n本次为按优化方向逐镜修改后的复查。对 repair_directions 中每个 direction_id，"
                "必须在 direction_checks 返回且仅返回一条检查：direction_id、status（resolved/unresolved）、"
                "evidence（引用修改后的具体字段，说明原问题是否解决）。"
                "检查 instruction 是否已落实，不把模型声称已修改当作证据；仅改措辞或无关字段不算解决。"
                "未解决的方向继续给出可执行问题，已解决的方向不重复；同时指出新出现的真实技术冲突。")
        await run_io(self.checkpoint, job, scope + "：评估吸引力、观赏性与同类型优秀作品的创作标准")
        mock = {
                "issues": [], "assessments": [{"dimension": dimension, "level": "strong",
                                              "evidence": "离线流程示例，不代表真实内容或受众评价", "fix": ""}
                                             for dimension in prompts.QUALITY_DIMENSIONS],
                "direction_checks": [{"direction_id": d["direction_id"],
                                      "status": "resolved" if d.get("applied_changes") else "unresolved",
                                      "evidence": "离线流程示例，不代表实际内容质量"}
                                     for d in directions]}
        with text_task("script" if script_reasoning else "default"):
            try:
                review = await self.text(project, prompt, prompts.CreativeReview, mock)
            except TextOutputError as error:
                # 已收到无效响应才重新审查。未知提交、预算、供应商异常不进入此分支。
                # Rereview only received invalid responses; unknown submissions, budget errors and provider
                # exceptions do not enter this branch.
                # 同输入和同轮的恢复提示词稳定，重启后复用缓存，不重复支付已完成恢复请求。
                # Recovery prompts remain stable for identical inputs and rounds; reuse caches after restart
                # without repaying completed requests.
                for attempt in range(1, self.QUALITY_REVIEW_FORMAT_ROUNDS + 1):
                    await run_io(self.checkpoint, job, scope + f"：正在自动恢复审稿格式，第 {attempt} 次")
                    retry_prompt = prompt + (
                        f"\n审稿格式恢复第 {attempt} 次：上一响应未通过结构校验，"
                        "请重新审查上面的同一份实际内容，不把无法解析的响应当作通过。"
                        "严格按 JSON Schema 返回；direction_checks 仅写 direction_id、status、evidence 和可选 fix。"
                        "每段 evidence/fix 控制在120字以内，最多12条 issues，避免截断；"
                        "保留真实技术冲突和未解决方向，不降低质检标准。")
                    try:
                        review = await self.text(project, retry_prompt, prompts.CreativeReview, mock)
                        break
                    except TextOutputError as retry_error:
                        if attempt == self.QUALITY_REVIEW_FORMAT_ROUNDS:
                            raise retry_error from error
        await run_io(self.save_note, project.id, "quality",
                     {"scope": scope, "passed": not review.blocking,
                      "mock": self.settings.mode == "mock", **review.model_dump()})
        return review

    async def refine_creative(self, project, job, scope, task, result, context, *,
                              on_draft=None, prepare_revision=None):
        """最多两轮自动修订；剩余编辑意见保存为建议，返回可用结果继续。

        Automatically revise at most twice; save remaining editorial comments as suggestions and
        continue with usable results.
        """
        def identity(value):
            if hasattr(value, "candidates"):
                return [(c.id, c.title, c.rationale if c.episodes[0].number > 1 else None,
                         [e.number for e in c.episodes]) for c in value.candidates]
            if hasattr(value, "prompts"):
                return [(p.shot_id, p.duration) for p in value.prompts]
            return [(s.id, s.order, s.duration) for s in value.shots]

        if on_draft:
            await on_draft(result, 0)
        try:
            review = await self.review_creative(project, job, scope,
                                                {"context": context, "draft": result.model_dump()},
                                                script_reasoning=hasattr(result, "candidates"))
        except (TextOutputError, TextSubmissionUnconfirmed) as error:
            # 可选润色保留有效稿与未知请求；技术审查、预算和供应商异常仍向上抛出。
            # Optional polishing retains valid drafts and unknown requests; propagate technical-review, budget
            # and provider errors.
            reason = ("原请求结果待确认，不重复提交" if isinstance(error, TextSubmissionUnconfirmed)
                      else "输出截断" if error.finish_reason == "length" else "格式恢复未成功")
            message = scope + f"：审稿{reason}，已保留可用内容，继续制作"
            await run_io(self.save_note, project.id, "quality",
                         {"scope": scope, "optimization": "deferred", "rounds": 0,
                          "passed": False, "revision_note": message,
                          "mock": self.settings.mode == "mock"})
            await run_io(self.checkpoint, job, message)
            return result
        original = result.model_dump()
        initial_issues = [issue.model_dump() for issue in review.optimization_issues]
        rounds, rejected = 0, ""
        for round_number in range(1, 3):
            if not review.optimization_issues:
                break
            await run_io(self.checkpoint, job,
                         f"{scope}：{self.quality_reasons(review)}；正在自动优化第 {round_number} 轮")
            prompt = prompts.render("production/creative_revision.md",
                                    task=task + f"\n本次为第 {round_number} 轮自动优化，直接落实尚未解决的意见。",
                                    content=result.model_dump_json(), issues=review.model_dump_json())
            try:
                if hasattr(result, "candidates"):
                    # Preserve paid full-revision caches and uncertain POST identities on upgrades.
                    revised = self.completed_script(project, prompt, type(result), legacy_unprofiled=True)
                    if revised is None:
                        if self.unresolved_text(project, prompt, type(result)):
                            revised = await self.text(project, prompt, type(result), result.model_dump())
                        else:
                            patch_prompt = prompts.render(
                                "production/script_patch.md",
                                task=task + f"\n本次为第 {round_number} 轮自动优化，直接落实尚未解决的意见。",
                                content=result.model_dump_json(), issues=review.model_dump_json())
                            with text_task("script"):
                                patches = await self.text(
                                    project, patch_prompt, prompts.ScriptRevision, {"patches": []})
                            revised = self.merge_script_revision(
                                result, patches, allow_rationale=(
                                    all(c.episodes[0].number == 1 for c in result.candidates)
                                    and prepare_revision is None))
                else:
                    revised = await self.text(project, prompt, type(result), result.model_dump())
            except (TextOutputError, TextSubmissionUnconfirmed) as error:
                reason = ("原请求结果待确认，不重复提交" if isinstance(error, TextSubmissionUnconfirmed)
                          else "输出截断" if error.finish_reason == "length" else "格式无效")
                rejected = f"修订{reason}，已保留上一版可用内容"
                break
            except ScriptRevisionError:
                rejected = "审稿优化引用了未知、重复或不可修改的字段，已保留上一版有效修改"
                break
            if prepare_revision:
                try:
                    revised = await prepare_revision(revised)
                except ValueError:
                    rejected = "审稿优化超出了本次修改范围，已保留上一版有效修改"
                    break
            if hasattr(revised, "prompts"):
                durations = {p.shot_id: p.duration for p in result.prompts}
                for item in revised.prompts:
                    if item.duration is None:
                        item.duration = durations.get(item.shot_id)
            if identity(revised) != identity(result):
                rejected = "修订改变了标识、顺序或时长，已保留上一版可用内容"
                break
            if hasattr(revised, "shots"):
                # 素材绑定等硬约束不合格时保留上一版，避免编辑优化破坏可执行内容。
                # Retain the previous version when hard constraints such as asset bindings fail, preventing
                # editorial changes from breaking executable content.
                try:
                    self.validate_plan(project, revised.shots, revised.shots[0].order, len(revised.shots))
                    self.validate_storyboard_capabilities(project, revised.shots)
                    episode = next(e for e in project.episodes
                                   if e.script.number == context["script"]["number"])
                    self.validate_storyboard_speech(project, episode, revised.shots)
                except ValueError:
                    rejected = "修订的素材或镜头结构不匹配，已保留上一版可用内容"
                    break
            if revised == result:
                rejected = "本轮未产生实际内容改动，已保留审稿意见，停止重复优化与复审"
                break
            if on_draft:
                await on_draft(revised, round_number)
            result = revised
            rounds = round_number
            try:
                review = await self.review_creative(
                    project, job, f"{scope}第 {round_number} 轮优化后",
                    {"context": context, "draft": result.model_dump()},
                    script_reasoning=hasattr(result, "candidates"))
            except (TextOutputError, TextSubmissionUnconfirmed) as error:
                reason = ("原请求结果待确认，不重复提交" if isinstance(error, TextSubmissionUnconfirmed)
                          else "输出截断" if error.finish_reason == "length" else "格式恢复未成功")
                rejected = f"复审{reason}，已保留本轮可用修订"
                break
        changes = self.creative_changes(original, result.model_dump())
        await run_io(self.save_note, project.id, "quality",
                     {"scope": scope, "optimization": "deferred" if rejected else "completed", "rounds": rounds,
                      "passed": not rejected and not review.blocking, "mock": self.settings.mode == "mock",
                      "revision_note": rejected, "initial_issues": initial_issues,
                      "changes": changes, **review.model_dump()})
        message = (f"{scope}：已完成 {rounds} 轮自动优化，继续制作"
                   if rounds else f"{scope}：已完成文本评价，继续制作")
        if rounds:
            directions = "；".join(i["fix"][:90] for i in initial_issues[:2])
            message += f"；本次优化方向：{directions}"
            message += ("；已修订：" + "、".join(changes)
                        if changes else "；本轮未产生可应用的内容改动")
        if rejected:
            message += "；" + rejected
        elif review.optimization_issues:
            message += "，剩余编辑建议已保存：" + self.quality_reasons(review, 1)
        await run_io(self.checkpoint, job, message)
        return result

    @staticmethod
    def merge_script_revision(result, revision, *, allow_rationale=False):
        """Merge by stable identity, then validate the complete result without altering the source."""
        data = result.model_dump()
        candidates = {c["id"]: c for c in data["candidates"]}
        if len(candidates) != len(data["candidates"]):
            raise ScriptRevisionError("原候选标识不唯一")
        seen = set()
        for patch in revision.patches:
            if patch.candidate_id not in candidates or patch.candidate_id in seen:
                raise ScriptRevisionError("未知或重复候选")
            seen.add(patch.candidate_id)
            candidate = candidates[patch.candidate_id]
            if patch.rationale is not None:
                if not allow_rationale and patch.rationale != candidate["rationale"]:
                    raise ScriptRevisionError("创作方向不可修改")
                candidate["rationale"] = patch.rationale
            episodes = {e["number"]: e for e in candidate["episodes"]}
            if len(episodes) != len(candidate["episodes"]):
                raise ScriptRevisionError("原分集编号不唯一")
            seen_episodes = set()
            for episode in patch.episodes:
                if episode.number not in episodes or episode.number in seen_episodes:
                    raise ScriptRevisionError("未知或重复分集")
                seen_episodes.add(episode.number)
                episodes[episode.number].update(episode.model_dump(exclude={"number"}, exclude_none=True))
        return type(result).model_validate(data)

    async def video_preflight(self, project, episode, job, targets):
        """自动优化待生成镜头的提示词，保留已确认剧情和已提交任务。

        Optimize prompts for ungenerated shots while retaining confirmed plots and submitted tasks.
        """
        target_ids = {s.id for s in targets}
        if not target_ids:
            return []
        unresolved = []
        fields = {"id", "order", "duration", "visual", "camera", "start_state", "end_state", "continuity", "beat", "sound",
                  "narration", "narration_start", "audio_source", "speech_plan", "speech_beats", "asset_ids", "asset_variants", "video_prompt"}
        for start in range(0, len(episode.shots), 20):
            batch = episode.shots[start:start + 20]
            editable = [s for s in batch if s.id in target_ids and not s.clip
                        and (not s.remote or s.remote.get("status") == "failed"
                             or s.remote.get("status") == "submitting"
                             and job.get("payload", {}).get("allow_unconfirmed_retry") is True)]
            if not editable:
                continue
            assets = {aid for s in batch for aid in s.asset_ids}
            content = {
                    "review_standard": ("technical-structural-repair-v7" if job.get("_quality_structural_repair")
                                    else "audience-watchability-technical-v4"),
                "source": project.brief.source[:12000],
                "source_truncated": len(project.brief.source) > 12000,
                "script": episode.script.model_dump(),
                "episode_beats": [{"order": s.order, "beat": s.beat} for s in episode.shots],
                "shots": [self.quality_shot_content(s, fields) for s in batch],
                "neighbors": [self.quality_shot_content(s, fields) for s in
                              episode.shots[max(0, start - 2):start] + episode.shots[start + 20:start + 22]],
                "assets": [a.model_dump(include={"id", "kind", "name", "description", "invariants"})
                           for a in project.assets if a.id in assets],
            }
            scope = f"第 {episode.script.number} 集镜头 {batch[0].order}–{batch[-1].order}生成前"
            content["editable_shot_ids"] = [s.id for s in editable]
            content["fixed_shot_ids"] = [s.id for s in episode.shots if s.id not in target_ids]
            content["boundary_constraints"] = self.quality_continuity_constraints(
                episode.shots, {s.id for s in editable})
            content["repair_feasibility_contract"] = (
                "所有旁白、声音计划、镜头时长及 fixed_shot_ids 都固定；只对可修改镜头提出可执行修复。"
                "不能要求新增台词或重写已生成镜头；优先用现有动作、构图、道具及反应表达相同因果。"
                "人物执行已有剧情中的操作不必须额外说出口头指令，"
                "不能仅因没有指令台词把可见的操作因果判为严重技术冲突。"
                "具名人物出镜须有对应参考，真实跨镜状态矛盾仍要报告。"
                "cut 不撤销同一事件已发生的事实；前镜渗水后，后镜须承接湿润状态与后续进展。"
                "等效拍法已解决根因时判 resolved，不因未照抄不可执行建议而继续阻断。")
            if job.get("_quality_structural_repair"):
                batch_directions = [
                    d for d in job.get("_quality_directions", [])
                    if set(d["editable_shot_ids"]) & {s.id for s in editable}
                    and self.quality_issue_shot_ids(episode, d, {s.id for s in editable})]
                if batch_directions:
                    content["repair_directions"] = batch_directions
                content["technical_review_contract"] = (
                    "本次复查自动修复后的技术可执行性，必须根据当前实际内容判断尚存冲突。"
                    "editable_shot_ids 是本次待提交范围；已生成镜头仅作衔接上下文，"
                    "只涉及已生成镜头自身的修改建议保存在编辑意见，不阻断其他镜头。"
                    "跨镜问题必须明确指出待生成镜头的实际冲突，不能因前镜不可改而要求修改无关镜头。"
                    "cut 允许时间/空间/比喻层切换，已有日期旁白、门口/视线/脚步等可构成衔接依据；"
                    "不要求蒙太奇每次切场都拍人物离场，不要求人物必须同时入场。"
                    "只在有明确自相矛盾、关键动作无法兑现或严重时长过载时标 major/blocker；"
                    "无矛盾的可选衔接增强归 minor/editorial，不能把新增拍法当作当前缺陷。"
                    "逐对复查此前问题，已解决就不再重复；仍未解决或新出现的真实技术冲突必须指出。")
                content["technical_review_contract"] += (
                    "后期旁白 speech_plan 固定一条 narrator 完整台词，禁止建议拆分或向 delivery 写时间。"
                    "speech_beats 提供原文句段和画面同步时间计划；句间时间为估算，整体窗口来自配音实测。"
                    "speech_window 是已有音频的固定有声范围，不得建议把台词移动到窗外或延长音频。"
                    "有声窗口后保留静默反应、手势停顿或环境声不构成冲突；"
                    "speech_plan.end 是预留声音时段上限，不是实测发声结束点；"
                    "不得要求 speech_beats 延长到 speech_plan.end 来填满静默。"
                    "固定机位、主体静止、水汽飘动或光影微变不等于视频定格，"
                    "静默长度和是否出现新信息属于节奏建议，单凭这些不能判不可执行或 major。"
                    "不要求手势完整可读区间每秒都有旁白，也不能从估算节拍推断精确的逐词重读点。"
                    "需要同步时优先调整 visual 的切镜和动作时刻配合现有配音。"
                    "结合 speech_beats 与 visual 判断是否能同步，不因 speech_plan 未拆分而重复阻断。"
                    "优化方向的目的已由等效兼容拍法兑现时判 resolved，不要求照抄不兼容字段修改。")
            def fingerprint(target_content=content):
                return hashlib.sha256(json.dumps(target_content, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
            notes = await run_io(self.notes, project.id)
            cached = next((n["content"] for n in notes if n["kind"] == "quality" and isinstance(n.get("content"), dict)
                   and n["content"].get("scope") == scope
                   and n["content"].get("fingerprint") == fingerprint()), None)
            if cached:
                unresolved.extend(cached.get("technical_issues", []))
                continue
            confirmed = {**content, "shots": [{k: v for k, v in s.items() if k != "video_prompt"}
                                             for s in content["shots"]]}
            draft = prompts.PromptResult(prompts=[
                prompts.PromptItem(shot_id=s.id, duration=s.duration, prompt=s.video_prompt) for s in editable])
            task = (prompts.execution_prompt(project, episode.model_copy(update={"shots": editable}), episode)
                    + "\n仅优化待生成镜头的提示词。已确认剧情、镜头、旁白、素材与时长固定；"
                    "把审稿建议落实为动作、构图与清晰证据，不改写确认设定、不新增台词。")
            if job.get("_quality_structural_repair"):
                review = await self.review_creative(project, job, scope, {"confirmed": confirmed})
                result, final_review = draft, review.model_dump()
            else:
                result = await self.refine_creative(project, job, scope, task, draft, {"confirmed": confirmed})
                review_notes = await run_io(self.notes, project.id)
                final_review = next((n["content"] for n in sorted(review_notes, key=lambda n: (n["created_at"], n["id"]), reverse=True)
                                     if n["kind"] == "quality" and n["content"].get("scope") == scope
                                     and "rounds" in n["content"]), {})
            issues = [i for i in final_review.get("issues", [])
                      if i["severity"] == "blocker" or
                      (i["severity"] == "major" and i.get("category") in prompts.TECHNICAL_CATEGORIES)]
            direction_results = []
            if job.get("_quality_structural_repair") and content.get("repair_directions"):
                direction_results, remaining = self.quality_direction_results(review, content["repair_directions"])
                # 原方向未确认时继续保留，同时保留复查发现的新问题和 blocker。
                # Keep unconfirmed original directions alongside new issues and blockers found during rechecks.
                for issue in remaining:
                    index = next((index for index, current in enumerate(issues)
                                  if all(current.get(key) == issue.get(key)
                                         for key in ("category", "location", "evidence", "fix"))), None)
                    if index is None:
                        issues.append(issue)
                    else:
                        issue["severity"] = issues[index]["severity"]
                        issues[index] = issue
            if final_review.get("optimization") == "deferred":
                issues.append({"location": scope, "evidence": "生成前审稿未完成，不能确认技术冲突是否解决",
                               "fix": "选择优化并继续复审，或修改对应分镜/提示词后重查"})
            issues = [i for i in issues if self.quality_issue_shot_ids(episode, i, target_ids)]
            unresolved.extend(issues)
            by_id = {p.shot_id: p.prompt for p in result.prompts}
            for shot in editable:
                if shot.video_prompt == by_id[shot.id]:
                    continue
                model_id, _ = self.choose_shot_video_model(project, shot)
                request = await self.build_shot_video(project, shot, by_id[shot.id], model_id=model_id)
                shot.video_prompt = by_id[shot.id]
                shot.request = {**request, "_model_id": model_id}
            await run_io(self.save, project)
            content["shots"] = [self.quality_shot_content(s, fields) for s in batch]
            await run_io(self.save_note, project.id, "quality",
                         {"scope": scope, "optimization": "completed", "fingerprint": fingerprint(),
                          "technical_issues": issues,
                          "direction_results": direction_results,
                          "mock": self.settings.mode == "mock"})
        return unresolved
