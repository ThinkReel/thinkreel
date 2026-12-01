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
from app.model.text_tasks import text_task_spec
from pydantic import ValidationError


class ReferenceCapabilityError(ValueError):
    """仅内容与参考容量冲突可通过调整分镜解决。

    Only content and reference-capacity conflicts can be resolved by editing storyboards.
    """


def character_names(name):
    """素材主名及括号内别名都参与人物绑定检查。

    Check character bindings against both asset main names and parenthesized aliases.
    """
    return [part.strip() for part in re.split(r"[（）()]", name) if part.strip()]


def image_instruction_text(text, assets):
    """Exclude explicit post-production text notes from image execution, retaining the source."""
    quote = r'(?:「[^」\n]*」|“[^”\n]*”|『[^』\n]*』|"[^"\n]*")'
    names = [re.escape(name) for asset in assets if asset.kind == "character"
             for name in character_names(asset.name)]
    source = ""
    if names:
        person = "(?:" + "|".join(sorted(names, key=len, reverse=True)) + ")"
        count = r"[一二两三四五六七八九十\d]+句"
        source = (r"(?:" + person + r"(?:的)?(?:台词|原话)(?:" + count + r")?"
                  r"|" + person + count + r")"
                  r"(?:与" + person + r"(?:的)?(?:" + count + "|" + quote + r"))?")
        source = "(?:" + source + r"(?:的)?)?"
    narration = r"(?:旁白(?:引述)?(?:文本|原文|台词)?(?:的)?)"
    source = "(?:" + source + "|" + narration + ")" if source else "(?:" + narration + ")?"
    label = r"(?:双语|中英双语|中文|英文)?字幕"
    # Require a complete, narrowly defined text annotation. A face/avatar
    # composited in post, or a real action after this clause, stays visible.
    boundary = r"(?=\s*(?:[，,。！？!?；;：:\n]|$))"
    text = re.sub(
        r"后期\s*(?:分别|只|仅)?(?:叠加|添加|加入)\s*" + source + label
        + r"(?:\s*" + quote + r")?"
        + r"(?:[，,]\s*不(?:标|标注|显示)(?:说话人|说话人物|台词说话人))?"
        + boundary, "", text)
    text = re.sub(
        r"(?:画面)?(?:左上角|右上角|左下角|右下角|顶部|底部)?后期"
        + r"(?:字幕|标题|文字)\s*" + quote + boundary, "", text)
    if names:
        text = re.sub(
            r"(?:不|无需|勿)\s*(?:再|另|另外)?(?:叠加|叠|添加|加入|显示)\s*"
            + person + r"(?:的)?(?:原话|台词|引述文本)"
            + r"(?:的?(?:双语|中英双语|中文|英文)?字幕)?"
            + r"(?:\s*" + quote + r")?" + boundary, "", text)
    return text


def camera_image_text(shot, assets):
    """Project speech-timed camera instructions into image instructions."""
    camera = image_instruction_text(shot.camera, assets)
    names = [name for asset in assets if asset.kind == "character"
             for name in character_names(asset.name)]
    # In camera instructions a quoted speech event can be a clock for moving
    # toward a different subject. It does not describe an image of the speaker.
    # Remove only that event; other mentions of the speaker remain evidence.
    for name in names:
        other_subjects = [re.escape(other) for other in names if other != name]
        if not other_subjects:
            continue
        target = "(?:" + "|".join(other_subjects) + ")"
        camera = re.sub(
            re.escape(name) + r"(?:说到|说完|说出|念到|念完)\s*"
            r"[「“『\"]([^」”』\"\n]+)[」”』\"]\s*时"
            r"(?=[^，,。！？!?；;\n]{0,30}(?:推近|推向|拉近|切向|移向|对准)\s*" + target + r")",
            "该时刻", camera)
        camera = re.sub(
            r"(?:when|as)\s+" + re.escape(name) + r"\s+(?:says|finishes saying)\s*"
            r"[\"“]([^\"”\n]+)[\"”]\s*,?"
            r"(?=[^.?!;\n]{0,50}(?:push(?:es)? toward|move(?:s)? toward|focus(?:es)? on)\s+" + target + r")",
            "at that moment", camera, flags=re.I)
    return camera


