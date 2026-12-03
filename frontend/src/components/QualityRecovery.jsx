/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";
import { productionShots } from "../productionShots.js";
import { referenceOptimizationProgress } from "../productionProgress.js";

import React from "react";

export function qualityMessage(episode, shot) {
  return shot.remote?.error?.message || shot.dialogue_check?.issues?.join("；") || shot.narration_timing?.audio_issue?.message ||
    shot.preflight?.issues?.join("；") ||
    [...(episode.output?.quality_issues || []), ...(episode.preflight?.export_issue?.issues || [])]
      .filter(issue => issue.shot_id === shot.id).map(issue => issue.message).join("；") ||
    (shot.voice?.duration_status === "over"
      ? t("配音 {0} 秒，超过可用时间", [Number(shot.voice.seconds).toFixed(2)]) : t("本镜声音或字幕待优化"));
}

export default function QualityRecovery({ project, action, busy, active, jobs = [], pendingAction, onEdit, onRecover }) {
  if (!project) return null;
  const items = project.episodes.flatMap(episode => episode.shots.filter(shot =>
    shot.preflight?.status === "blocked" || shot.voice?.duration_status === "over" ||
    (!shot.clip?.file && shot.remote?.status === "failed" && shot.remote?.error?.kind === "input_image_rejected") ||
    shot.narration_timing?.preparation_status === "review" ||
    shot.dialogue_check?.status === "review" || shot.narration_timing?.audio_issue ||
    [...(episode.output?.quality_issues || []), ...(episode.preflight?.export_issue?.issues || [])]
      .some(issue => issue.shot_id === shot.id))
    .map(shot => ({ episode, shot })));
  if (!items.length) return null;
  const numbers = [...new Set(items.map(item => item.episode.script.number))];
  const needsNarrationEdit = items.some(({ shot }) =>
    shot.voice?.duration_status === "over" &&
    shot.narration_timing?.automatic_repair?.status === "needs_edit");
  const resuming = items.some(({ shot }) => ["needs_edit", "paused"].includes(shot.preflight?.optimization?.status));
  const disputed = items.some(({ shot }) => shot.preflight?.optimization?.status === "needs_edit");
  const optimizing = jobs.some(job => job.stage === "optimize" ||
    project.episodes.some(episode => episode.storyboard_draft?.quality_optimization?.job_id === job.id));
  const preparing = active && items.some(({ shot }) => shot.narration_timing?.preparation_status === "preparing");
  return <section className={`quality-recovery quality-workspace${optimizing || preparing ? " processing" : ""}`} aria-label={t("质检优化")}>
    <div className="quality-recovery-heading">
      <div><span className="quality-eyebrow">{t("制作准备")}</span>
        <h3 aria-live="polite">{optimizing || preparing ? t("正在自动处理镜头") : t("有 {0} 个镜头需处理", [items.length])}</h3></div>
      <span className="quality-preserved">✓ {t("已完成素材保留")}</span>
    </div>
    <p className="muted">{optimizing || preparing
      ? t("系统正在修改并复查这些镜头，通过后会继续制作，无需重复点击。")
      : disputed ? t("系统会先核查未收敛问题的当前证据，剔除过期意见，再修复剩余冲突并继续制作。")
        : t("旁白会先检查时长并自动修订；这里保留尚未通过的镜头，便于继续处理。")}</p>
    <div className="quality-cards">{items.map(({ episode, shot }) => {
      const overflow = shot.voice?.duration_status === "over";
      const manual = shot.narration_timing?.automatic_repair?.status === "needs_edit";
      const reference = shot.preflight?.reference_block || shot.remote?.error?.kind === "input_image_rejected";
      const rejected = shot.preflight?.rejected_references || shot.remote?.error?.references || [];
      const referenceJob = jobs.find(job => job.payload?.video_operation === "optimize_reference"
        && job.episode_numbers?.includes(episode.script.number) && job.payload.shot_ids?.includes(shot.id));
      const referenceProgress = referenceOptimizationProgress(shot, referenceJob);
      return <article key={shot.id} className="quality-recovery-item">
        <div className="quality-item-heading"><b>{t("第 {0} 集 · 镜头 {1}", [episode.script.number, shot.order])}</b>
          <span>{referenceProgress || optimizing || preparing ? t("自动处理中")
            : manual ? t("需要调整旁白") : t("待优化")}</span></div>
        {referenceProgress && <p role="status">{referenceProgress}</p>}
        {overflow ? <>
          <div className="quality-duration"><span>{t("当前配音")} <b>{Number(shot.voice.seconds).toFixed(2)}s</b></span>
            <span>{t("可用时间")} <b>{(shot.duration - (shot.narration_start || 0)).toFixed(2)}s</b></span></div>
          <p>{manual ? t("自动修订仍未通过时长验收，可在编辑器中调整关键句后继续。")
            : t("系统将缩短旁白并复测配音，通过后再生成视频。")}</p>
        </> : reference ? <p>{t("待修复参考图：{0}", [rejected.map(ref => ref.name).filter(Boolean).join("、")
          || t("请查看检查依据")])}</p> : <p>{t("检查发现画面、声音或字幕需要调整。")}</p>}
        <details><summary>{t("查看检查依据")}</summary>
          <p>{qualityMessage(episode, shot)}</p>
          {shot.narration_timing?.revision_note && <p>{t(shot.narration_timing.revision_note)}</p>}
        </details>
        {reference && onRecover && <button onClick={() => {
          const item = productionShots(project, [episode.script.number]).find(value => value.shot.id === shot.id);
          if (item) onRecover(item);
        }}>{t("处理被拒参考图")} <span aria-hidden="true">↗</span></button>}
        {!reference && onEdit && <button disabled={busy || active} onClick={() => onEdit(episode, shot)}>
          {project.brief.voiceover ? t("调整旁白") : t("修改这个镜头")} <span aria-hidden="true">↗</span></button>}
      </article>;
    })}</div>
    <div className="quality-workspace-footer"><p className="muted">
      {t("先修复再制作。必要时会生成替代参考图，可能产生模型费用；原图和已完成片段保留。")}</p>
    <button className="primary" disabled={busy || active || needsNarrationEdit || !numbers.length}
      onClick={() => action("optimize", "", true, "", numbers, { AllowPaidRetry: true })}>
      {pendingAction?.action === "optimize" ? t("正在提交优化…") : optimizing ? t("正在自动优化并继续…")
        : active ? t("制作进行中…") : needsNarrationEdit ? t("请先修改超长旁白")
          : disputed ? t("✦ 核查并继续优化") : resuming ? t("✦ 继续自动优化") : t("✦ 优化并继续")}</button>
    </div>
  </section>;
}
