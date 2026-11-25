# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""字幕语言转换与同源时间轴；沿用文本缓存与预算，不调用视频模型。

Subtitle translation with a shared timeline; reuse text caches and budgets without calling video
models.
"""
import re
from pydantic import Field
from app.domain import Schema


class SubtitleLine(Schema):
    shot_id: str
    zh: str = Field(min_length=1, max_length=600)
    en: str = Field(min_length=1, max_length=1200)


class SubtitleTranslation(Schema):
    lines: list[SubtitleLine]


class SubtitleOperations:
    async def subtitle_texts(self, project, episode):
        mode = project.brief.delivery.subtitles
        shots = [s for s in episode.shots if s.narration]
        if mode == "none" or not shots:
            return {}
        if mode == "zh" and all(re.search(r"[\u3400-\u9fff]", s.narration) for s in shots):
            return {s.id: s.narration for s in shots}
        if mode == "en" and all(not re.search(r"[\u3400-\u9fff]", s.narration) for s in shots):
            return {s.id: s.narration for s in shots}
        import json
        prompt = ("将台词翻译为简体中文和自然英文，保留人物关系、信息差、笑点和语气，"
                  "不加解释或新剧情。原文为中文时 zh 逐字保留原文；英文时 en 逐字保留原文。"
                  "每条 shot_id 原样返回且顺序不变，只输出 lines，每项包含 shot_id/zh/en。\n"
                  + json.dumps([{"shot_id": s.id, "text": s.narration} for s in shots], ensure_ascii=False))
        result = await self.text(project, prompt, SubtitleTranslation, {
            "lines": [{"shot_id": s.id, "zh": s.narration,
                       "en": "[Offline subtitle preview]"} for s in shots]})
        if [line.shot_id for line in result.lines] != [s.id for s in shots]:
            raise ValueError("字幕翻译镜头对应不一致，请重新导出或选择中文字幕；已有视频片段保留")
        texts = {}
        for line, shot in zip(result.lines, shots, strict=True):
            chinese = bool(re.search(r"[\u3400-\u9fff]", shot.narration))
            zh = shot.narration if chinese else line.zh
            en = line.en if chinese else shot.narration
            texts[line.shot_id] = zh if mode == "zh" else en if mode == "en" else zh + "\n" + en
        return texts
