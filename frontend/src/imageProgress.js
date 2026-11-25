/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "./i18n.js";

import { isActiveJob, jobStage } from "./productionProgress.js";

export function imageProgress(record = {}, jobs = [], stage = "references", next) {
  if (record.status === "ready") return null;
  const job = jobs.filter(value => isActiveJob(value) && jobStage(value, next) === stage).at(-1);
  const running = job?.status === "running";
  // 一张图片失败后，其余并发请求仍可能在收尾；不能把已失败的原请求显示成生成中。
  // Other concurrent requests may still finish after one image fails; never show the failed original
  // request as generating.
  if (record.status === "adapting" && job) {
    return {
      state: "adapting", active: true, label: t("正在自动调整图片表达"),
      message: t("系统会保留剧情用途和已完成素材，调整后自动继续生成。"),
      startedAt: job.created_at,
    };
  }
  if (record.status === "failed" || record.error) return null;
  let state;
  if (record.status === "submitting") {
    if (!running) return null;
    state = "generating";
  } else if (record.status === "generated") {
    state = running ? "saving" : "save_pending";
  } else if (job) state = "waiting";
  else return null;
  const start = [...(job?.events || [])].reverse().find(event => event.message === t("开始 {0}", [stage]));
  return {
    state, active: !!job,
    label: ({ waiting: t("等待生成"), generating: t("正在生成"), saving: t("正在保存图片"),
      save_pending: t("图片已生成，等待保存") })[state],
    message: state === "generating" ? t("图片生成需要一些时间，完成后自动显示。")
      : state === "saving" ? t("正在准备预览，保存完成后自动显示。")
      : state === "save_pending" ? t("继续制作可完成保存。")
      : t("等待轮到这张图片，进度会自动更新。"),
    startedAt: job ? start?.at || job.created_at : null,
  };
}
