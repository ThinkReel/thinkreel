# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""制作阶段编排；通过制作服务保存项目与任务断点。

Production stage orchestration; save project and task checkpoints through the production
service.
"""
from app.server.service.async_io import run_io
import asyncio
from app.domain.narration import estimate_narration, needs_voice, voice_window
from app.prompt import production as prompts
from app.domain import Asset, AssetSpec, Discovery, EpisodeScript, ScriptCandidate, PostProcess, ScriptResult, Shot, ShotPlan, Stage, uid
from app.domain.errors import Pending
from app.model.call_logging import diagnostic_context


class StageOperations:
    async def image_stage(self, project, job, stage):
        work = []
        for asset in project.assets:
            if stage == Stage.REFERENCES and job.get("payload", {}).get("asset_ids") \
                    and asset.id not in job["payload"]["asset_ids"]:
                continue
            base = prompts.render("production/reference.md", visual=asset.visual_prompt,
                                  invariants=asset.invariants, feedback=asset.feedback)
            if stage == Stage.REFERENCES:
                work.append((asset, asset.reference, base, "reference:" + asset.id,
                             "生成素材：" + asset.name))
            else:
                while len(asset.variants) < project.brief.variants_per_asset:
                    asset.variants.append({})
                for index, variant in enumerate(asset.variants):
                    labels = (["Front close-up", "Side medium shot", "Full-body wide shot", "Backlit silhouette"]
                              if project.brief.content_language == "en"
                              else ["近景正面", "中景侧面", "远景全身", "逆光轮廓"])
                    label = labels[index % 4]
                    variant["label"] = label
                    work.append((asset, variant, base + f"。变体：{label}，保持上述特征。",
                                 f"variant:{asset.id}:{index}", f"{asset.name} 变体 {index + 1}"))
        work = iter(work)
        state_lock = asyncio.Lock()
        stopped = asyncio.Event()
        errors = []

        async def worker():
            while not stopped.is_set():
                item = next(work, None)
                if item is None:
                    return
                asset, record, prompt, purpose, message = item
                try:
                    references = None
                    if stage == Stage.VARIANTS and record.get("status") != "ready":
                        _, spec = self.settings.choose("image", project.brief)
                        # MiniMax 仅支持人物参考；Seedream 可传场景/主题参考。
                        # MiniMax supports character references only; Seedream accepts scene/theme references.
                        if spec.provider == "seedream" or spec.provider == "minimax-image" and asset.kind == "character":
                            url = await run_io(self.media.remote_url, asset.reference)
                            references = [url] if url else None
                    async with state_lock:
                        if stopped.is_set():
                            return
                        await run_io(self.checkpoint, job, message)
                    if stopped.is_set():
                        return
                    with diagnostic_context(asset_id=asset.id, image_purpose=purpose):
                        await self.image_with_recovery(project, job, asset, record, prompt, purpose,
                                                       references=references, state_lock=state_lock)
                except Exception as error:
                    errors.append(error)
                    stopped.set()
                    return

        workers = [asyncio.create_task(worker()) for _ in range(self.settings.max_inflight_images)]
        try:
            await asyncio.wait(workers)
        except BaseException:
            # 取消时等所有子任务的同步存档收尾，再让外层释放项目执行租约。
            # On cancellation, wait for synchronous child-task archiving before the outer scope releases the
            # project execution lease.
            for task in workers:
                task.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            raise
        if errors:
            # 普通失败等待已发出的请求归档，不取消它们或自动重提付费请求。
            # On ordinary failure, wait for issued requests to archive; do not cancel or automatically repeat
            # paid requests.
            raise errors[0]

    async def execute(self, job):
        project = await run_io(self.project, job["project_id"])
        english = project.brief.content_language == "en"
        def localized(zh, en):
            return en if english else zh
        if project.mode != self.settings.mode:
            raise ValueError("项目创建模式与当前运行模式不同；请复制新项目，避免混用测试素材和真实作品")
        stage = Stage(job["stage"])
        numbers = job["episode_numbers"]
        if stage == Stage.STORYBOARD and job.get("payload", {}).get("storyboard_operation") == "repair":
            await self.execute_storyboard_repair(project, job)
            return
        if stage == Stage.SCRIPT and job.get("payload", {}).get("script_operation") == "revise":
            await self.execute_script_revision(project, job)
            return
        if stage == Stage.OPTIMIZE:
            await self.optimize_quality(project, job, numbers)
            return
        if stage == Stage.AUTO:
            for _ in range(15):
                project = await run_io(self.project, job["project_id"])
                selected = numbers or [e.script.number for e in project.episodes]
                next_stage, reason = self.next_action(project, selected)
                await run_io(self.checkpoint, job, reason)
                if next_stage is None:
                    if (all(self.episode(project, n).storyboard_approved for n in selected)
                            and any(not s.clip and not s.remote and s.request
                                    and s.preflight.get("status") == "blocked"
                                    for n in selected for s in self.episode(project, n).shots)):
                        await self.execute({**job, "stage": Stage.VIDEO.value,
                                            "episode_numbers": selected, "_automatic": True})
                        continue
                    return
                targets = selected
                if next_stage == Stage.STORYBOARD:
                    count = project.brief.episode_seconds // project.brief.shot_seconds
                    targets = [n for n in selected if len(self.episode(project, n).shots) != count]
                elif next_stage == Stage.EDIT:
                    targets = [n for n in selected if self.export_ready(project, self.episode(project, n))]
                await self.execute({**job, "stage": next_stage.value, "episode_numbers": targets, "_automatic": True})
            raise Pending("制作流程继续")
        if stage == Stage.POSTPROCESS:
            await run_io(self.checkpoint, job, "音视频后处理", stage.value)
            result = await self.media.process(PostProcess.model_validate(job["payload"]))
            latest = await run_io(self.storage.get, "jobs", job["id"])
            latest["output"] = result
            await run_io(self.save_job, latest)
            return
        self.validate_stage(project, stage, numbers)
        await run_io(self.checkpoint, job, "开始 " + stage.value, stage.value)
        notes = (await run_io(self.creative_notes, project.id,
                             job["created_at"] if stage == Stage.SCRIPT else None)
                 if stage in {Stage.SCRIPT, Stage.DISCOVER, Stage.STORYBOARD} else [])
        if stage == Stage.SCRIPT:
            if project.candidates and all(len(c.episodes) == project.brief.episodes for c in project.candidates):
                return
            source = await self.source(project, job)
            _, text_spec = self.settings.choose("text", project.brief)
            reasoning = " · 深度推理" if text_spec.script_thinking == "enabled" else ""
            if reasoning and self.settings.mode == "mock":
                reasoning += "（离线模拟）"
            start = len(project.candidates[0].episodes) + 1 if project.candidates else 1
            for n in range(start, project.brief.episodes + 1):
                await run_io(self.checkpoint, job, f"编写第 {n} 集的三个剧本方案{reasoning}")
                mock = {"candidates": [
                    ScriptCandidate(id=project.candidates[i].id if project.candidates else uid(),
                        title=f"Rehearsal {i + 1}: {project.brief.title}" if english else f"预演方案 {i + 1}：{project.brief.title}",
                        rationale=localized("离线流程样例；真实创作请切换 real 或导入剧本",
                                            "Offline workflow sample. Use live models or import a script for creative production."),
                        episodes=[EpisodeScript(number=n, title=f"Episode {n}" if english else f"第 {n} 集", synopsis=source[:200],
                            script=source[:1000], hook=project.brief.title,
                            cliffhanger=localized("下一集继续", "To be continued") if n < project.brief.episodes else "")]).model_dump()
                    for i in range(3)]}
                prompt = prompts.script_prompt(project, source, n, notes=notes)
                result = self.completed_script(project, prompt, ScriptResult)
                if result is None:
                    result = await self.text(project, prompt, ScriptResult, mock)
                if len(result.candidates) != 3 or any(len(c.episodes) != 1 or c.episodes[0].number != n
                                                       for c in result.candidates):
                    raise ValueError("剧本分集结果须包含三个方案，且仅包含当前集")
                if len({c.id for c in result.candidates}) != 3:
                    raise ValueError("剧本方案 id 必须唯一")
                if project.candidates and {c.id for c in result.candidates} != {c.id for c in project.candidates}:
                    raise ValueError("分集剧本改变了既有方案标识")
                async def publish_script_draft(draft, round_number, number=n):
                    project.script_draft = {
                        "job_id": job["id"], "episode_number": number, "round": round_number,
                        "candidates": [c.model_dump() for c in draft.candidates],
                    }
                    await run_io(self.save, project)
                result = await self.refine_creative(
                    project, job, f"第 {n} 集剧本", prompt, result,
                    {"anchors": prompts.script_anchors(project), "source": source, "strategy": notes},
                    on_draft=publish_script_draft)
                if project.candidates:
                    by_id = {c.id: c for c in result.candidates}
                    if set(by_id) != {c.id for c in project.candidates}:
                        raise ValueError("分集剧本改变了既有方案标识")
                    for candidate in project.candidates:
                        candidate.episodes.extend(by_id[candidate.id].episodes)
                else:
                    project.candidates = result.candidates
                project.script_draft = {}
                await run_io(self.save, project)
            self.validate_scripts(project, project.candidates)
            return
        if stage == Stage.DISCOVER:
            if project.assets:
                return
            mock = {"assets": [
                AssetSpec(id="theme", kind="theme", name=localized("主题参考", "Theme reference"), description=project.brief.title,
                          visual_prompt=localized("电影摄影，主体处于画面中心，柔和自然光，", "Cinematic photography, centered subject, soft natural light, ") + project.brief.style,
                          invariants=project.brief.style).model_dump(),
                AssetSpec(id="scene", kind="scene", name=localized("主场景", "Main setting"), description=localized("剧本主场景", "The script's main setting"),
                          visual_prompt=localized("安静的室内，木桌、窗户与侧面自然光，", "Quiet interior, wooden table, window and natural side light, ") + project.brief.style,
                          invariants=localized("固定室内格局、木桌与侧面光", "Consistent room layout, wooden table and side lighting")).model_dump(),
            ]}
            result = await self.text(project, prompts.discover_prompt(project, notes=notes), Discovery, mock)
            if len({a.id for a in result.assets}) != len(result.assets) or not any(a.kind == "theme" for a in result.assets):
                raise ValueError("素材必须有唯一 id 和主题参考")
            project.assets = [Asset(**a.model_dump()) for a in result.assets]
            await run_io(self.save, project)
            return
        if stage in {Stage.REFERENCES, Stage.VARIANTS}:
            await self.image_stage(project, job, stage)
            return
        if stage == Stage.VIDEO and job.get("payload", {}).get("video_operation") not in {"retry", "check"}:
            ids = job.get("payload", {}).get("shot_ids")
            # 全部分镜统一做技术复查；发现结构问题交回同一自动修复链，
            # Technically recheck all storyboards; route structural issues back through the same automatic
            # repair chain,
            # 不再用独立 PromptResult 改写已确认的动作和衔接。
            # without using an independent PromptResult to rewrite confirmed actions and transitions.
            job = {**job, "_quality_structural_repair": True}
            selections = [
                (self.episode(project, number), [
                    s for s in self.episode(project, number).shots
                    if not s.clip and not s.remote and (not ids or s.id in ids)])
                for number in numbers]
            await self.production_preflight(project, job, selections, strict=False)
            for episode, targets in selections:
                if (any(s.preflight.get("status") == "blocked" for s in targets)
                        and episode.script.number not in job.get("_quality_batch_done", [])):
                    await self.optimize_episode_preflight(project, episode, job, shot_ids=ids)
        pending = False
        for number in numbers:
            episode = self.episode(project, number)
            await run_io(self.checkpoint, job, f"处理第 {number} 集")
            if stage == Stage.STORYBOARD:
                count = project.brief.episode_seconds // project.brief.shot_seconds
                constraints = self.settings.storyboard_video_constraints(project.brief)
                while len(episode.shots) < count:
                    start = len(episode.shots) + 1
                    batch_size = min(20, count - start + 1)
                    await run_io(self.checkpoint, job, f"第 {number} 集分镜 {start}–{start + batch_size - 1}")
                    characters = [a for a in project.assets if a.kind == "character"]
                    mock_assets = characters[:constraints["max_characters_per_shot"]] + [
                        a for a in project.assets if a.kind != "character"]
                    mock = {"shots": [Shot(order=i, duration=project.brief.shot_seconds,
                        beat=localized("开篇钩子", "Opening hook") if i == 1 else localized("推进与尾钩", "Development and closing hook"),
                        visual=episode.script.synopsis[:120], camera=localized("中景，缓慢推进", "Medium shot, slow push-in"),
                        narration=localized("故事从这里开始", "Our story begins.") if project.brief.voiceover else "",
                        speech_plan=[{"text": localized("故事从这里开始", "Our story begins."), "speaker": "narrator", "start": 0,
                                      "end": project.brief.shot_seconds, "source": "voiceover", "delivery": "narration"}]
                                    if project.brief.voiceover else [],
                        sound=localized("自然环境声", "Natural ambience"), asset_ids=[a.id for a in mock_assets]).model_dump()
                        for i in range(start, start + batch_size)]}
                    prompt = prompts.storyboard_prompt(project, episode, start, batch_size, notes=notes,
                                                       video_constraints=constraints)
                    result = await self.text(project, prompt, ShotPlan, mock)
                    result = await self.ensure_storyboard_plan(
                        project, episode, job, result, prompt, start, batch_size)
                    if {s.id for s in result.shots} & {s.id for s in episode.shots}:
                        raise ValueError("新分镜与已有镜头 id 重复")
                    result = await self.ensure_storyboard_capabilities(project, episode, job, result, prompt)
                    result = await self.ensure_storyboard_speech(project, episode, job, result, prompt)
                    async def publish_draft(draft, round_number, target_episode=episode):
                        # 草稿单独存档，不计入完成数量、不参与确认或视频生成。
                        # Archive drafts separately; exclude them from completion counts, confirmation and video
                        # generation.
                        target_episode.storyboard_draft = {
                            "job_id": job["id"], "round": round_number,
                            "shots": [s.model_dump(include={
                                "id", "order", "duration", "beat", "visual", "camera", "start_state", "end_state", "continuity",
                                "narration", "narration_start", "audio_source", "speech_plan", "sound", "asset_ids", "asset_variants",
                            }) for s in draft.shots],
                        }
                        await run_io(self.save, project)
                    result = await self.refine_creative(
                        project, job, f"第 {number} 集分镜 {start}–{start + batch_size - 1}",
                        prompt, result, {"script": episode.script.model_dump(),
                                        "strategy": notes,
                                        "assets": [{"id": a.id, "kind": a.kind, "name": a.name,
                                                    "description": a.description, "invariants": a.invariants,
                                                    "variants": [{"index": i, "label": v.get("label")}
                                                                 for i, v in enumerate(a.variants)]}
                                                   for a in project.assets],
                                        "history": [s.model_dump(include={"order", "visual", "camera", "beat", "start_state", "end_state", "continuity"})
                                                    for s in episode.shots[-12:]]},
                        on_draft=publish_draft)
                    result = await self.ensure_storyboard_plan(
                        project, episode, job, result, prompt, start, batch_size)
                    if {s.id for s in result.shots} & {s.id for s in episode.shots}:
                        raise ValueError("新分镜与已有镜头 id 重复")
                    result = await self.ensure_storyboard_capabilities(project, episode, job, result, prompt)
                    result = await self.ensure_storyboard_speech(project, episode, job, result, prompt)
                    for shot in result.shots:
                        shot.video_prompt, shot.request, shot.remote, shot.clip, shot.voice = "", {}, {}, {}, {}
                        shot.dialogue_check = {}
                        shot.narration_timing = estimate_narration(shot.narration, voice_window(shot))
                    episode.shots.extend(result.shots)
                    episode.storyboard_draft = {}
                    await run_io(self.save, project)
                    await self.revise_narrations(project, episode, job)
                self.validate_plan(project, episode.shots)
                self.validate_storyboard_capabilities(project, episode.shots)
            elif stage == Stage.PROMPTS:
                try:
                    self.validate_storyboard_capabilities(project, episode.shots)
                except ValueError:
                    await self.prepare_reference_capabilities(
                        project, episode, [s for s in episode.shots if not s.remote and not s.clip], job)
                for shot in episode.shots:
                    if shot.request and not shot.remote and not shot.clip:
                        await self.prepare_shot_video_model(project, shot, job)
                if all(s.request for s in episode.shots):
                    continue
                model_id, _ = self.settings.choose("video", project.brief)
                # 每次生成至多 20 条，已完成镜头复用文本缓存。
                # Generate at most 20 items per request; reuse text caches for completed shots.
                remaining = [s for s in episode.shots if not s.request]
                batch = episode.model_copy(update={"shots": remaining[:20]})
                await run_io(self.checkpoint, job,
                             f"第 {number} 集视频提示词：处理镜头 "
                             + "、".join(str(s.order) for s in batch.shots))
                mock = {"prompts": [{"shot_id": s.id, "prompt": f"{s.visual}，{s.camera}，{project.brief.style}"}
                                    for s in batch.shots]}
                result = await self.text(project, prompts.execution_prompt(project, batch, episode), prompts.PromptResult, mock)
                if len(result.prompts) != len(batch.shots) or {p.shot_id for p in result.prompts} != {s.id for s in batch.shots}:
                    raise ValueError("视频提示词与分镜不一一对应")
                durations = {s.id: s.duration for s in batch.shots}
                if any(p.duration is not None and p.duration != durations[p.shot_id] for p in result.prompts):
                    raise ValueError("提示词返回的时长与已确认分镜不一致，请修订提示词，保留原分镜")
                by_id = {p.shot_id: p.prompt for p in result.prompts}
                for shot in batch.shots:
                    shot_model_id, _ = self.choose_shot_video_model(project, shot, model_id)
                    if shot_model_id != model_id:
                        await run_io(self.checkpoint, job, f"第 {number} 集镜头 {shot.order}："
                                     f"多人参考自动适配 {model_id} → {shot_model_id}，单价不增加")
                    shot.video_prompt = by_id[shot.id]
                    shot.request = await self.build_shot_video(project, shot, model_id=shot_model_id)
                    shot.request["_model_id"] = shot_model_id
                await run_io(self.save, project)
                if len(remaining) > 20:
                    pending = True
            elif stage in {Stage.VIDEO, Stage.VOICE}:
                for shot in episode.shots:
                    if stage == Stage.VIDEO and job.get("payload", {}).get("shot_ids") \
                            and shot.id not in job["payload"]["shot_ids"]:
                        continue
                    operation = "生成视频" if stage == Stage.VIDEO else "生成配音"
                    await run_io(self.checkpoint, job, f"第 {number} 集镜头 {shot.order}：{operation}")
                    if stage == Stage.VIDEO:
                        payload = job.get("payload", {})
                        video_operation = payload.get("video_operation")
                        if video_operation in {None, "generate"} and not shot.clip and not shot.remote \
                                and shot.preflight.get("status") == "blocked":
                            continue
                        if video_operation == "retry":
                            try:
                                await self.execute_video_retry(project, shot, job)
                            except Pending:
                                pending = True
                            continue
                        if video_operation == "check":
                            if not shot.clip and not shot.remote.get("task_id"):
                                if shot.remote.get("status") != "submitting":
                                    raise ValueError("镜头提交状态已改变，请重新查看进度")
                                shot.remote.update(task_id=payload["task_id"], status="submitted")
                                await run_io(self.save, project)
                            try:
                                await self.video(project, shot, check_only=True)
                            except Pending:
                                await run_io(self.checkpoint, job, "镜头仍在生成，稍后可再次查看最新进度")
                            continue
                        try:
                            await self.video(project, shot)
                        except Pending:
                            pending = True
                    elif needs_voice(shot, project.brief):
                        if job.get("_automatic") and not self.voice_actionable(project, shot):
                            continue
                        try:
                            await self.prepare_voice_timing(project, shot)
                        except Exception as error:
                            message = self.failure_message(project, error, shot_id=shot.id, stage="voice")
                            shot.narration_timing["audio_issue"] = {
                                "fingerprint": self.voice_fingerprint(project, shot), "message": message}
                            await run_io(self.save, project)
                            await run_io(self.checkpoint, job,
                                         f"第 {number} 集镜头 {shot.order} 配音待局部优化，继续其他镜头：{message}")
                            continue
                        shot.narration_timing.pop("audio_issue", None)
                        if shot.voice.get("duration_status") == "over":
                            await run_io(self.checkpoint, job,
                                f"镜头 {shot.order} 配音实测 {shot.voice['seconds']:.2f} 秒，"
                                f"超过镜头 {shot.duration} 秒；请缩短旁白或调整镜头安排")
            elif stage == Stage.EDIT:
                if not episode.output or episode.output.get("reexport_required") or (job.get("payload", {}).get("reexport")
                                          and episode.output.get("export_job_id") != job["id"]):
                    await run_io(self.checkpoint, job, f"第 {number} 集：正在合成音视频与导出字幕")
                    issues = []
                    try:
                        issues = await self.prepare_export_audio(project, episode)
                        if any(issue["blocking"] for issue in issues):
                            raise ValueError("本集配音待局部优化；其他集继续制作")
                        draft = episode.model_copy(deep=True)
                        for issue in issues:
                            if issue["kind"] == "subtitle":
                                next(s for s in draft.shots if s.id == issue["shot_id"]).clip["subtitle_review"] = True
                        brief = project.brief.model_copy(deep=True)
                        try:
                            texts = await self.subtitle_texts(project, episode)
                        except Exception as error:
                            message = self.failure_message(project, error, episode_number=number, stage="subtitle_translation")
                            issues.append({"kind": "subtitle_translation", "message": message, "blocking": False})
                            # 翻译失败仍合成预览；不把原文伪装成已翻译的字幕。
                            # Compose previews even if translation fails; never present original text as translated subtitles.
                            brief.delivery.subtitles = "none"
                            texts = {}
                        episode.output = await self.media.edit(draft, brief, texts)
                        episode.output.update(quality_status="review" if issues else "ready", quality_issues=issues)
                        if job.get("payload", {}).get("reexport"):
                            episode.output["export_job_id"] = job["id"]
                        episode.preflight.pop("export_issue", None)
                    except Exception as error:
                        message = self.failure_message(project, error, episode_number=number, stage="edit")
                        episode.preflight["export_issue"] = {
                            "fingerprint": self.export_fingerprint(project, episode),
                            "message": message, "issues": issues}
                        await run_io(self.checkpoint, job, f"第 {number} 集合成待处理，继续其他集：{message}")
                    await run_io(self.save, project)
                    if not episode.preflight.get("export_issue"):
                        await run_io(self.checkpoint, job,
                            f"第 {number} 集：成片预览已导出，声音或字幕仍待优化" if issues
                            else f"第 {number} 集：成片已导出，可播放或下载", stage)
        if pending:
            raise Pending("部分镜头生成中")
        if stage == Stage.VIDEO and job.get("payload", {}).get("video_operation") in {None, "generate"}:
            self.require_quality_recovery_finished(project, job, numbers,
                                                  shot_ids=job.get("payload", {}).get("shot_ids"))
