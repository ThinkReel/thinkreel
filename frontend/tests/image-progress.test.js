/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { imageProgress } from "../src/imageProgress.js";
import { imageRecovery } from "../src/imageRecovery.js";

const running = { stage: "references", status: "running", created_at: "2026-11-23T12:00:00Z" };

test("reference batch distinguishes queued, generating, saving and completed pictures", () => {
  assert.equal(imageProgress({}, [{ ...running, status: "queued" }]).state, "waiting");
  assert.equal(imageProgress({}, [running]).state, "waiting");
  assert.equal(imageProgress({ status: "submitting" }, [running]).state, "generating");
  assert.equal(imageProgress({ status: "generated" }, [running]).state, "saving");
  assert.equal(imageProgress({ status: "ready", file: "ref.png" }, [running]), null);
  assert.equal(imageProgress({}, [{ ...running, stage: "video" }]), null);
});

test("unknown and rejected requests keep recovery even while other requests finish", () => {
  const asset = { reference: { status: "submitting" } };
  assert.equal(imageRecovery(asset, [running]).unknown, false);
  for (const status of ["queued", "failed", "cancelled", "succeeded"]) {
    assert.equal(imageProgress(asset.reference, [{ ...running, status }]), null);
    assert.equal(imageRecovery(asset, [{ ...running, status }]).unknown, true);
  }
  asset.reference.error = { kind: "submission_unknown" };
  assert.equal(imageProgress(asset.reference, [running]), null);
  assert.equal(imageRecovery(asset, [running]).unknown, true);
  asset.reference = { status: "failed", error: { kind: "content_rejected" } };
  assert.equal(imageProgress(asset.reference, [running]), null);
  assert.equal(imageRecovery(asset, [running]).rejected, true);
});

test("variants have independent progress and automatic jobs use their actual stage", () => {
  const job = { ...running, stage: "auto", events: [
    { at: "2026-11-23T12:01:00Z", message: "开始 variants", stage: "variants" },
    { at: "2026-11-23T12:02:00Z", message: "角色变体 2" },
  ] };
  const asset = { reference: { status: "ready" },
    variants: [{ status: "ready" }, { status: "submitting" }, {}] };
  assert.equal(imageProgress(asset.reference, [job]), null);
  assert.equal(imageProgress(asset.variants[1], [job], "variants").state, "generating");
  assert.equal(imageProgress(asset.variants[2], [job], "variants").state, "waiting");
  assert.equal(imageProgress(asset.variants[1], [job], "variants").startedAt, job.events[0].at);
  assert.equal(imageRecovery(asset, [job]).unknown, false);
  assert.equal(imageRecovery(asset, [running]).unknown, true);
});

test("saved remote results need a continuation after a download failure, never an active spinner", () => {
  const progress = imageProgress({ status: "generated" }, [{ ...running, status: "failed" }]);
  assert.equal(progress.state, "save_pending");
  assert.equal(progress.active, false);
  assert.equal(progress.startedAt, null);
  assert.equal(imageProgress({}, []), null);
});
