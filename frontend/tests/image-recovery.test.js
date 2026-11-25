/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { imageRecovery } from "../src/imageRecovery.js";
import { failureSummary } from "../src/productionJobs.js";

test("moderation rejection provides recovery instructions and asset location", () => {
  const asset = { name: "主角", reference: { status: "failed", error: { kind: "content_rejected" } } };
  assert.equal(imageRecovery(asset).unknown, false);
  assert.match(imageRecovery(asset).message, /修改|调整/);
  assert.match(failureSummary({ error: "HTTP 400: output image may contain sensitive information" },
    { assets: [asset] }), /主角.*修改描述或导入图片/);
});

test("old submitting records and unknown variants require verification", () => {
  assert.equal(imageRecovery({ reference: { status: "submitting" } }).unknown, true);
  assert.equal(imageRecovery({ reference: { status: "ready" },
    variants: [{ status: "submitting" }] }).unknown, true);
  assert.equal(imageRecovery({ reference: { status: "generated" } }).unknown, false);
  assert.equal(imageRecovery({}).rejected, false);
});
