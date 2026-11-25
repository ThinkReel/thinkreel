/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "./../i18n.js";

import { userError } from "../publicErrors.js";

export function createClient(token = "", onUnauthorized = () => {}) {
  async function request(path, body, { signal, headers: extraHeaders = {} } = {}) {
    const headers = { ...extraHeaders };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (body && !(body instanceof FormData)) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(path, {
        method: "POST", headers, signal,
        body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
      });
    } catch (error) {
      if (signal?.aborted) throw error;
      throw new Error(userError(""));
    }
    if (!response.ok) {
      if (response.status === 401) onUnauthorized();
      const data = await response.json().catch(() => ({}));
      const error = new Error(response.status === 401 ? t("请先登录或检查连接设置。") : userError(data.detail));
      error.status = response.status;
      error.errorId = /^[a-f0-9]{32}$/.test(data.error_id || "") ? data.error_id : undefined;
      throw error;
    }
    return response;
  }
  return {
    request,
    json: async (path, body, options) => {
      const response = await request(path, body, options);
      try { return await response.json(); }
      catch { throw new Error(userError("")); }
    },
  };
}

// 支持跨网络分块、UTF-8 汉字和 CRLF，不依赖 fetch 一次读到完整事件。
// Support network chunks, UTF-8 Chinese characters and CRLF without assuming fetch returns
// complete events in one read.
export async function consumeEvents(response, onEvent, { idleTimeout = 45000 } = {}) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "", finished = false;
  function dispatch(chunk) {
    const data = chunk.split("\n").filter(line => line.startsWith("data:"))
      .map(line => line.slice(5).trimStart()).join("\n");
    if (data) {
      const event = JSON.parse(data);
      if (event.type === "RUN_ERROR") event.message = userError(event.message);
      const id = chunk.split("\n").find(line => line.startsWith("id:"))?.slice(3).trim();
      const nextIndex = id && /^\d+$/.test(id) ? Number(id) : undefined;
      if (["RUN_FINISHED", "RUN_ERROR"].includes(event.type)) finished = true;
      onEvent(event, nextIndex);
    }
  }
  try {
    while (true) {
      let timer;
      let chunk;
      try {
        chunk = await Promise.race([reader.read(), new Promise((_, reject) => {
          timer = setTimeout(() => reject(new Error(t("响应连接中断，等待事件超时"))), idleTimeout);
        })]);
      } finally { clearTimeout(timer); }
      const { value, done } = chunk;
      buffer += decoder.decode(value, { stream: !done });
      buffer = buffer.replace(/\r\n/g, "\n");
      let boundary;
      while ((boundary = buffer.indexOf("\n\n")) >= 0) {
        dispatch(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 2);
      }
      if (done) {
        if (buffer.trim()) dispatch(buffer);
        if (!finished) throw new Error(t("响应连接中断，正在尝试续接"));
        break;
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

// 每次重试复用原 RequestId 和消息，游标只在事件成功应用后推进。
// Reuse the original RequestId and message on every retry; advance the cursor only after
// successfully applying events.
export async function reconnectEvents(api, path, body, onEvent, {
  retries = 5, onReconnect = () => {}, signal,
  isComplete,
  delay = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds)),
} = {}) {
  let cursor = body.FromIndex ?? body.from_index ?? 0;
  let terminal = false;
  let attempts = 0;
  while (!terminal) {
    try {
      const response = await api.request(path, { ...body, FromIndex: cursor }, { signal });
      await consumeEvents(response, (event, nextIndex) => {
        if (nextIndex !== undefined && nextIndex <= cursor) return;
        onEvent(event, nextIndex);
        if (nextIndex !== undefined) cursor = nextIndex;
        terminal = ["RUN_FINISHED", "RUN_ERROR"].includes(event.type);
      });
      return cursor;
    } catch (error) {
      if (terminal) return cursor;
      if (signal?.aborted || (error.status && error.status < 500) || attempts >= retries) throw error;
      // 会话快照可能已经包含终止事件，此时从末尾续接会得到空流。
      // Session snapshots may already contain terminal events; resuming at the end then returns an empty
      // stream.
      if (isComplete && await isComplete(cursor).catch(() => false)) return cursor;
      attempts += 1;
      onReconnect(attempts);
      await delay(Math.min(500 * 2 ** (attempts - 1), 8000));
    }
  }
  return cursor;
}

export async function downloadFile(api, filename) {
  const response = await api.request(`/api/files/${encodeURIComponent(filename)}`);
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
