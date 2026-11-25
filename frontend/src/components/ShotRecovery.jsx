/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React, { useEffect, useRef, useState } from "react";
import { productionShots } from "../productionShots";
import { isActiveJob } from "../productionProgress";
import { orderedJobs, recoveryMessage } from "../productionJobs";
import { MediaPreview } from "./MediaPreview";

export default function ShotRecovery({ item, studio, close, select, viewStoryboard, viewProduction }) {
  const dialog = useRef(null);
  const retryKey = useRef(crypto.randomUUID());
  const [taskId, setTaskId] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [working, setWorking] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [retryJobId, setRetryJobId] = useState(null);
  const project = studio.snapshot?.project;
  const items = productionShots(project);
  const history = items.filter(value => !item.scopeKeys || item.scopeKeys.includes(value.key));
  const current = items.find(value => value.key === item.key);
  const shot = current?.shot || item.shot;
  const remote = shot.remote || {};
  const active = studio.snapshot?.jobs?.some(isActiveJob);
  const queued = studio.snapshot?.jobs?.find(value => isActiveJob(value) && !value.cancel_requested
    && value.episode_numbers?.includes(item.episode) && value.payload?.shot_ids?.includes(shot.id));
  const disabled = studio.busy || !!working;
  const pending = current?.state === "pending";
  const generationBlock = current?.generationBlock;
  const canRetry = !current?.playable && ["failed", "submitting", "submitted", "succeeded"].includes(remote.status);
  const retryJob = orderedJobs(studio.snapshot?.jobs).filter(value =>
    value.payload?.video_operation === "retry" && value.episode_numbers?.includes(item.episode)
    && value.payload?.shot_ids?.includes(shot.id) && (!retryJobId || value.id === retryJobId)).at(-1);
  const retryResult = retryJob?.events?.filter(value => value.retry_outcome).at(-1);
  const outcomeNotice = retryResult?.message || (retryJob?.status === "failed" ? recoveryMessage(retryJob.error) : "");
  const reason = recoveryMessage(remote.error?.message || "");
  const choose = value => select({ ...value, scopeKeys: item.scopeKeys });
  useEffect(() => {
    dialog.current.showModal();
    return () => dialog.current?.close();
  }, []);
  async function run(operation) {
    if (operation !== "check" && generationBlock) {
      setError(generationBlock.reason);
      return;
    }
    setWorking(operation);
    setNotice("");
    setError("");
    try {
      const result = await studio.recoverShot(project.id, item.episode, shot.id, operation,
        operation === "retry" ? { AllowPaidRetry: true } : operation === "generate" ? {}
          : { TaskId: remote.task_id || taskId.trim() || null },
        operation !== "check" ? retryKey.current : undefined);
      if (operation !== "check") retryKey.current = crypto.randomUUID();
      if (operation === "retry") setRetryJobId(result.id);
      setConfirmed(false);
      setNotice(operation !== "check"
        ? operation === "retry" ? t("已安排检查原任务：仍在运行就继续等待，已完成就保存片段，确认失败后才重新生成。")
          : t("已安排第 {0} 集镜头 {1}生成，完成后会自动更新片段。", [item.episode, shot.order])
        : recoveryMessage(result.notice));
    } catch (failure) { setError(recoveryMessage(failure.message)); }
    finally { setWorking(""); }
  }
  return <dialog className="shot-recovery" ref={dialog}
    aria-labelledby="recovery-title" onCancel={event => {
      if (working) event.preventDefault(); else close();
    }}>
    <div className="recovery-head"><span className="card-type">{t("视频片段制作")}</span>
      <button aria-label={t("关闭镜头恢复")} disabled={!!working} onClick={close}>×</button></div>
    <h3 id="recovery-title">{t("第")}{item.episode}{t("集 · 镜头")}{shot.order}</h3>
    <label className="recovery-task">{t("选择镜头")}<select aria-label={t("选择镜头")} value={item.key} disabled={!!working}
        onChange={event => choose(history.find(value => value.key === event.target.value))}>
        {history.map(value => <option key={value.key} value={value.key}>{t("第")}{value.episode}{t("集 · 镜头")}{value.shot.order} · {t(value.label)}
        </option>)}
      </select>
    </label>
    <p>{shot.beat}</p>
    <div className="recovery-storyboard-status"><span>{t("分镜")}</span><b>{current?.storyboardLabel || t("分镜已生成")}</b>
      {viewStoryboard && <button disabled={!!working} onClick={() => viewStoryboard(item)}>{t("查看分镜详情")}</button>}</div>
    <div className={`recovery-reason ${current?.state || ""}`}>
      <b>{current?.playable ? t("片段已保存") : current?.label || t("提交结果未确认")}</b>
      <p>{reason
        || (remote.status === "failed" ? t("此镜头生成失败，可以重新生成此镜头。")
          : remote.status === "submitting" ? t("系统未收到提交结果，可以关联已有任务或确认重新生成此镜头。")
          : pending ? generationBlock?.reason || t("分镜已准备好，对应的视频片段尚未生成，可以开始制作视频。")
          : current?.playable ? t("关闭面板后可预览，或继续制作其他镜头。") : t("查询原任务，完成后自动保存片段。"))}</p>
      {remote.checked_at && <p>{t("最近更新：")}{new Date(remote.checked_at).toLocaleString("zh-CN", { hour12: false })}</p>}
    </div>
    {current?.playable && <MediaPreview artifact={shot.clip} kind="video" api={studio.api}
      onError={setError} />}
    {pending && !generationBlock && <button className="continue" disabled={disabled || !!queued} onClick={() => run("generate")}>
      {working === "generate" ? t("正在提交…") : queued ? t("已排队生成视频") : t("生成此镜头视频")}</button>}
    {pending && generationBlock && <button className="continue" disabled={disabled}
      onClick={() => generationBlock.action === "storyboard" ? viewStoryboard?.(item) : viewProduction?.()}>
      {generationBlock.action === "storyboard" ? t("查看并确认分镜") : t("返回项目完成准备")}</button>}
    {!current?.playable && !pending && <>
      {!remote.task_id && <details><summary>{t("高级选项：关联已有任务")}</summary>
      <label className="recovery-task">{t("供应商任务编号")}<input aria-label={t("供应商任务编号")} value={remote.task_id || taskId}
          readOnly={!!remote.task_id} disabled={disabled} maxLength={150}
          placeholder={t("输入已有视频任务编号")}
          onChange={event => { setTaskId(event.target.value); setError(""); }} />
      </label>
      <button disabled={disabled || !taskId.trim()} onClick={() => run("check")}>{t("关联并查看进度")}</button>
      </details>}
      {remote.task_id && <>
      <p>{t("系统查询已有视频任务，完成后自动保存片段。")}</p>
      <button disabled={disabled || !(remote.task_id || taskId.trim())} onClick={() => run("check")}>
        {working === "check" ? t("正在查询…") : t("查看最新进度")}</button>
      </>}
      {canRetry && <div className="recovery-retry">
        <b>{t("检查原任务后重试此镜头")}</b>
        <p>{t("系统先查询原任务：仍在运行就继续等待，已完成就保存片段，确认失败后才重新生成。查询未成功时保留原任务。")}</p>
        {!remote.task_id && <p>{t("原任务编号缺失，请先通过高级选项关联已有任务。")}</p>}
        <label className="recovery-confirm"><input type="checkbox" checked={confirmed} disabled={disabled}
          onChange={event => setConfirmed(event.target.checked)} />{t("同意原任务确认失败后，仅重试此镜头，可能再次计费")}</label>
        {generationBlock && <p>{t(generationBlock.reason)}</p>}
        <button className="continue" disabled={disabled || !!generationBlock || !confirmed || !!queued || !remote.task_id} onClick={() => run("retry")}>
          {working === "retry" ? t("正在提交…") : queued ? t("镜头操作已排队") : t("检查并重试此镜头")}</button>
      </div>}
    </>}
    {queued && <p role="status">{queued.status === "running" ? t("正在处理此镜头，结果自动更新。") : t("此镜头操作已排队，结果自动更新。")}</p>}
    {active && !queued && !notice && <p>{t("后台正在制作。此处操作会排队执行，镜头结果自动更新。")}</p>}
    {(outcomeNotice || notice) && <p className="recovery-notice" role="status">{outcomeNotice || notice}</p>}
    {error && <p className="error" role="alert">{t(error)}</p>}
    <div className="actions">
      {history.filter(value => value.key !== item.key && ["failed", "checking"].includes(value.state))
        .slice(0, 1).map(value => <button key={value.key} disabled={disabled}
          onClick={() => choose(value)}>{t("处理下一个问题镜头")}</button>)}
      <button disabled={!!working} onClick={close}>{notice ? t("完成，返回制作") : t("返回制作")}</button>
    </div>
  </dialog>;
}
