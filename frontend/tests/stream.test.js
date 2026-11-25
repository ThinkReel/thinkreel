/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { consumeEvents, createClient } from "../src/api/client.js";

test("SSE handles UTF-8, CRLF and multiple data events across arbitrary chunks", async () => {
  const payload = 'data: {"type":"TEXT_MESSAGE_CONTENT","delta":"雨夜归家"}\r\n\r\n'
    + 'data: {"type":"RUN_FINISHED"}\r\n\r\n';
  const bytes = new TextEncoder().encode(payload);
  const response = new Response(new ReadableStream({
    start(controller) { for (const byte of bytes) controller.enqueue(new Uint8Array([byte])); controller.close(); },
  }));
  const events = [];
  await consumeEvents(response, event => events.push(event));
  assert.deepEqual(events, [{ type: "TEXT_MESSAGE_CONTENT", delta: "雨夜归家" }, { type: "RUN_FINISHED" }]);
});

test("interrupted stream reports incomplete turn", async () => {
  await assert.rejects(() => consumeEvents(new Response('data: {"type":"TEXT_MESSAGE_CONTENT","delta":"半句"}\n\n'),
    () => {}), /响应连接中断/);
});

test("POST client preserves PascalCase and model dictionary keys", async () => {
  const original = globalThis.fetch;
  try {
    globalThis.fetch = async (path, options) => {
      assert.equal(path, "/api/sessions/x/chat");
      assert.equal(options.method, "POST");
      assert.equal(options.headers.Authorization, "Bearer test");
      assert.deepEqual(JSON.parse(options.body), { Message: "创作", ModelOverrides: { video: "minimax-h3" } });
      return Response.json({ ok: true });
    };
    assert.deepEqual(await createClient("test").json("/api/sessions/x/chat",
      { Message: "创作", ModelOverrides: { video: "minimax-h3" } }), { ok: true });
  } finally { globalThis.fetch = original; }
});

test("401 opens connection settings and surfaces error", async () => {
  const original = globalThis.fetch;
  let requested = false;
  try {
    globalThis.fetch = async () => Response.json({ detail: "需要有效 Bearer Token" }, { status: 401 });
    await assert.rejects(() => createClient("", () => { requested = true; }).json("/api/models"), /登录或检查连接设置/);
    assert.ok(requested);
  } finally { globalThis.fetch = original; }
});