def visible_character_text(shot, assets):
    """视线、画外声音及下一镜准备说明不表示当前出镜。

    Gaze, off-screen voices and explicit preparation notes for a later shot are not appearances.
    """
    visible = "\n".join((image_instruction_text(shot.visual, assets), camera_image_text(shot, assets),
                         image_instruction_text(shot.start_state, assets),
                         image_instruction_text(shot.end_state, assets)))
    # Consume only complete sound descriptions, never the rest of a sentence.
    # A speaker may also enter the frame in the next clause (or in another field).
    boundary = r"(?=\s*(?:[，,。！？!?；;：:\n]|$))"
    audio_tail = (r"(?:\s*(?:持续|继续|传来|响起|响着|回荡|响彻|渐弱|渐强|消失|停止|"
                  r"低沉|清晰|模糊|急促|颤抖|平静|从画外传来|从屏幕外传来|在画外响起))*")
    # A complete off-screen sound clause may include transmission, timbre,
    # delivery and quoted words. Mask only its named source. Never consume a
    # neighbouring clause or hide a body, screen image or visible action.
    quote = r'(?:「[^」\n]*」|“[^”\n]*”|『[^』\n]*』|"[^"\n]*")'
    offscreen = r"(?:画外|画外音|画外声音|旁白|off[- ]screen|voice[- ]over)"
    image_evidence = re.compile(
        r"入画|出镜|画内|画面|屏幕|身影|人影|剪影|倒影|影像|头像|肖像|照片|"
        r"轮廓|面孔|面容|面部|脸|嘴|唇|手|脚|腿|肩|身体|站|坐|走|跑|抬|"
        r"转头|回头|伸|握|扶|抓|"
        r"\b(?:face|body|hands?|silhouette|portrait|image|reflection|avatar|"
        r"enters?|walks?|stands?|sits?|on[- ]screen)\b", re.I)
    sound = r"(?:指令声|说话声|呼喊声|喊声|笑声|呼吸声|声音|画外音|旁白|配音|voice)"
    for asset in assets:
        if asset.kind == "character":
            for name in character_names(asset.name):
                escaped = re.escape(name)
                pattern = (
                    r"(?P<prefix>" + offscreen + r"[^，,。！？!?；;：:\n]{0,40}?)"
                    + r"(?P<name>" + escaped + r")"
                    + r"(?P<description>[^，,。！？!?；;：:「“『\"\n]{0,60}?"
                    + sound + r"[^，,。！？!?；;：:「“『\"\n]{0,30}(?:\s*[：:]?\s*" + quote + r")?)"
                    + boundary)

                def mask_sound_source(match):
                    description = re.sub(quote, "", match["description"])
                    if image_evidence.search(match["prefix"] + description):
                        return match[0]
                    return match["prefix"] + description

                visible = re.sub(pattern, mask_sound_source, visible, flags=re.I)
                # Ownership of a detached prop is not an image of its owner.
                # Body parts and portraits remain evidence of an appearance.
                visible = re.sub(
                    r"(?P<prefix>)(?P<name>" + escaped + r")"
                    + r"(?P<description>的(?:安全帽|对讲机|记录仪|耳机|文件|笔记本)"
                    + r"[^，,。！？!?；;：:\n]{0,40})" + boundary,
                    mask_sound_source, visible)
                visible = re.sub(r"[（(]\s*" + re.escape(name) + r"方向\s*[）)]", "", visible)
                visible = re.sub(
                    escaped + r"\s*(?:的)?(?:(?:低沉|清晰|模糊|急促|颤抖|平静)(?:的)?)?"
                    + r"(?:声音|说话声|喊声|笑声|旁白|画外音|配音)"
                    + audio_tail + boundary,
                    "", visible)
                visible = re.sub(
                    escaped + r"\s*(?:在|从)画外(?:继续|持续)?(?:说话|说着|喊话|发声)"
                    + audio_tail + boundary, "", visible)
                visible = re.sub(
                    r"(?:画外音|画外声音|旁白|声音)\s*(?:来自|由)\s*" + escaped
                    + r"(?:提供|说出)?" + audio_tail + boundary, "", visible)
                visible = re.sub(
                    escaped + r"(?:['’]s)?\s+(?:voice(?:[- ]over)?|off[- ]screen voice)"
                    + r"(?:\s+(?:continues|persists|echoes|fades|is heard|off[- ]screen))*"
                    + boundary, "", visible, flags=re.I)
                visible = re.sub(
                    r"(?:off[- ]screen voice|voice[- ]over)\s+(?:of|from|by)\s+" + escaped
                    + r"(?:\s+(?:continues|persists|echoes|fades))*" + boundary,
                    "", visible, flags=re.I)
                # Mask only the name within a bounded editorial purpose clause. Do not remove
                # the whole sentence: a later clause may show this same character on screen.
                # “为下一镜老周连线留出基准” describes a future shot, not another subject
                # in this shot. A screen showing 老周, or 老周 entering now, still needs a binding.
                visible = re.sub(
                    r"(为(?:下一(?:个)?(?:镜头|镜)|后续(?:镜头|镜)|第\s*\d+\s*(?:镜头|镜))\s*)"
                    + re.escape(name)
                    + r"(?=[^。！？!?；;\n]{0,60}(?:留出|留下|提供|建立|准备|铺垫))",
                    r"\1", visible)
    return visible


