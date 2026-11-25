/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React from "react";

export function qualityMessage(episode, shot) {
  return shot.dialogue_check?.issues?.join("；") || shot.narration_timing?.audio_issue?.message ||
    shot.preflight?.issues?.join("；") ||
    [...(episode.output?.quality_issues || []), ...(episode.preflight?.export_issue?.issues || [])]
      .filter(issue => issue.shot_id === shot.id).map(issue => issue.message).join("；") ||
    (shot.voice?.duration_status === "over"
      ? t("配音 {0} 秒，超过可用时间", [Number(shot.voice.seconds).toFixed(2)]) : t("本镜声音或字幕待优化"));
}

export default function QualityRecovery({ project, action, busy, active, jobs = [], pendingAction, onEdit }) {
  if (!project) return null;
  const items = project.episodes.flatMap(episode => episode.shots.filter(shot =>
    shot.preflight?.status === "blocked" || shot.voice?.duration_status === "over" ||
    shot.dialogue_check?.status === "review" || shot.narration_timing?.audio_issue ||
    [...(episode.output?.quality_issues || []), ...(episode.preflight?.export_issue?.issues || [])]
      .some(issue => issue.shot_id === shot.id))
    .map(shot => ({ episode, shot })));
  if (!items.length) return null;
  const numbers = [...new Set(items.map(item => item.episode.script.number))];
  const resuming = items.some(({ shot }) => ["needs_edit", "paused"].includes(shot.preflight?.optimization?.status));
  const optimizing = jobs.some(job => job.stage === "optimize" ||
    project.episodes.some(episode => episode.storyboard_draft?.quality_optimization?.job_id === job.id));
  return <div className="quality-recovery" role="status" aria-label={t("质检优化")}>
    <div className="quality-recovery-heading"><b>{optimizing ? t("正在自动优化") : t("有 {0} 个镜头需处理", [items.length])}</b><span>{t("已完成素材保留")}</span></div>
    {optimizing && <p>{t("系统正在修改并复查这些镜头，通过后会继续制作，无需重复点击。")}</p>}
    {items.map(({ episode, shot }) => <div key={shot.id} className="quality-recovery-item">
      <b>{t("第")}{episode.script.number}{t("集 · 镜头")}{shot.order}</b>
      <p>{qualityMessage(episode, shot)}</p>
      {shot.preflight?.optimization?.status === "needs_edit"
        ? <p>{t("上一版自动修复未完成，可使用新的自动优化流程继续。")}</p>
        : !optimizing && shot.preflight?.optimization?.message && <p>{t(shot.preflight.optimization.message)}</p>}
      {shot.narration_timing?.revision_note && <p>{shot.narration_timing.revision_note}</p>}
      {onEdit && <button disabled={busy || active} onClick={() => onEdit(episode, shot)}>{t("修改这个镜头")}</button>}
    </div>)}
    <p className="muted">{t("系统会按每个镜头的优化建议自动修改，并逐条复查；跨镜头问题会同步处理相邻衔接，通过后继续制作。原台词、时间窗和已生成片段保留。")}</p>
    <button className="primary" disabled={busy || active || !numbers.length}
      onClick={() => action("optimize", "", true, "", numbers)}>
      {pendingAction?.action === "optimize" ? t("正在提交优化…") : optimizing ? t("正在自动优化并继续…")
        : active ? t("制作进行中…") : resuming ? t("✦ 继续自动优化") : t("✦ 优化并继续")}</button>
  </div>;
}
