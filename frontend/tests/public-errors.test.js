/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { consumeEvents, createClient } from "../src/api/client.js";
import { userError } from "../src/publicErrors.js";
import { failureSummary, recoveryMessage } from "../src/productionJobs.js";

test("raw backend errors are never displayed, including legacy task failures", async () => {
  const raw = "HTTP 400 Seedream PrivateProviderCode request_id=private-api-token";
  const original = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: raw, error_id: "a".repeat(32) }),
    { status: 400 });
  try {
    await assert.rejects(createClient().json("/test"), error =>
      error.message === userError(raw) && error.errorId === "a".repeat(32));
    assert.equal(failureSummary({ error: raw }), userError(raw));
    assert.equal(recoveryMessage(raw), userError(raw));
    assert.match(userError("项目预算不足，请提高预算或调整制作方案。"), /预算/);
  } finally { globalThis.fetch = original; }
});

test("legacy stream errors are presented with safe messages", async () => {
  const events = [];
  await consumeEvents(new Response('data: {"type":"RUN_ERROR","message":"HTTP 500 Seedream private-api-error"}\n\n'),
    event => events.push(event));
  assert.equal(events[0].message, userError(""));
});

test("storyboard confirmation retains the actionable speech recovery message", async () => {
  const detail = "分镜对白与当前声音方案不匹配，请在分镜工作台调整声音方案后重新确认。";
  const original = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ detail }), { status: 400 });
  try {
    await assert.rejects(createClient().json("/api/sessions/offline/actions",
      { Action: "storyboard", TargetId: "1" }), error => error.message === detail);
  } finally { globalThis.fetch = original; }
});
