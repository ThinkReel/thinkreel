/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { jobStage, stageProgress, latestStep, formatDuration } from "../src/productionProgress.js";

const project = () => ({
  brief: { episodes: 2, episode_seconds: 10, shot_seconds: 5, variants_per_asset: 2 },
  candidates: [],
  assets: [
    { reference: { status: "ready" }, variants: [{ status: "ready" }, { status: "submitting" }] },
    { reference: { status: "ready" }, variants: [] },
  ],
  episodes: [
    { script: { number: 1 }, shots: [
      { request: { model: "mock" }, clip: { file: "1.mp4" }, narration: "旁白", voice: { status: "ready" } },
      { request: {}, clip: {}, remote: { status: "submitted", task_id: "task-2" }, narration: "等待", voice: {} },
    ], output: {} },
    { script: { number: 2 }, shots: [], output: {} },
  ],
});

test("automatic task resolves real substage and accepts historical checkpoints", () => {
  assert.equal(jobStage({ stage: "auto", status: "running", events: [
    { stage: "references", message: "开始 references" }, { stage: "variants", message: "生成变体" },
    { message: "角色变体 2" },
  ] }), "variants");
  assert.equal(jobStage({ stage: "auto", events: [{ message: "开始 storyboard" }] }), "storyboard");
  assert.equal(jobStage({ stage: "auto", status: "queued", events: [] }, ["variants", "生成全量变体"]), "variants");
});

test("unfinished model calls never count as completed pictures or change progress over time", () => {
  const value = project(), job = { stage: "variants", status: "running", events: [] };
  assert.deepEqual([stageProgress(value, job).done, stageProgress(value, job).total], [1, 4]);
  assert.equal(stageProgress(value, job).percent, 25);
  value.assets[0].variants[1].status = "generated";
  assert.equal(stageProgress(value, job).percent, 25);
  value.assets[0].variants[1].status = "ready";
  assert.equal(stageProgress(value, job).percent, 50);
});

test("shot counters honor selected episodes and require saved outputs", () => {
  const value = project(), job = { stage: "video", episode_numbers: [1], events: [] };
  assert.equal(stageProgress(value, job).percent, 50);
  assert.match(stageProgress(value, job).detail, /等待模型生成 1 个/);
  value.episodes[0].shots[1].remote.status = "succeeded";
  assert.equal(stageProgress(value, job).percent, 50);
  assert.match(stageProgress(value, job).detail, /等待下载完成 1 个/);
  value.episodes[0].shots[1].clip = { file: "2.mp4" };
  assert.equal(stageProgress(value, job).percent, 100);
  assert.equal(stageProgress(value, { ...job, episode_numbers: [1, 2] }).percent, 50);
  assert.equal(stageProgress(value, { ...job, stage: "prompts" }).done, 1);
  assert.equal(stageProgress(value, { ...job, stage: "voice" }).done, 1);
  assert.equal(stageProgress(value, { ...job, stage: "edit" }).done, 0);
});

test("unknown totals stay indeterminate and stage messages use visible labels", () => {
  assert.equal(stageProgress(project(), { stage: "discover" }).percent, null);
  assert.equal(stageProgress(project(), { stage: "postprocess" }).total, null);
  assert.equal(latestStep({ events: [{ message: "开始 storyboard" }] }), "正在制作分镜");
  assert.equal(formatDuration(65000), "1 分 5 秒");
  assert.equal(formatDuration(-1), "0 秒");
});
