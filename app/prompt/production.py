# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""制作提示词只描述转换逻辑，模型 API 细节留在供应商层。

Production prompts describe conversion logic only; provider layers own model API details.
"""
import json
import re
from typing import Literal

from app.domain import Schema
from app.domain.entities import SpeechBeat
from app.domain.commands import Cue
from app.domain.narration import narration_budget, voice_window
from pydantic import AliasChoices, ConfigDict, Field, field_validator
from app.prompt.loader import render as render_template


GENRE_TEMPLATES = {
    "production/discover.md", "production/creative_review.md",
    "production/creative_revision.md", "production/storyboard_visual_repair.md",
    "production/script_patch.md",
}
CRAFT_TEMPLATES = GENRE_TEMPLATES | {
    "production/script.md", "production/storyboard.md", "production/reference.md",
    "production/storyboard_plan_repair.md", "production/script_revision.md",
    "production/script_revision_repair.md",
}


def craft_guidance():
    return "\n\n" + render_template("production/craft.md")

REVIEW_CONCISE_GUIDANCE = (
    "\n\n审查标准不变，最终反馈精简：每段 evidence/fix 尽量控制在120字以内，"
    "直接引用冲突与可执行改法，不复述整段剧本。"
    "同一问题不要在 issues 与 assessments 重复展开；不同问题、技术冲突及方向检查不得省略。")

SCRIPT_REVIEW_CLOSURE_GUIDANCE = (
    "\n剧本复审销项证据：resolved 的 evidence 必须用中文引号“”或英文双引号逐字引用当前"
    "候选正文、梗概或开场中的至少四个连续字符，再说明为何解决原问题。"
    "不得只说已修改、已清楚、已落实。original_status=resolved 的问题也须复查，"
    "如果后续改动让它复发，返回 unresolved。误判可凭当前文本证据撤销。"
    "最后从第一次观看者视角通读完整稿，核对谁、在哪、发生什么、为何接到下一镜、"
    "声音身份与可用配置、核心信息与结尾兑现；不要用新增隐喻或道具掩盖缺失的因果。")

SCRIPT_REVISION_CLOSURE_GUIDANCE = (
    "\n本轮一次处理全部关联冲突，优先解决明确的理解、因果与执行问题，再改善观赏性。"
    "已成立的表达保留；审稿意见相互冲突时按用户约束与当前实际配置选择等效拍法，"
    "不要同时照搬矛盾建议。声音问题同时核对台词身份、时间窗和字幕；"
    "时空问题同时核对人物露脸、场景变化与前后镜承接。"
    "script_resolved_directions 是已解决问题的记录，不能把这些问题重新引入。")

LEGACY_TECHNICAL_ASSESSMENTS = (
    "assessments 包含 audience_appeal/watchability/craft 三个维度，\n"
    "仅记录当前可见依据，缺乏审美证据可 needs_improvement，但不得由此新增技术阻塞。")
TECHNICAL_ASSESSMENTS = (
    "assessments 可省略或返回空列表；如返回 audience_appeal/watchability/craft 总评，\n"
    "仅记录当前可见依据，needs_improvement 尽量附具体 fix，但总评不得新增技术阻塞。\n"
    "真实技术冲突必须写入 issues，未解决的修复方向必须写入 direction_checks，不能仅写在总评里。")

SPEECH_REVIEW_GUIDANCE = (
    "speech_plan.end 是预留声音窗的上限，不是实测结束时间；配音提前结束并留出停顿属于正常状态。\n"
    "只有实测人声超出时间窗、字幕超出实测台词或明确画面节拍错位才构成时间冲突。\n"
    "每镜允许一条旁白或人物画外音；画外音不用对口型，也不要求人物出镜。\n"
    "声音身份按 voice 中的实际模型、voice_id 和 voice_name 判断，不能仅因 speaker=narrator\n"
    "就认定实际声音为成年人；voice_config 为用户设置，不得在自动优化中覆盖。\n")

CAPABILITY_REPAIR_GUIDANCE = (
    "如果画面明确只出现已绑定人物，其他人物参考确属冗余，可以仅清理未出镜人物的绑定，\n"
    "无需为了通过校验改写原本正确的画面。多人、匿名人物或归属不明的描述必须先明确拍法。\n"
    "反馈中的 fields/expected/actual 指出被拒绝的修改；当前分镜保留上一版有效内容，\n"
    "按反馈一次修正全部冲突，不重复已被拒绝的修改。\n")

SUBTITLE_GUIDANCE = (
    "\n\n字幕与声音分别规划：后期画面文字写入 subtitle_cues，每项只含 text/start/end，"
    "时间须有序、不重叠且位于镜内；这些文字不发声，也不交给视频模型绘制。"
    "纯字幕、无旁白镜头保持 narration 为空、speech_plan=[]、speech_beats=[]。"
    "speech_beats 仅用于同步真实旁白，片段须完整拼回 narration 原文。"
    "不得为通过声音校验而丢弃字幕，或把字幕改成旁白。\n")

STORYBOARD_TIMING_GUIDANCE = (
    "每镜的所有时间均从 0 重新计时，禁止填写整集累计秒数。\n"
    "例如第 4 镜时长 10 秒时，整集 36–38 秒必须写成镜内 6–8 秒；\n"
    "narration_start、speech_plan、speech_beats、subtitle_cues 都遵守同一镜内时间轴。\n")


def genre_guidance():
    return "\n\n" + render_template("production/genres.md")


def render(name, **values):
    """同一次请求内选择类型；修订任务已带指南时不重复注入。

    Choose the type within the same request; do not reinject guides already included in revision
    tasks.
    """
    result = render_template(name, **values)
    guidance = genre_guidance() if name in GENRE_TEMPLATES else ""
    result = result + guidance if guidance and guidance not in result else result
    if name == "production/creative_review.md":
        result += REVIEW_CONCISE_GUIDANCE
    if name in {"production/storyboard.md", "production/storyboard_speech_repair.md"}:
        result += SUBTITLE_GUIDANCE
    if name in CRAFT_TEMPLATES:
        guidance = craft_guidance()
        if guidance not in result:
            result += guidance
    return result


def legacy_prompt_variants(prompt, schema):
    """仅去除完整已知附加指南，复用升级前的产物与未知请求身份。

    Remove only complete known supplemental guides to reuse pre-upgrade artifacts and unknown
    request identities.
    """
    variants = [prompt, prompt.replace(genre_guidance(), "")]
    variants.extend(value.replace(craft_guidance(), "") for value in variants[:])
    variants.extend(value.replace(SPEECH_REVIEW_GUIDANCE, "") for value in variants[:])
    if schema.__name__ == "ShotPlan":
        def old_voice_contract(value):
            return value.replace(
                "后期配音模式每镜支持一条 narrator/narration/voiceover 旁白或人物/off_screen/voiceover 画外音，\n"
                "画外人物用已确认的人物素材 ID，不要求其出现在画面里；童声需明确写入声音设计。\n"
                "text 与 narration 完全一致，",
                "后期配音模式只支持一条 narrator/narration/voiceover 旁白，text 与 narration 完全一致，").replace(
                "后期旁白模式：使用单条 narrator/narration/voiceover 或人物/off_screen/voiceover，\n"
                "保留已确认的说话身份、用户镜头音色设置；人物画外音不要求出镜或对口型。text=narration，",
                "后期旁白模式：使用单条 narrator/narration/voiceover，text=narration，")
        variants.extend(old_voice_contract(value) for value in variants[:])
    if schema.__name__ == "ShotPlan":
        variants.extend(value.replace(STORYBOARD_TIMING_GUIDANCE, "") for value in variants[:])
        variants.extend(value.replace(SUBTITLE_GUIDANCE, "") for value in variants[:])
    if schema is NarrationRevision and "上一版具体反馈：无。" in prompt:
        legacy = re.sub(r"^当前配音实测：.*\n上一版具体反馈：.*\n", "", prompt, flags=re.MULTILINE)
        legacy = re.sub(r"(可用时长：\d+)\.0( 秒)", r"\1\2", legacy)
        variants.append(legacy)
    if schema is CreativeReview:
        variants.extend(value.replace(SCRIPT_REVIEW_CLOSURE_GUIDANCE, "") for value in variants[:])
        variants.extend(value.replace(TECHNICAL_ASSESSMENTS, LEGACY_TECHNICAL_ASSESSMENTS)
                        for value in variants[:])
        variants.extend(value.replace(REVIEW_CONCISE_GUIDANCE, "") for value in variants[:])
        variants.extend(legacy_creative_review_prompt(value) for value in variants[:])
    if schema is ScriptRevision:
        variants.extend(value.replace(SCRIPT_REVISION_CLOSURE_GUIDANCE, "") for value in variants[:])
        for value in variants[:]:
            prefix, marker, tail = value.rpartition("\nscript_resolved_directions=")
            if not marker:
                continue
            try:
                archived = json.loads(tail)
            except json.JSONDecodeError:
                continue
            if isinstance(archived, list) and all(
                    isinstance(item, dict) and isinstance(item.get("direction_id"), str)
                    and item["direction_id"].startswith("script-") for item in archived):
                variants.append(prefix)
    if schema.__name__ == "ShotPlan" and prompt.startswith("按实际视频参考容量调整分镜拍法，"):
        variants.extend(value.replace(CAPABILITY_REPAIR_GUIDANCE, "").replace(
            "保持每镜原生台词原文、说话人物、顺序及声音方案，不跨镜头移动已确认台词，",
            "保持原生台词原文、说话人物、顺序及声音方案；必要时跨相邻镜头分配台词，")
            for value in variants[:])
    # New optional caption metadata must not invalidate paid requests for
    # existing shots which have no authored captions.
    variants.extend(re.sub(r', ?"subtitle_cues": ?\[\]', "", value) for value in variants[:])
    variants.extend(re.sub(r', ?"voice_config": ?null|, ?"voice_history": ?\[\]', "", value)
                    for value in variants[:])
    # A new environment-audio option must not lose the identity of older paid
    # text requests; actual video submission still rechecks the current settings.
    variants.extend(re.sub(r', ?"ambient_audio": ?(?:true|false)', "", value) for value in variants[:])
    return list(dict.fromkeys(variants))


class Summary(Schema):
    summary: str = Field(min_length=1)
    facts: list[str]
    characters: list[str]
    timeline: list[str]


class CutConflict(Schema):
    earlier_shot_id: str
    later_shot_id: str
    earlier_quote: str = Field(min_length=4, max_length=220)
    later_quote: str = Field(min_length=4, max_length=220)
    kind: Literal["fact_reversal", "presentation_change", "omitted_transition", "uncertain"] = "uncertain"


class CreativeIssue(Schema):
    severity: Literal["blocker", "major", "minor"]
    category: Literal["editorial", "timing", "identity", "execution", "continuity"] = "editorial"
    location: str = Field(min_length=1, max_length=160)
    evidence: str = Field(min_length=1, max_length=500)
    fix: str = Field(min_length=1, max_length=500)
    cut_conflict: CutConflict | None = None

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value):
        if not isinstance(value, str):
            return value
        value = value.strip().lower()
        # These are the three editorial assessment dimensions, never technical aliases.
        return "editorial" if value in {"audience_appeal", "watchability", "craft"} else value


class EpisodeRevision(Schema):
    number: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1)
    synopsis: str | None = Field(default=None, min_length=1)
    script: str | None = Field(default=None, min_length=1)
    hook: str | None = Field(default=None, min_length=1)
    cliffhanger: str | None = None


class CandidateRevision(Schema):
    candidate_id: str = Field(min_length=1)
    rationale: str | None = Field(default=None, min_length=1)
    episodes: list[EpisodeRevision] = Field(default_factory=list, max_length=100)


class ScriptRevision(Schema):
    """Only changed script fields; omitted fields are retained from the complete draft."""
    patches: list[CandidateRevision] = Field(max_length=3)


class CreativeAssessment(Schema):
    dimension: Literal["audience_appeal", "watchability", "craft"]
    level: Literal["strong", "needs_improvement"]
    evidence: str = Field(min_length=1, max_length=400)
    fix: str = Field(default="", max_length=400)


QUALITY_DIMENSIONS = {"audience_appeal": "吸引力", "watchability": "观赏性", "craft": "创作质量"}
TECHNICAL_CATEGORIES = {"timing", "identity", "execution", "continuity"}

# 仅分类契约扩展，审阅内容和标准不变；保留此前已付费结果及未知 POST 的缓存身份。
# Extend only the classification contract, retaining review content and criteria, previously paid
# results and cache identities for unknown POSTs.
LEGACY_REVIEW_CATEGORY_GUIDANCE = (
    "execution（动作/素材不可执行）。视频生成前仍存在 blocker，或 timing/identity/execution 的 major，")
REVIEW_CATEGORY_GUIDANCE = (
    "execution（动作/素材不可执行）、continuity（跨镜头动作/空间/道具连续性冲突）。\n"
    "视频生成前仍存在 blocker，或 timing/identity/execution/continuity 的 major，")


def legacy_creative_review_prompt(prompt):
    return prompt.replace(REVIEW_CATEGORY_GUIDANCE, LEGACY_REVIEW_CATEGORY_GUIDANCE)


class DirectionCheck(Schema):
    direction_id: str = Field(min_length=1, max_length=80)
    status: Literal["resolved", "unresolved"]
    evidence: str = Field(min_length=1, max_length=500)
    # 模型有时随复查证据返回可执行建议；保留并用于下一轮，不应因此拒绝整稿。
    # Models may return actionable suggestions with recheck evidence; retain them for the next round
    # rather than rejecting the whole draft.
    fix: str = Field(default="", max_length=500)


class CreativeReview(Schema):
    issues: list[CreativeIssue] = Field(max_length=12)
    # 兼容已经保存的仅 issues 审稿结果；新提示词要求完整三维评价。
    # Support saved issues-only reviews; new prompts require a complete three-dimensional evaluation.
    assessments: list[CreativeAssessment] = Field(default_factory=list, max_length=3)
    # 普通审稿和历史缓存不需要此字段；定向修复复查逐项核对输入中的方向。
    # Ordinary reviews and historical caches do not need this field; targeted rechecks verify each
    # input direction.
    direction_checks: list[DirectionCheck] = Field(default_factory=list, max_length=360)

    @property
    def optimization_issues(self):
        return self.issues + [
            CreativeIssue(severity="major", location=QUALITY_DIMENSIONS[a.dimension],
                          evidence=a.evidence, fix=a.fix)
            for a in self.assessments if a.level == "needs_improvement" and a.fix.strip()]

    @property
    def incomplete_assessments(self):
        """Technical reviews retain optional commentary without inventing fixes."""
        return [a for a in self.assessments if a.level == "needs_improvement" and not a.fix.strip()]

    @property
    def blocking(self):
        return [issue for issue in self.optimization_issues if issue.severity in {"blocker", "major"}]


class ShotVisualPatch(Schema):
    """模型仅提出局部拍法；回显的台词、时长及运行状态不参与合并。

    Models propose only local filming changes; exclude echoed dialogue, duration and runtime state
    from merging.
    """
    model_config = ConfigDict(extra="ignore")
    shot_id: str = Field(validation_alias=AliasChoices("shot_id", "id"))
    direction_ids: list[str] = Field(default_factory=list, max_length=360)
    visual: str | None = Field(default=None, min_length=1)
    camera: str | None = Field(default=None, min_length=1)
    start_state: str | None = None
    end_state: str | None = None
    continuity: Literal["cut", "continue"] | None = None
    beat: str | None = Field(default=None, min_length=1)
    sound: str | None = None
    speech_beats: list[SpeechBeat] | None = Field(default=None, max_length=200)
    subtitle_cues: list[Cue] | None = Field(default=None, max_length=200)
    asset_ids: list[str] | None = Field(default=None, min_length=1)
    asset_variants: dict[str, int] | None = None


class StoryboardVisualRepair(Schema):
    patches: list[ShotVisualPatch] = Field(max_length=360, validation_alias=AliasChoices("patches", "shots"))


def context(project):
    selected = next((c for c in project.candidates if c.id == project.selected_script), None)
    return json.dumps({
        "content_language": project.brief.content_language,
        "output_language": "English" if project.brief.content_language == "en" else "简体中文",
        "title": project.brief.title, "requirements": project.brief.requirements,
        "style": project.brief.style, "episodes": project.brief.episodes,
        "episode_seconds": project.brief.episode_seconds,
        "shot_seconds": project.brief.shot_seconds,
        "ratio": project.brief.ratio, "resolution": project.brief.resolution,
        "voiceover": project.brief.voiceover, "native_audio": project.brief.native_audio,
        "ambient_audio": project.brief.delivery.ambient_audio,
        "creative_direction": {"title": selected.title, "rationale": selected.rationale} if selected else None,
    }, ensure_ascii=False)


def script_anchors(project):
    """保留首集设定与最近三集完整剧情，不把全剧正文重复加入每次请求。

    Retain first-episode settings and complete plots from the latest three episodes instead of
    repeating the entire script per request.
    """
    return [{"id": c.id, "title": c.title, "rationale": c.rationale,
             "first_episode": c.episodes[0].model_dump(),
             "previous": [e.model_dump() for e in c.episodes[-3:]]}
            for c in project.candidates]


def script_prompt(project, source, number=1, anchors=None, notes=None):
    return render("production/script.md", request=context(project), episodes=project.brief.episodes,
                  episode_seconds=project.brief.episode_seconds, source=source, number=number,
                  anchors=json.dumps(script_anchors(project) if anchors is None else anchors, ensure_ascii=False),
                  notes=json.dumps(notes or [], ensure_ascii=False)) + "\n" + render("production/directing.md") + genre_guidance()


def discover_prompt(project, notes=None):
    scripts = [e.script.model_dump() for e in project.episodes]
    return render("production/discover.md", request=context(project), scripts=json.dumps(scripts, ensure_ascii=False),
                  notes=json.dumps(notes or [], ensure_ascii=False))


def storyboard_prompt(project, episode, start=1, batch_size=None, notes=None, video_constraints=None):
    count = project.brief.episode_seconds // project.brief.shot_seconds
    batch_size = batch_size or count
    assets = [{"id": a.id, "kind": a.kind, "name": a.name, "description": a.description,
               "invariants": a.invariants,
               "variants": [{"index": i, "label": v.get("label")} for i, v in enumerate(a.variants)]}
              for a in project.assets]
    return render("production/storyboard.md", request=context(project), number=episode.script.number,
                  script=episode.script.model_dump_json(), assets=json.dumps(assets, ensure_ascii=False),
                  count=count, start=start, end=start + batch_size - 1, duration=project.brief.shot_seconds,
                  notes=json.dumps(notes or [], ensure_ascii=False),
                  video_constraints=json.dumps(video_constraints or {}, ensure_ascii=False),
                  history=json.dumps([s.model_dump(include={'order', 'visual', 'camera', 'start_state', 'end_state', 'continuity', 'beat', 'sound',
                                                          'narration', 'narration_start', 'audio_source', 'speech_plan', 'asset_ids', 'asset_variants'})
                                      for s in episode.shots[-12:]], ensure_ascii=False)) + "\n" + render("production/directing.md") + genre_guidance()


class PromptItem(Schema):
    shot_id: str
    prompt: str = Field(min_length=1, max_length=1800)
    # 有些模型会回显输入时长；由阶段编排核对，不能覆盖已确认的镜头安排。
    # Some models echo input durations; stage orchestration verifies them without overriding confirmed
    # shot arrangements.
    duration: int | None = Field(default=None, strict=True, ge=1, le=3600)


class PromptResult(Schema):
    prompts: list[PromptItem] = Field(min_length=1)


class NarrationRevision(Schema):
    narration: str = Field(min_length=1, max_length=200)


def narration_revision_prompt(project, episode, shot, target_seconds=None, *, feedback=""):
    neighbors = [s.model_dump(include={"order", "beat", "narration"})
                 for s in episode.shots if abs(s.order - shot.order) == 1]
    target = target_seconds or voice_window(shot) * 0.85
    measured = shot.voice.get("seconds")
    budget = narration_budget(shot.narration, target, measured)
    return render("production/narration_revision.md", request=context(project),
                  context=json.dumps({"shot_id": shot.id, "order": shot.order,
                                      "当前待压缩旁白": shot.narration,
                                      "由画面保留、不必重复朗读": shot.visual,
                                      "相邻镜头仅用于核对上下文、不得改写": neighbors}, ensure_ascii=False),
                  duration=round(voice_window(shot), 2), target_seconds=round(target, 2),
                  max_units=budget["max_units"], measured_seconds=measured or "尚未实测", feedback=feedback or "无")


def execution_prompt(project, episode, context_episode=None):
    from app.server.service.storyboard_capability_service import camera_image_text, image_instruction_text

    neighbors = {s.order: s for s in (context_episode or episode).shots}
    def boundary(order):
        shot = neighbors.get(order)
        return shot.model_dump(include={"order", "visual", "camera", "start_state", "end_state", "continuity",
                                        "beat", "narration", "asset_ids"}) if shot else None
    shots = json.dumps([{'shot_id': s.id, 'duration': s.duration,
                     'visual': image_instruction_text(s.visual, project.assets),
                     'camera': camera_image_text(s, project.assets),
                     'start_state': image_instruction_text(s.start_state, project.assets),
                     'end_state': image_instruction_text(s.end_state, project.assets), 'continuity': s.continuity,
                     'previous_shot': boundary(s.order - 1), 'next_shot': boundary(s.order + 1),
                     'beat': s.beat, 'sound': s.sound, 'narration': s.narration,
                     'speech_plan': [line.model_dump() for line in s.speech_plan] if s.speech_plan is not None else None,
                     'speech_beats': [beat.model_dump() for beat in s.speech_beats],
                     'dialogue': s.narration if project.brief.native_audio else "",
                     'assets': [a.model_dump(include={'name', 'invariants'}) for a in project.assets
                                                if a.id in s.asset_ids]} for s in episode.shots], ensure_ascii=False)
    return render("production/execution.md", request=context(project), shots=shots) + "\n" + render("production/directing.md") + genre_guidance()
