# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""字幕使用视频像素坐标；中文和英文共享安全区域与分页规则。

Use video pixel coordinates for subtitles; Chinese and English share safe areas and pagination
rules.
"""
import math
import re
import unicodedata

VERSION = 2


def layout(width, height):
    if width < 32 or height < 32:
        raise ValueError("视频尺寸过小，无法排版字幕")
    font = max(1, round(min(width, height) * 0.042))
    return {"version": VERSION, "width": width, "height": height, "font_size": font,
            "margin_x": math.ceil(width * 0.06), "margin_bottom": math.ceil(height * 0.055),
            "max_lines": 2}


def text_width(text):
    # 保守估算字宽，预留描边及字体替换余量；不依赖本机字体路径。
    # Estimate character widths conservatively with room for outlines and font substitution, without
    # local font path dependencies.
    return sum(0 if unicodedata.combining(c) else
               1.1 if unicodedata.east_asian_width(c) in {"W", "F"} else
               0.4 if c.isspace() else 0.8 for c in text)


def wrap(text, capacity):
    lines, current = [], ""
    # 英文尽量按词换行；超长单词及中文逐字处理。
    # Wrap English at word boundaries where possible; handle long words and Chinese character by
    # character.
    for paragraph in text.replace("\r", "").split("\n"):
        for token in re.findall(r"[A-Za-z0-9]+|[^\S\n]+|.", paragraph):
            if current and text_width(current + token) > capacity:
                lines.append(current.rstrip())
                current = ""
            for char in token:
                if not current and char.isspace():
                    continue
                if current and text_width(current + char) > capacity:
                    lines.append(current.rstrip())
                    current = ""
                current += char
        if current:
            lines.append(current.rstrip())
            current = ""
    return lines


def stamp(seconds):
    centiseconds = round(seconds * 100)
    return (f"{centiseconds // 360000}:"
            f"{centiseconds // 6000 % 60:02}:"
            f"{centiseconds // 100 % 60:02}.{centiseconds % 100:02}")


def bilingual_text(text):
    """Recognize the Chinese/English blocks produced by subtitle translation."""
    above, separator, below = text.partition("\n")
    if separator and re.search(r"[\u3400-\u9fff]", above) and re.search(r"[A-Za-z]", below):
        return above, below
    return None


def paired_pages(above, below, capacity, english_capacity):
    """Keep both language blocks on every page, including unequal wrapping lengths."""
    chinese = wrap(above, capacity)
    english = wrap(below, english_capacity)
    if not chinese or not english:
        raise ValueError("双语字幕的中文和英文都需要可显示的文字")
    groups = [[lines[i:i + 2] for i in range(0, len(lines), 2)] for lines in (chinese, english)]
    count = max(len(group) for group in groups)
    # A shorter language remains visible while the longer translation continues.
    # Never introduce a Chinese-only or English-only page or discard its text.
    return [(groups[0][i * len(groups[0]) // count],
             groups[1][i * len(groups[1]) // count]) for i in range(count)]


def document(cues, width, height, *, bilingual=None):
    config = layout(width, height)
    font, mx, my = config["font_size"], config["margin_x"], config["margin_bottom"]
    outline = max(1, round(font * 0.05))
    capacity = (width - 2 * mx - 4 * outline) / font
    english_font = max(1, round(font * 0.8))
    english_capacity = (width - 2 * mx - 4 * outline) / english_font
    header = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {width}\nPlayResY: {height}\n"
        "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Arial Unicode MS,{font},&H00FFFFFF,&H00FFFFFF,&H00000000,"
        f"&H80000000,0,0,0,0,100,100,0,0,1,{outline},0,2,{mx},{mx},{my},1\n"
        f"Style: Chinese,Arial Unicode MS,{font},&H00FFFFFF,&H00FFFFFF,&H00000000,"
        f"&H80000000,0,0,0,0,100,100,0,0,1,{outline},0,2,{mx},{mx},{my},1\n"
        f"Style: English,Arial Unicode MS,{english_font},&H00FFFFFF,&H00FFFFFF,&H00000000,"
        f"&H80000000,0,0,0,0,100,100,0,0,1,{outline},0,2,{mx},{mx},{my},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events = []
    for cue in cues:
        # 防止用户文本被 ASS 当作位置、字号或绘图指令。
        # Prevent ASS from interpreting user text as positioning, font-size or drawing commands.
        text = cue.text.replace("\\", "＼").replace("{", "｛").replace("}", "｝")
        text = "".join(c for c in text if c in "\n\r\t" or unicodedata.category(c) != "Cc")
        pair = bilingual_text(text) if bilingual is not False else None
        if bilingual is True and pair is None:
            # Translation explicitly orders its two fields even when a line is
            # a name, number or punctuation without detectable Chinese glyphs.
            above, separator, below = text.partition("\n")
            pair = (above, below) if separator else None
        if pair:
            pages = paired_pages(*pair, capacity, english_capacity)
            weights = [max(sum(text_width(line) for line in above),
                           sum(text_width(line) for line in below)) for above, below in pages]
            total, elapsed = sum(weights), 0
            for (above, below), weight in zip(pages, weights, strict=True):
                start = cue.start + (cue.end - cue.start) * elapsed / total
                elapsed += weight
                end = cue.start + (cue.end - cue.start) * elapsed / total
                if stamp(start) == stamp(end):
                    raise ValueError("字幕文字过长或显示时间过短，请拆分并校准字幕时间轴")
                gap = max(2, round(font * 0.2))
                chinese_bottom = height - my - math.ceil(len(below) * english_font * 1.3) - gap
                for style, lines, bottom in (("Chinese", above, chinese_bottom),
                                             ("English", below, height - my)):
                    position = rf"{{\an2\pos({width / 2:g},{bottom})}}"
                    events.append(f"Dialogue: 0,{stamp(start)},{stamp(end)},{style},,0,0,0,,"
                                  + position + r"\N".join(lines))
            config.update(bilingual_order=["zh", "en"], english_font_size=english_font,
                          max_lines=4, max_lines_per_language=2)
            continue
        lines = wrap(text, capacity)
        pages = [lines[i:i + 2] for i in range(0, len(lines), 2)]
        if not pages:
            raise ValueError("字幕内容不能为空白")
        weights = [sum(text_width(line) for line in page) for page in pages]
        total, elapsed = sum(weights), 0
        if total <= 0:
            raise ValueError("字幕需要可显示的文字")
        for page, weight in zip(pages, weights, strict=True):
            start = cue.start + (cue.end - cue.start) * elapsed / total
            elapsed += weight
            end = cue.start + (cue.end - cue.start) * elapsed / total
            if stamp(start) == stamp(end):
                raise ValueError("字幕文字过长或显示时间过短，请拆分并校准字幕时间轴")
            events.append(f"Dialogue: 0,{stamp(start)},{stamp(end)},Default,,0,0,0,,"
                          + r"\N".join(page))
    return header + "\n".join(events) + "\n", config
