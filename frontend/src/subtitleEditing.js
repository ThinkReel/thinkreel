/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

export function parseSrt(text) {
  const stamp = value => {
    const match = /^(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})$/.exec(value);
    if (!match) throw new Error("字幕时间格式应为 00:00:01,000");
    return Number(match[1]) * 3600 + Number(match[2]) * 60 + Number(match[3]) + Number(match[4]) / 1000;
  };
  const blocks = text.replace(/^\uFEFF/, "").replace(/\r/g, "").trim().split(/\n\s*\n/);
  if (!text.trim()) return [];
  return blocks.map(block => {
    const lines = block.split("\n");
    if (/^\d+$/.test(lines[0])) lines.shift();
    const match = /^(\S+)\s+-->\s+(\S+)$/.exec(lines.shift() || "");
    if (!match || !lines.join("\n").trim()) throw new Error("SRT 字幕格式不完整，请检查时间轴和正文");
    return { start: stamp(match[1]), end: stamp(match[2]), text: lines.join("\n").trim() };
  });
}

export function validateEdit(settings, seconds) {
  if (settings.cues.length > 2000) return "字幕数量不能超过 2000 条";
  let end = 0;
  for (const cue of settings.subtitles === "none" ? [] : settings.cues) {
    if (!Number.isFinite(cue.start) || !Number.isFinite(cue.end) || cue.start < end ||
        cue.end <= cue.start || cue.end > seconds || !cue.text.trim() || cue.text.length > 2000)
      return "请检查字幕：正文不能为空，时间须按顺序且不重叠、不超出本集时长";
    if (settings.bilingual && !/[\u3400-\u9fff]/.test(cue.text.split("\n")[0]) ||
        settings.bilingual && !/[A-Za-z]/.test(cue.text.split("\n").slice(1).join("\n")))
      return "双语字幕请第一行填写中文，第二行填写英文";
    end = cue.end;
  }
  for (const track of settings.tracks) {
    if (![track.start, track.end, track.offset, track.volume, track.fade].every(Number.isFinite) ||
        track.start < 0 || track.end <= track.start || track.end > seconds || track.offset < 0 ||
        track.volume < 0 || track.volume > 2 || track.fade < 0 || track.fade > 10)
      return "请检查音轨的音量、播放时段、素材开始位置和淡入淡出时间";
  }
  return "";
}
