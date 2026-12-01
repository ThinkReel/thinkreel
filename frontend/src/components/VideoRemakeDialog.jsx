/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */
import React, { useEffect, useRef, useState } from "react";
import { t } from "../i18n.js";
import { modelLabel } from "../api/modelSelection.js";

export default function VideoRemakeDialog({ item, project, models, session, action, close, busy }) {
  const dialog = useRef(null);
  const submitting = useRef(false);
  const [confirmed, setConfirmed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [ambientAudio, setAmbientAudio] = useState(() =>
    session?.delivery?.ambient_audio ?? project.brief.delivery?.ambient_audio ?? true);
  const modelId = session?.model_overrides?.video || project.brief.model_overrides.video;
  const model = models.find(value => value.id === modelId);
  const resolution = session?.resolution || project.brief.resolution;
  const count = item.shot ? 1 : item.episode.shots.length;
  const seconds = item.shot ? item.shot.duration : item.episode.shots.reduce((sum, shot) => sum + shot.duration, 0);
  const locked = saving || busy;
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);
  async function submit(event) {
    event.preventDefault();
    if (submitting.current || locked || !confirmed || !model) return;
    submitting.current = true;
    setSaving(true);
    setError("");
    try {
      const result = await action("video_remake", item.shot?.id || "", true, "",
        [item.episode.script.number], { AllowPaidRetry: true,
          VideoModelId: modelId, VideoResolution: resolution,
          VideoAmbientAudio: !!model.native_audio && ambientAudio });
      if (result?.ok) close();
      else setError(result?.error || t("重做任务未提交，请稍后重试。"));
    } catch (failure) { setError(failure.message); }
    finally { submitting.current = false; setSaving(false); }
  }
  return <dialog className="revision-dialog" ref={dialog} aria-labelledby="remake-title"
    onCancel={event => { if (saving) event.preventDefault(); else close(); }}>
    <form onSubmit={submit}>
      <div className="revision-header">
        <div><span className="revision-eyebrow">{t("视频新版本")}</span>
          <h2 id="remake-title">{t(item.shot ? "按当前模型重做片段" : "按当前模型重做本集")}</h2>
          <p>{t("第 {0} 集", [item.episode.script.number])}
            {item.shot && ` · ${t("镜头")} ${item.shot.order}`}</p></div>
        <button type="button" className="revision-close" aria-label={t("关闭")} disabled={saving} onClick={close}>×</button>
      </div>
      <div className="revision-body">
        <aside className="revision-context">
          <span className="revision-section-label">{t("本次制作")}</span>
          <h3>{model ? modelLabel(model) : modelId || t("请先选择视频模型")}</h3>
          <p>{modelId} · {resolution} · {project.brief.ratio}</p>
          <p>{t("{0} 个片段 · {1} 秒", [count, seconds])}</p>
        </aside>
        <div className="revision-editor">
          <p>{t("复用已确认的剧本、分镜、参考素材和有效配音，按当前选择重新生成视频，完成后自动合成声音与字幕。")}</p>
          <label className="revision-section-label" htmlFor="remake-ambient-audio">{t("环境声音")}</label>
          <select id="remake-ambient-audio" className="remake-audio" disabled={locked || !model?.native_audio}
            value={model?.native_audio ? (ambientAudio ? "generate" : "none") : "unavailable"}
            onChange={event => { setAmbientAudio(event.target.value === "generate"); setConfirmed(false); }}>
            {model?.native_audio ? <>
              <option value="generate">{t("环境声 · 自动生成")}</option>
              <option value="none">{t("环境声 · 不生成")}</option>
            </> : <option value="unavailable">{t("环境声 · 需后期添加")}</option>}
          </select>
          <p>{t(model?.native_audio
            ? "开启后按分镜生成环境声与动作音效，保留原有配音方案；背景音乐仍需添加后期音轨。"
            : "所选模型不能生成环境声音，可更换视频模型或添加后期音轨。")}</p>
          <p className="revision-next">{t("原作品和费用记录保留在原项目。新版本只记录本次新增费用，可从「会话项目」切回原作品。")}</p>
          <label className="recovery-confirm"><input type="checkbox" checked={confirmed} disabled={locked}
            onChange={event => setConfirmed(event.target.checked)} />
            {t("同意重新制作所选视频，视频生成及必要的文本检查、配音或字幕处理可能产生费用")}</label>
          {error && <p className="revision-error" role="alert">{t(error)}</p>}
        </div>
      </div>
      <div className="revision-footer"><span>{t("完成后更新新版本，原作品保留")}</span><div>
        <button type="button" disabled={saving} onClick={close}>{t("取消")}</button>
        <button className="revision-save" type="submit" disabled={locked || !confirmed || !model}>
          {saving ? t("正在提交…") : t("创建新版本并重做")}</button>
      </div></div>
    </form>
  </dialog>;
}
