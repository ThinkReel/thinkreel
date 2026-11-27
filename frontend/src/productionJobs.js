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
  if (!job) return shots.filter(item => item.playable || Object.keys(item.shot.remote || {}).length);
  return job.payload?.shot_ids?.length ? shots.filter(item => job.payload.shot_ids.includes(item.shot.id)) : shots;
}

export function openHistoricalShots(items, onRecover) {
  const target = items.find(item => !item.playable) || items[0];
  if (target) onRecover({ ...target, scopeKeys: items.map(item => item.key) });
}

export function failureSummary(job, project) {
  const text = job?.error || t("任务未完成，请查看错误详情");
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
