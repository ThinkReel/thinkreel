/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "./i18n.js";

import { isActiveJob, jobStage } from "./productionProgress.js";
import { productionShots } from "./productionShots.js";
import { userError } from "./publicErrors.js";

export function orderedJobs(jobs = []) {
  return [...jobs].sort((a, b) => (a.updated_at || a.created_at || "").localeCompare(b.updated_at || b.created_at || "")
    || (a.created_at || "").localeCompare(b.created_at || "") || (a.id || "").localeCompare(b.id || ""));
}

export function currentJob(jobs = []) {
  const ordered = orderedJobs(jobs);
  return ordered.filter(isActiveJob).at(-1) || ordered.at(-1);
}

export function recoveryMessage(text = "") {
  return text ? userError(text) : "";
}

export function historicalShots(project, job) {
  const shots = productionShots(project, job?.episode_numbers);
  if (!job) return shots.filter(item => item.playable || Object.keys(item.shot.remote || {}).length
    || item.shot.preflight?.reference_block);
  return job.payload?.shot_ids?.length ? shots.filter(item => job.payload.shot_ids.includes(item.shot.id)) : shots;
}

export function blockedReferenceShots(items) {
  return items.filter(({ shot, playable }) => !playable &&
    (shot.preflight?.reference_block || shot.remote?.error?.kind === "input_image_rejected"));
}

export function openHistoricalShots(items, onRecover) {
  const target = items.find(item => !item.playable && (item.state === "failed" || item.shot.preflight?.reference_block))
    || items.find(item => !item.playable && item.shot.preflight?.status === "blocked")
    || items.find(item => !item.playable) || items[0];
  if (target) onRecover({ ...target, scopeKeys: items.map(item => item.key) });
}

export function failureSummary(job, project) {
  const text = job?.error || t("任务未完成，请查看错误详情");
  if (project?.script_draft?.quality_status === "needs_repair"
      && project.script_draft.job_id === job?.id && job?.status === "failed"
      && userError(text) === userError("")) {
    return userError("草稿已保存，尚未通过验收");
  }
  // A saved provider rejection is historical context, not the cause of every later retry.
  const referenceFailure = /PrivacyInformation|真人信息检查|参考图仍是已拒绝/.test(text);
  const scopedFailures = referenceFailure ? blockedReferenceShots(historicalShots(project, job)) : [];
  if (scopedFailures.length) {
    const item = scopedFailures[0];
    const reference = item.shot.preflight?.rejected_references?.[0] || item.shot.remote?.error?.reference
      || item.shot.remote?.error?.references?.[0];
    const asset = project?.assets?.find(value => value.id === reference?.asset_id);
    if (item.shot.preflight?.reference_block && item.shot.remote?.error?.kind !== "input_image_rejected")
      return t("第 {0} 集镜头 {1} 的参考图{2}需要更换；此镜头尚未提交，其他已完成片段保留。",
        [item.episode, item.shot.order, asset ? `「${asset.name}」` : ""]);
    return t("第 {0} 集镜头 {1} 的参考图{2}未通过真人信息检查。请在镜头处理面板替换图片；其他镜头结果保留。",
      [item.episode, item.shot.order, asset ? `「${asset.name}」` : ""]);
  }
  if (/OutputImageSensitiveContentDetected|output image may contain sensitive|参考图片被供应商拒绝|参考图片未通过内容检查/i.test(text)) {
    const failed = (project?.assets || []).filter(asset =>
      [asset.reference, ...(asset.variants || [])].some(record => record?.error?.kind === "content_rejected"));
    return t("{0}参考图片未通过内容检查，请在素材卡片中修改描述或导入图片后继续。", [failed.length ? failed.map(asset => asset.name).join("、") + "：" : ""]);
  }
  if (/余额不足|insufficient[ _-]?(?:balance|credit|quota)|Arrearage/i.test(text))
    return userError(text);
  if (/validation errors?|extra_forbidden|Extra inputs are not permitted/i.test(text))
    return t("模型返回格式未通过校验，制作已停止；请查看错误详情");
  const failed = jobStage(job || {}) === "video"
    ? productionShots(project, job?.episode_numbers).filter(item => item.state === "failed") : [];
  if (failed.length && /供应商视频任务|视频生成失败/.test(text)) {
    const locations = failed.map(item => t("第 {0} 集镜头 {1}", [item.episode, item.shot.order])).join("、");
    return text.length < 180 && text.includes("镜头") ? recoveryMessage(text) : t("{0}视频生成失败，已完成片段仍可查看", [locations]);
  }
  return userError(text);
}
