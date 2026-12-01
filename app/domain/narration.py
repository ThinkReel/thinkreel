# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""旁白的保守时长估算；最终是否可用仍由实际配音时长决定。

Conservative narration duration estimate; actual audio duration determines final usability.
"""
import re
import math

SPEECH_UNITS_PER_SECOND = 3
AUDIO_TOLERANCE_SECONDS = 0.1
TOKENS = re.compile(r"[\u3400-\u9fff\uF900-\uFAFF]|[A-Za-z]+(?:['’-][A-Za-z]+)*|\d+")
PAUSES = re.compile(r"[，,、；;：:。.!！?？…]+")


def generated_audio(brief, spec):
    """Only capable video models generate audio; narration remains a separate track."""
    return bool(spec.native_audio and (brief.native_audio or brief.delivery.ambient_audio))


def audio_source(shot, brief):
    if shot.audio_source != "inherit":
        return shot.audio_source
    return "voiceover" if brief.voiceover else "native" if brief.native_audio else "silence"


def needs_voice(shot, brief):
    return bool(shot.narration.strip()) and audio_source(shot, brief) in {"voiceover", "native_then_voiceover"}


def voice_window(shot):
    return shot.duration - shot.narration_start


def narration_cue(text, duration, audio_seconds=None):
    """句段级时间轴；后期配音与字幕同源，禁止越过镜头边界。

    Sentence-level timeline; narration and subtitles share one source and must stay within shot
    boundaries.
    """
    seconds = duration if audio_seconds is None else audio_seconds
    if not math.isfinite(seconds) or seconds <= 0 or seconds > duration + AUDIO_TOLERANCE_SECONDS:
        raise ValueError("字幕对应的音频时长无效或超出镜头")
    return {"start": 0.0, "end": min(seconds, duration), "text": text,
            "alignment": "measured_audio" if audio_seconds is not None else "estimated"}


def estimate_narration(text, duration):
    tokens = list(TOKENS.finditer(text))
    # 中文逐字计；英文按词折算两字，数字保守按位计，不把标点当成发音字数。
    # Count Chinese characters individually, English words as two characters and digits individually;
    # exclude punctuation from spoken length.
    units = sum(2 if token.group()[0].isascii() and token.group()[0].isalpha()
                else len(token.group()) for token in tokens)
    pauses = 0
    if tokens:
        for match in PAUSES.finditer(text[tokens[0].start():tokens[-1].end()]):
            value = match.group()
            pauses += 0.5 if "…" in value or "..." in value else (
                0.3 if any(c in value for c in "。.!！?？；;") else 0.15)
    seconds = units / SPEECH_UNITS_PER_SECOND + pauses
    return {"spoken_units": units, "pause_seconds": round(pauses, 2),
            "estimated_seconds": round(seconds, 2), "target_units_per_second": SPEECH_UNITS_PER_SECOND,
            "estimate_status": "over" if seconds > duration else (
                "tight" if seconds > duration * 0.85 else "fits")}


def narration_budget(text, target_seconds, measured_seconds=None):
    """共享提示词与验收预算；实测语速保守取值，仍为停顿留余量。"""
    estimate = estimate_narration(text, target_seconds)
    measured = measured_seconds is not None and math.isfinite(measured_seconds) and measured_seconds > 0
    rate = min(SPEECH_UNITS_PER_SECOND, estimate["spoken_units"] / measured_seconds) if measured else (
        SPEECH_UNITS_PER_SECOND)
    return {"max_units": max(1, math.floor(max(0, target_seconds - estimate["pause_seconds"]) * rate)),
            "units_per_second": rate}


def revision_seconds(original, revised, measured_seconds=None):
    """Predict with a matching recording when available; TTS still decides acceptance.

    The measured rate already includes the original pauses. Adding the revised
    pauses again leaves headroom without imposing a slower hypothetical voice.
    """
    before = estimate_narration(original, 1)
    after = estimate_narration(revised, 1)
    if (measured_seconds is not None and math.isfinite(measured_seconds)
            and measured_seconds > 0 and before["spoken_units"] > 0):
        return (after["spoken_units"] * measured_seconds / before["spoken_units"]
                + after["pause_seconds"])
    return after["estimated_seconds"]
