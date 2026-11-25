# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""本地原声识别；输出实际音轨的句段与词边界，不用剧本文字替换识别内容。

Local native-audio recognition; return sentence and word boundaries from actual audio without
replacing recognition with script text.
"""
import hashlib
import threading
from pathlib import Path

from app.domain import Cue


def word_cues(words, duration):
    """按真实词边界和停顿分句，避免字幕跨越整段无声反应画面。

    Split at actual word boundaries and pauses so subtitles do not span entire silent reaction
    shots.
    """
    groups, group = [], []
    for word in words:
        if word.start >= duration or word.end <= word.start:
            continue
        if group and (word.start - group[-1].end >= 0.65 or
                      group[-1].word.rstrip().endswith(("。", "！", "？", "!", "?", ".", "，", ","))):
            groups.append(group)
            group = []
        group.append(word)
    if group:
        groups.append(group)
    cues = []
    for group in groups:
        start, end = max(0, group[0].start), min(duration, group[-1].end)
        text = "".join(w.word for w in group).strip()
        if len(text) / max(end - start, 0.01) > 12:
            raise ValueError("原声识别出现不可信的密集词时间轴，请试听原片并校准 clip.subtitle_cues")
        cues.append(Cue(start=start, end=end, text=text).model_dump())
    return cues


class NativeTranscriber:
    def __init__(self, root, model="large-v3-turbo"):
        self.root, self.model_name = Path(root), model
        self.model = None
        self.lock = threading.Lock()

    @staticmethod
    def fingerprint(path):
        with Path(path).open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    def transcribe(self, path, duration):
        try:
            from faster_whisper import WhisperModel
        except ImportError as error:
            raise ValueError("原声字幕需要本地语音识别：请安装 audio 可选依赖，或提供已校准 clip.subtitle_cues") from error
        with self.lock:
            if self.model is None:
                self.model = WhisperModel(self.model_name, device="cpu", compute_type="int8",
                                          cpu_threads=4, download_root=str(self.root))
            segments, _ = self.model.transcribe(str(path), language=None, word_timestamps=True,
                                                vad_filter=True, condition_on_previous_text=False,
                                                clip_timestamps=f"0,{duration}")
            cues = []
            for segment in segments:
                words = [w for w in segment.words or [] if w.word.strip()]
                if not words or segment.no_speech_prob > 0.6:
                    continue
                if segment.avg_logprob < -1 or sum(w.probability for w in words) / len(words) < 0.5:
                    raise ValueError("原声对白识别置信度不足，请试听原片并校准 clip.subtitle_cues")
                if sum(w.end <= w.start for w in words) > len(words) * 0.4:
                    raise ValueError("原声识别词时间轴不可靠，请试听原片并校准 clip.subtitle_cues")
                cues.extend(word_cues(words, duration))
            return cues
