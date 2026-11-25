/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t, getLanguage } from "../i18n.js";

import React, { useEffect, useState } from "react";
import { formatDuration, latestStep, scriptWaitNotice, stageLabels, stageProgress } from "../productionProgress";

export default function ProductionProgress({ project, job, next }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const progress = stageProgress(project, job, next);
  const notice = scriptWaitNotice(job, next);
  const lastEvent = job.events?.at(-1);
  const age = lastEvent?.at ? now - Date.parse(lastEvent.at) : null;
  const elapsed = now - Date.parse(job.created_at);
  const scheduled = Date.parse(job.next_attempt_at || "") > now;
  const waiting = job.status === "queued" && (job.events || []).length > 0;
  const status = job.cancel_requested ? t("正在停止") : job.status === "running" ? t("制作中")
    : waiting ? t("等待继续") : t("排队中");
  const events = (job.events || []).slice(-8).reverse();
  return <section className="production-progress" aria-label={t("当前制作进度")}>
    <div className="production-progress-head">
      <span className="progress-eyebrow"><i className="progress-dot" />{t("制作进度 ·")}{t(status)}</span>
      <span className="progress-clock">{t("任务已等待")}{Number.isFinite(elapsed) ? formatDuration(elapsed) : "—"}</span>
    </div>
    <div className="production-progress-title" role="status">
      <h3>{t(stageLabels[progress.stage] || "自动制作")}</h3>
      <span>{job.episode_numbers?.length ? t("第 {0} 集", [job.episode_numbers.join("、")]) : t("全剧制作")}</span>
    </div>
    <p className="progress-step" role="status">{t(latestStep(job))}</p>
    {notice && <p className="progress-wait-note" role="status">{t(notice)}</p>}
    {progress.percent !== null ? <div className="progress-measure">
      <div className="progress-count" role="status">
        <span>{t("已完成")}<b>{progress.done}</b> / {progress.total} {t(progress.unit)}</span>
        <span>{progress.percent}%<small>{t("· 当前阶段")}</small></span>
      </div>
      <progress max={progress.total} value={Math.min(progress.done, progress.total)}
        aria-label={t("{0}已完成数量", [t(stageLabels[progress.stage])])} />
    </div> : <div className="progress-indeterminate" role="status">{t("正在处理，完成数量暂不可统计")}</div>}
    {progress.detail && <p className="progress-detail">{t(progress.detail)}</p>}
    <div className="progress-foot">
      <span>{age !== null && Number.isFinite(age) ? t("最近步骤更新于 {0}前", [formatDuration(age)]) : t("等待首条制作记录")}</span>
      <span>{t("每 3 秒刷新")}</span>
    </div>
    {age >= 30000 && <p className="progress-wait-note">{t("当前步骤已等待")}{formatDuration(age)}。
      {scheduled ? t("后台将继续查询制作结果。") : t("完成数量在结果保存后更新。")}
      {progress.percent !== null && t("百分比按已完成项统计，不代表单项模型生成进度。")}</p>}
    {!!events.length && <details className="progress-events"><summary>{t("查看最近制作记录")}</summary>
      <ol>{events.map((event, index) => <li key={`${event.at}-${index}`}>
        <time>{new Date(event.at).toLocaleTimeString(getLanguage() === "en" ? "en-US" : "zh-CN", { hour12: false })}</time>
        <span>{event.message.match(/^开始 (\w+)$/)
          ? t("开始制作{0}", [t(stageLabels[event.message.slice(3)] || "当前阶段")]) : t(event.message)}</span>
      </li>)}</ol>
    </details>}
  </section>;
}
