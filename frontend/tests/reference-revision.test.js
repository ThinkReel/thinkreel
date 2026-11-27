/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */
import test from "node:test";
import assert from "node:assert/strict";
import { imageProgress, referenceRevisionProgress } from "../src/imageProgress.js";
import { imageRecovery } from "../src/imageRecovery.js";
import { stageProgress } from "../src/productionProgress.js";
import { failureSummary } from "../src/productionJobs.js";

const job = { id: "revision", stage: "references", status: "running",
  payload: { asset_ids: ["a"] }, created_at: "2026-11-26T12:00:00Z" };
const asset = { id: "a", approved: false, reference: {}, variants: [] };

test("reference revisions show submission, queue, generation, saving and review", () => {
  const pending = { action: "asset", target: "a", approved: false };
  assert.equal(referenceRevisionProgress(asset, [], undefined, pending).state, "submitting");
  assert.equal(referenceRevisionProgress(asset, [{ ...job, status: "queued" }]).step, 0);
  for (const [status, step] of [["submitting", 1], ["generated", 2], ["ready", 3]]) {
    const updated = { ...asset, reference: { status } };
    assert.equal(referenceRevisionProgress(updated, [job]).step, step);
  }
  const ready = { ...asset, reference: { status: "ready" } };
  assert.equal(referenceRevisionProgress(ready, [{ ...job, status: "succeeded" }]).state, "ready");
  assert.equal(referenceRevisionProgress({ ...ready, approved: true },
    [{ ...job, status: "succeeded" }]), null);
});

test("scoped reference jobs neither spin other cards nor hide their uncertain requests", () => {
  const other = { id: "b", reference: { status: "submitting" } };
  assert.equal(referenceRevisionProgress(other, [job]), null);
  assert.equal(imageProgress(other.reference, [job], "references", undefined, "b"), null);
  assert.equal(imageRecovery(other, [job]).unknown, true);
  const progress = stageProgress({ assets: [asset,
    { id: "b", reference: { status: "ready" } }], brief: {}, episodes: [] }, job);
  assert.equal(progress.total, 1);
  assert.equal(progress.done, 0);
});

test("failed and cancelled revisions stop spinning and explain recovery", () => {
  const failed = { ...job, status: "failed", error: "账户余额不足" };
  const failure = referenceRevisionProgress(asset, [failed]);
  assert.equal(failure.state, "failed");
  assert.equal(failure.active, false);
  assert.ok(failure.message);
  assert.doesNotMatch(failureSummary(failed, { assets: [asset] }), /原视频任务/);
  const unknown = referenceRevisionProgress({ ...asset, reference: { status: "submitting" } }, [failed]);
  assert.match(unknown.message, /待核实/);
  const unsaved = referenceRevisionProgress({ ...asset, reference: { status: "generated" } }, [failed]);
  assert.match(unsaved.message, /恢复保存/);
  assert.equal(referenceRevisionProgress(asset, [{ ...job, status: "cancelled" }]).active, false);
});
