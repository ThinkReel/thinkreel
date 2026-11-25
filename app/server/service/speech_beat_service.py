# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""旁白画面节拍计划；保留音频和完整声音计划，句间时间明确标为估算。

Narration visual beat plan retaining audio and the full speech plan; explicitly label
inter-sentence timing as estimated.
"""
import re

from app.domain.entities import SpeechBeat
from app.domain.narration import estimate_narration


def beat_window(shot):
    cue = shot.narration_timing.get("cue", {})
    return float(cue.get("start", shot.narration_start)), float(cue.get("end", shot.duration))


def validate_speech_beats(shot):
    if not shot.speech_beats:
        return
    if shot.speech_plan and any(line.source == "native" for line in shot.speech_plan):
        raise ValueError("原生对白使用已确认 speech_plan，不可另行改写旁白节拍")
    if "".join(beat.text for beat in shot.speech_beats) != shot.narration:
        raise ValueError("旁白节拍须按原文和标点完整连接，不能删改或新增台词")
    start, end = beat_window(shot)
    previous = start
    for beat in shot.speech_beats:
        if beat.start < previous - 0.001 or beat.end > end + 0.001 or beat.end <= beat.start:
            raise ValueError(f"旁白节拍须有序、不重叠，且位于现有配音 {start:g}–{end:g} 秒内；"
                             "不能扩大有声时间窗，请调整 visual 切镜和动作时刻匹配现有配音")
        previous = beat.end
    if abs(shot.speech_beats[0].start - start) > 0.001 or abs(previous - end) > 0.001:
        raise ValueError("旁白节拍须覆盖当前配音时间窗的起止")


def ensure_speech_beats(shot):
    """初始化或因配音实测窗口变化重新分配；有效的模型计划原样保留。

    Initialize or reallocate after measured narration windows change; retain valid model plans
    unchanged.
    """
    if not shot.narration.strip() or (shot.speech_plan and any(
            line.source == "native" for line in shot.speech_plan)):
        return
    if shot.speech_beats:
        try:
            validate_speech_beats(shot)
            return
        except ValueError:
            pass
    parts = re.findall(r"[^。！？.!?；;：:]+[。！？.!?；;：:]*|[。！？.!?；;：:]+", shot.narration)
    if "".join(parts) != shot.narration:
        parts = [shot.narration]
    weights = [max(estimate_narration(part, shot.duration)["estimated_seconds"], 0.1) for part in parts]
    start, end = beat_window(shot)
    if not 0 <= start < end <= shot.duration:
        raise ValueError("当前配音时间窗无效，无法编排旁白节拍")
    cursor, cumulative, total = start, 0, sum(weights)
    beats = []
    for index, (part, weight) in enumerate(zip(parts, weights, strict=True)):
        cumulative += weight
        stop = end if index == len(parts) - 1 else round(start + (end - start) * cumulative / total, 6)
        beats.append(SpeechBeat(text=part, start=cursor, end=stop))
        cursor = stop
    shot.speech_beats = beats


def canonical_video_prompt(project, shot):
    """已修复分镜的确定性执行稿，杜绝独立提示词改写动作和起止状态。

    Deterministic execution draft of repaired storyboards; independent prompts must not rewrite
    actions or start/end states.
    """
    sections = [shot.visual, "运镜：" + shot.camera]
    if shot.start_state:
        sections.append("起始状态：" + shot.start_state)
    if shot.end_state:
        sections.append("结束状态：" + shot.end_state)
    sections.extend(["衔接：" + shot.continuity, "节拍：" + shot.beat])
    if shot.sound:
        sections.append("环境声：" + shot.sound)
    if shot.speech_beats:
        sections.append("画面同步节拍（后期旁白，不生成人声；句间时间为估算）："
                        + "；".join(f"第{i}段 {b.start:g}–{b.end:g}秒"
                                   for i, b in enumerate(shot.speech_beats, 1)))
    sections.append("连续拍摄，同一时空与机位，不镜内切景或分屏，不生成字幕文字。"
                    "按已确认动作阶段表演，固定机位仍保持自然呼吸、视线与重心变化；"
                    "停顿是活的反应，结束状态在镜尾到达，不提前冻结，不淡入淡出或切黑。")
    sections.append(project.brief.style)
    return "\n".join(sections)
