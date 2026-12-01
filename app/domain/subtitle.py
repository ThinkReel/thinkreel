# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Authored subtitle timelines, independent of speech and rendering."""
import re

from app.domain.commands import Cue


class SpeechTimelineError(ValueError):
    """Ambiguous saved timelines must not trigger paid text retries."""


def validate_subtitle_cues(shot):
    previous = 0
    for cue in shot.subtitle_cues:
        if not cue.text.strip() or not 0 <= previous <= cue.start < cue.end <= shot.duration:
            raise SpeechTimelineError(f"镜头 {shot.order} 字幕时间轴无效：字幕须非空、有序、不重叠且位于镜内")
        previous = cue.end


def confirmed_subtitle_cues(script, shot):
    """Use explicit labeled captions only; ambiguous text or timing stays unchanged."""
    annotation = re.compile(
        r"(?:字幕|大字)\s*(S\d+)\s*[（(]([^）)]+)[）)]\s*(?:叠加)?[：:]\s*([^；;\n]+)")
    confirmed = {}
    for label, _, text in annotation.findall(script):
        confirmed.setdefault(label, []).append(text.strip())
    cues = []
    for label, timing, text in annotation.findall(shot.visual):
        text = text.strip()
        sources = confirmed.get(label, [])
        # Require exact agreement; never guess where following prose ends.
        if len(sources) != 1 or sources[0] != text:
            return None
        match = re.fullmatch(r"镜内\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)s(?:[，,].*)?", timing)
        if not match:
            return None
        start, end = map(float, match.groups())
        cues.append(Cue(text=text, start=start, end=end))
    if not cues or len(cues) != len(shot.subtitle_cues):
        return None
    # Local recovery changes text only at an already authored, exact window.
    if [(c.start, c.end) for c in cues] != [(c.start, c.end) for c in shot.subtitle_cues]:
        return None
    candidate = shot.model_copy(deep=True, update={"subtitle_cues": cues})
    validate_subtitle_cues(candidate)
    return cues
