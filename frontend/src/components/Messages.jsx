/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React from "react";
import { MediaPreview } from "./MediaPreview";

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
      </div>
    </article>;
  })}</div>;
}
