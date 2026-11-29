/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import React, { useEffect, useRef, useState } from "react";
import { t } from "../i18n";
import { MediaPreview } from "./MediaPreview";

export default function NarrationDialog({ episode, shot, api, disabled, onSave, onClose }) {
  const dialog = useRef(null);
  const input = useRef(null);
  const submitting = useRef(false);
  const [value, setValue] = useState(shot.narration || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const window = Math.max(0, shot.duration - (shot.narration_start || 0));
  const characters = Array.from(value).length;
  const locked = saving || disabled;
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    input.current?.focus();
    return () => element.close();
  }, []);

  async function save(event) {
    event.preventDefault();
    if (locked || submitting.current || characters > 200) return;
    submitting.current = true;
    setSaving(true);
    setError("");
    try {
      const result = await onSave(value.trim());
      if (result?.ok) onClose();
      else setError(result?.error || t("旁白未保存，请稍后重试。"));
    } catch (failure) {
      setError(failure.message || t("旁白未保存，请稍后重试。"));
    } finally {
      submitting.current = false;
      setSaving(false);
    }
  }

  return <dialog ref={dialog} className="revision-dialog narration-dialog"
    aria-labelledby="narration-title" aria-describedby="narration-description"
    onCancel={event => { if (saving) event.preventDefault(); else onClose(); }}>
    <form onSubmit={save} onKeyDown={event => {
      if (event.key === "Enter" && (event.metaKey || event.ctrlKey) && !event.nativeEvent.isComposing) {
        event.preventDefault();
        event.currentTarget.requestSubmit();
      }
    }}>
      <div className="revision-header">
        <div><span className="revision-eyebrow">{t("第 {0} 集 · 镜头 {1}", [episode.script.number, shot.order])}</span>
          <h2 id="narration-title">{t("调整旁白")}</h2>
          <p id="narration-description">{t("保留关键事实，让声音从容落在画面里。")}</p></div>
        <button type="button" className="revision-close" aria-label={t("关闭修改面板")}
          disabled={saving} onClick={onClose}>×</button>
      </div>
      <div className="revision-body">
        <aside className="revision-context narration-context">
          <span className="revision-section-label">{t("声音时间窗")}</span>
          <div className="narration-window">{window.toFixed(2)}<small>{t("秒")}</small></div>
          <p>{t("镜头 {0} 秒 · 旁白从 {1} 秒开始", [shot.duration, shot.narration_start || 0])}</p>
          {Number.isFinite(shot.voice?.seconds) && <div className={`narration-measured${shot.voice.duration_status === "over" ? " over" : ""}`}>
            <span>{t("当前配音实测")}</span><b>{shot.voice.seconds.toFixed(2)} {t("秒")}</b>
          </div>}
          {shot.voice?.file && <MediaPreview artifact={shot.voice} kind="audio" api={api} onError={setError} />}
          <details><summary>{t("查看本镜画面")}</summary><p>{shot.visual}</p></details>
        </aside>
        <div className="revision-editor">
          <label htmlFor="narration-text" className="revision-section-label">{t("旁白正文")}</label>
          <textarea id="narration-text" ref={input} value={value} disabled={locked}
            aria-invalid={characters > 200 || !!error} aria-describedby="narration-hint"
            onChange={event => { setValue(event.target.value); setError(""); }} />
          <div className="revision-input-meta" id="narration-hint">
            <span>{t("建议短句，保留人物、动作与关键证据")}</span>
            <span className={characters > 200 ? "revision-error" : ""}>{characters} / 200</span>
          </div>
          <p className="revision-next">{t("保存后保留原稿；继续制作时自动检查时长，必要时缩短旁白并重新配音。配音与文本修订按所选模型计费。")}</p>
          {error && <p className="revision-error" role="alert">{t(error)}</p>}
        </div>
      </div>
      <div className="revision-footer">
        <span className="revision-shortcut">{t("⌘ / Ctrl + Enter 保存")}</span>
        <div><button type="button" disabled={saving} onClick={onClose}>{t("取消")}</button>
          <button type="submit" className="revision-save" disabled={locked || characters > 200}>
            {saving ? t("正在保存旁白…") : t("保存旁白")}<span aria-hidden="true">→</span>
          </button></div>
      </div>
    </form>
  </dialog>;
}
