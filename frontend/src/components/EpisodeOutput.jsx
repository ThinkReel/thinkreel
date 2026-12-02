/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */
import React, { useId, useState } from "react";
import { t } from "../i18n.js";
import { MediaPreview } from "./MediaPreview";

export default function EpisodeOutput({ episode, api, onError }) {
  const id = useId();
  const [selected, setSelected] = useState(null);
  const versions = [...(episode.output_history || []), episode.output]
    .filter((output, index, all) => output?.file &&
      all.findLastIndex(other => other?.file === output.file) === index);
  // Following the latest output remains automatic until the viewer selects a saved version.
  const output = versions.find(version => version.file === selected) || versions.at(-1);
  if (!output) return null;
  return <div className="episode-output">
    {versions.length > 1 && <div className="output-version-control">
      <label htmlFor={id}>{t("成片版本")}</label>
      <select id={id} value={output.file} onChange={event =>
        setSelected(event.target.value === episode.output?.file ? null : event.target.value)}>
        {versions.map((version, index) => <option key={version.file} value={version.file}>
          {t("版本 {0}", [index + 1])}{version.file === episode.output?.file ? ` · ${t("最新")}` : ""}
        </option>)}
      </select>
      <span>{t("历史版本可播放和下载")}</span>
    </div>}
    <MediaPreview key={output.file} artifact={output} kind="video" api={api} onError={onError} />
    {output.subtitles && <MediaPreview key={`${output.file}:subtitles`}
      artifact={output.subtitles} api={api} onError={onError} />}
    {output.quality_status === "review" && <div className="quality-recovery" role="status">
      <b>{t("待优化预览 · 请检查画面、声音与字幕")}</b>
      {(output.quality_issues || []).map((issue, index) => <p key={index}>
        {issue.order && t("镜头 {0}：", [issue.order])}{t(issue.message)}
      </p>)}
    </div>}
    {output.quality_status !== "review" && <div className="quality-recovery" role="status">
      <b>{t(output.visual_review?.status === "sampled"
        ? "合成已完成 · 抽样画面已检查" : "合成已完成 · 画面与叙事待观看确认")}</b>
      <p>{t(output.visual_review?.reason || "视频可播放和下载；尚未完成真实画面与完整故事效果的验收。")}</p>
    </div>}
  </div>;
}
