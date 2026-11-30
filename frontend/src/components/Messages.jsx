/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React, { useEffect, useRef, useState } from "react";
import { MediaPreview } from "./MediaPreview";
import { copyText } from "../clipboard.js";

function CopyMessage({ text, onError }) {
  const [copiedText, setCopiedText] = useState(null);
  const [copying, setCopying] = useState(false);
  const timer = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);
  const copied = copiedText === text;
  const copy = async () => {
    setCopying(true);
    try {
      await copyText(text);
      setCopiedText(text);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopiedText(null), 2000);
    } catch {
      setCopiedText(null);
      onError?.(t("复制失败，请选中文案手动复制。"));
    } finally {
      setCopying(false);
    }
  };
  return <div className="message-actions">
    <button type="button" className={`message-copy${copied ? " copied" : ""}`}
      onClick={copy} disabled={copying} aria-label={t("复制这条消息")} title={t("复制这条消息")}>
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {copied ? <path d="m5 12 4 4L19 6" /> : <>
          <rect x="8" y="8" width="12" height="12" rx="2" />
          <path d="M16 8V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h4" />
        </>}
      </svg>
      <span aria-live="polite">{copied ? t("已复制") : t("复制")}</span>
    </button>
  </div>;
}

export default function Messages({ messages, api, onError }) {
  return <div aria-live="polite">{messages.map((message, index) => {
    const text = message.content?.user_input ?? message.content?.response_content ?? message.text ?? "";
    return <article key={message.id || index} data-message-id={message.message_id || message.id}
      className={`message ${message.role}`}>
      {message.role !== "user" && <div className="avatar" aria-label="ThinkReel">✦</div>}
      <div className="bubble">
        <div>{text}</div>
        {message.stream_status === "interrupted" && <div className="meta">{t("回答已中断，请发送新消息继续")}</div>}
        {message.attachments?.map(file => <details key={file.filename || file.file} className="attachment">
          <summary>{t("查看素材 ·")}{file.name || file.filename || file.file}</summary>
          <MediaPreview artifact={file} api={api} onError={onError} />
        </details>)}
        {message.model && <div className="meta">{message.model}</div>}
        {typeof text === "string" && text.trim() && <CopyMessage text={text} onError={onError} />}
      </div>
    </article>;
  })}</div>;
}