def redundant_character_references(project, before, after):
    """Only accept unchanged visuals when named subjects establish redundant character bindings."""
    removed = set(before.asset_ids) - set(after.asset_ids)
    assets = {asset.id: asset for asset in project.assets}
    if not removed or any(aid not in assets or assets[aid].kind != "character" for aid in removed):
        return False
    visible = visible_character_text(after, project.assets)
    if any(name in visible for aid in removed for name in character_names(assets[aid].name)):
        return False
    # Anonymous group descriptions cannot establish which character was absent.
    anonymous = visible
    for asset in project.assets:
        if asset.kind == "character":
            for name in sorted(character_names(asset.name), key=len, reverse=True):
                anonymous = anonymous.replace(name, "")
    if re.search(r"众人|多人|两人|二人|三人|四人|双方|彼此|另一[个人名男女]|其他人|"
                 r"人群|他|她|大家|有人|一人|一个人|男人|女人|男子|女子|人物|角色|人影|身影|"
                 r"\b(?:people|crowd|everyone|both|another|others|they|he|she|man|woman|person)\b",
                 anonymous, re.I):
        return False
    return any(assets[aid].kind == "character"
               and any(name in visible for name in character_names(assets[aid].name))
               for aid in after.asset_ids if aid in assets)


class StoryboardCapabilityOperations:
    def complete_character_bindings(self, project, shot):
        """Fill unambiguous approved references only when the resulting request is supported."""
        if shot.remote or shot.clip:
            return shot
        visible = visible_character_text(shot, project.assets)
        missing = [a for a in project.assets if a.kind == "character"
                   and a.id not in shot.asset_ids
                   and any(name in visible for name in character_names(a.name))]
        if not missing or any(not a.approved or a.reference.get("status") != "ready" for a in missing):
            return shot
        candidate = shot.model_copy(deep=True)
        candidate.asset_ids = [*shot.asset_ids, *(a.id for a in missing)]
        try:
            self.choose_shot_video_model(project, candidate)
        except ValueError:
            return shot
        return candidate

    def cached_capability_repair(self, project, episode, original, shot_ids):
        """Reuse a completed repair of this exact shot batch after validating all current guards."""
        model_id, spec = self.settings.choose("text", project.brief)
        _, profile = text_task_spec(spec, ShotPlan)
        allowed = {"beat", "visual", "camera", "sound", "start_state", "end_state", "continuity",
                   "asset_ids", "asset_variants", "speech_beats", "dialogue_check"}
        for cache in reversed(list(project.text_cache.values())):
            if cache.get("status") != "ready" or cache.get("model") != model_id:
                continue
            previous_profile = cache.get("profile")
            if previous_profile is not None and (
                    {k: v for k, v in previous_profile.items() if k != "max_tokens"} !=
                    {k: v for k, v in profile.items() if k != "max_tokens"}):
                continue
            value = cache.get("result")
            if not isinstance(value, dict) or "shots" not in value:
                continue
            try:
                revised = ShotPlan.model_validate(value)
                if self.capability_repair_issues(project, original, revised, shot_ids):
                    continue
                if any(before.model_dump(exclude=allowed) != after.model_dump(exclude=allowed)
                       for before, after in zip(original.shots, revised.shots, strict=True)):
                    continue
                if all(before.asset_ids == after.asset_ids for before, after in
                       zip(original.shots, revised.shots, strict=True)):
                    continue
                start = original.shots[0].order
                preceding = next((s for s in episode.shots if s.order == start - 1), None)
                self.validate_plan(project, revised.shots, start, len(original.shots), previous=preceding)
                self.validate_storyboard_capabilities(project, revised.shots)
                return revised
            except (ValidationError, ValueError):
                continue
        return None

    @staticmethod
    def capability_repair_issues(project, original, revised, shot_ids):
        issues = []
        expected = [(s.id, s.order, s.duration) for s in original.shots]
        actual = [(s.id, s.order, s.duration) for s in revised.shots]
        if actual != expected:
            return [{"fields": ["id", "order", "duration"], "expected": expected, "actual": actual,
                     "reason": "能力调整不能改变镜头标识、顺序或时长"}]
        for before, after in zip(original.shots, revised.shots, strict=True):
            if (before.remote or before.clip or (shot_ids is not None and before.id not in shot_ids)) \
                    and before != after:
                fields = [name for name in type(before).model_fields
                          if getattr(before, name) != getattr(after, name)]
                issues.append({"order": before.order, "fields": fields,
                               "reason": "已制作或本次范围外的镜头须逐字段保留"})
            if project.brief.native_audio:
                def lines(shot):
                    return [(line.text, line.speaker, line.delivery) for line in
                            (shot.speech_plan or []) if line.source == "native"]
                if lines(before) != lines(after):
                    issues.append({"order": before.order, "fields": ["speech_plan"],
                                   "expected": lines(before), "actual": lines(after),
                                   "reason": "不能删改或移动已确认原生台词及说话人物"})
            if set(before.asset_ids) - set(after.asset_ids) and (
                    before.visual, before.camera, before.start_state, before.end_state) == (
                    after.visual, after.camera, after.start_state, after.end_state) \
                    and not redundant_character_references(project, before, after):
                issues.append({"order": before.order,
                               "fields": ["asset_ids", "visual", "camera", "start_state", "end_state"],
                               "expected": before.asset_ids, "actual": after.asset_ids,
                               "reason": "不能仅删除仍出镜或归属不明的参考；须同步调整画面，"
                                         "只有画面明确出现已绑定人物且被删人物未出镜时可清理冗余人物参考"})
        return issues

    def choose_shot_video_model(self, project, shot, preferred=None):
        if shot.clip or (shot.remote and shot.remote.get("status") != "failed"):
            original = shot.remote.get("model_id") or shot.request.get("_model_id")
            if original:
                if original not in self.settings.models:
                    raise ValueError("原视频模型配置已移除，无法查询原任务")
                return original, self.settings.models[original]
        preferred = project.brief.model_overrides.get("video") or preferred or shot.request.get("_model_id")
        models = self.settings.video_adaptations(project.brief, preferred, duration=shot.duration)
        characters = sum(self.asset(project, aid).kind == "character" for aid in shot.asset_ids)
        if not shot.asset_ids:
            raise ReferenceCapabilityError("分镜须绑定至少一项已确认参考素材")
        visible = visible_character_text(shot, project.assets)
        missing = [a.name for a in project.assets if a.kind == "character"
                   and a.id not in shot.asset_ids and any(name in visible for name in character_names(a.name))]
        if missing:
            compatible = [spec for _, spec in models
                          if shot.duration in spec.durations and project.brief.ratio in spec.aspect_ratios
                          and project.brief.resolution in spec.resolutions
                          and (not project.brief.native_audio or spec.native_audio)]
            capacity = max((self.settings.reference_capacity(spec) for spec in compatible), default=0)
            fields = [field for field in ("visual", "camera", "start_state", "end_state")
                      if any(name in getattr(shot, field)
                             for asset in project.assets if asset.name in missing
                             for name in character_names(asset.name))]
            required = characters + len(missing)
            raise ReferenceCapabilityError(f"镜头 {shot.order} 画面出现未绑定的人物："
                                           + "、".join(missing) + "；不能只删除人物参考而保留原多人画面。"
                                           + f"冲突字段：{'、'.join(fields)}；当前绑定 {characters} 个人物，"
                                           + f"补全后需 {required} 个人物参考；兼容 {shot.duration} 秒、"
                                           + f"{project.brief.resolution}、{project.brief.ratio} 的模型"
                                           + f"最多支持 {capacity} 个人物参考。"
                                           + ("须改为现有参考可支持的单主体拍法，其他人物的手、脸或屏幕影像也算出镜。"
                                              if required > capacity else "须补全已确认的人物参考。"))
        _, primary = models[0]
        if project.brief.native_audio and not primary.native_audio:
            raise ValueError("原生对白要求视频模型支持原生声音")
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
        compatible = [spec for _, spec in models
                      if shot.duration in spec.durations and project.brief.ratio in spec.aspect_ratios
                      and project.brief.resolution in spec.resolutions
                      and (not project.brief.native_audio or spec.native_audio)]
        if not compatible:
            raise ValueError(f"镜头 {shot.order} 视频模型不支持当前分镜时长 {shot.duration} 秒、"
                             f"分辨率 {project.brief.resolution} 或画幅 {project.brief.ratio}")
        raise ReferenceCapabilityError(f"镜头 {shot.order} 时长 {shot.duration} 秒，绑定 {characters} 个人物，"
                         f"兼容该时长的模型最多支持 {max(self.settings.reference_capacity(s) for s in compatible)} 张参考，"
                         "没有同供应商且单价不增加的兼容模型；请调整单人拍法或选择支持多人参考的模型")

    def validate_storyboard_capabilities(self, project, shots):
        for shot in shots:
            self.choose_shot_video_model(project, shot)

    async def ensure_storyboard_capabilities(self, project, episode, job, result, task, shot_ids=None):
        """在草稿保存与确认前自动调整，最多两轮；有效替换前保留原稿。

        Automatically adapt before saving or confirming drafts, at most twice; retain originals until a
        valid replacement exists.
        """
        original = result.model_copy(deep=True)
        feedback = []
        for round_number in range(3):
            issues = list(feedback)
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
            if round_number == 0:
                cached = self.cached_capability_repair(project, episode, original, shot_ids)
                if cached is not None:
                    await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                                 "已复用通过当前校验的参考容量调整结果，未重复请求模型")
                    return cached
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集："
                         f"正在按模型参考容量调整分镜，第 {round_number + 1} 轮")
            prompt = prompts.render(
                "production/storyboard_capability_repair.md", task=task,
                constraints=json.dumps(self.settings.storyboard_video_constraints(project.brief), ensure_ascii=False),
                content=result.model_dump_json(), issues=json.dumps(issues, ensure_ascii=False))
            revised = await self.shot_plan_text(project, prompt, result.model_dump())
            def effective_content(plan):
                value = plan.model_dump()
                for shot in value["shots"]:
                    shot["asset_ids"] = sorted(shot["asset_ids"])
                return value

            if effective_content(revised) == effective_content(result):
                raise ValueError("分镜模型能力自动调整未产生有效修改，已停止重复请求，原分镜已保留："
                                 + issues[0]["reason"])
            feedback = self.capability_repair_issues(project, original, revised, shot_ids)
            if feedback:
                continue
            try:
                revised = await self.ensure_storyboard_plan(project, episode, job, revised, task)
            except ValueError as error:
                feedback = [{"reason": str(error), "fields": ["start_state", "end_state", "continuity"]}]
                continue
            feedback = self.capability_repair_issues(project, original, revised, shot_ids)
            if feedback:
                continue
            result = revised
        return result

    async def prepare_shot_video_model(self, project, shot, job):
        """恢复未提交的旧提示词请求；不修改已制作镜头或调用供应商。

        Recover old unsubmitted prompt requests without changing produced shots or calling providers.
        """
        preferred = shot.request.get("_model_id")
        model_id, spec = self.choose_shot_video_model(project, shot, preferred)
        if shot.clip or (shot.remote and shot.remote.get("status") != "failed"):
            return model_id, spec
        stale = (model_id != preferred or shot.request.get("model") != spec.model
                 or shot.request.get("_generation_settings") != {
                     "duration": shot.duration, "resolution": project.brief.resolution,
                     "ratio": project.brief.ratio, "native_audio": project.brief.native_audio,
                     "ambient_audio": project.brief.delivery.ambient_audio})
        if stale:
            if job:
                await run_io(self.checkpoint, job, f"镜头 {shot.order}：按当前选择重新准备视频请求 "
                             f"{preferred or '未指定'} → {model_id}"
                             + ("，同供应商适配，单价不增加" if not project.brief.model_overrides.get("video")
                                and model_id != preferred else ""))
            request = await self.build_shot_video(project, shot, model_id=model_id)
            if shot.remote and preferred:
                shot.remote.setdefault("model_id", preferred)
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
        await self.restore_video_requests(project, missing)
        missing = [s for s in missing if not s.request]
        from app.server.service.speech_beat_service import canonical_video_prompt
        while missing:
            current = missing[:20]
            await run_io(self.checkpoint, job, f"第 {episode.script.number} 集：正在重新准备镜头 "
                         + "、".join(str(s.order) for s in current) + " 的可执行提示词")
            batch = episode.model_copy(update={"shots": current})
            mock = {"prompts": [{"shot_id": s.id, "prompt": f"{s.visual}，{s.camera}，{project.brief.style}"}
                                for s in current]}
            if job.get("_quality_structural_repair"):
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

    async def restore_video_requests(self, project, shots):
        """Compile saved deterministic execution drafts without another paid text request."""
        from app.server.service.speech_beat_service import canonical_video_prompt

        changed = False
        for shot in shots:
            if shot.request or shot.remote or shot.clip or not shot.video_prompt:
                continue
            if shot.video_prompt != canonical_video_prompt(project, shot):
                continue
            model_id, _ = self.choose_shot_video_model(project, shot)
            request = await self.build_shot_video(project, shot, model_id=model_id)
            shot.request = {**request, "_model_id": model_id}
            changed = True
        if changed:
            await run_io(self.save, project)
