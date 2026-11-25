/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { stageActivity } from "../src/stageActivity.js";

const project = {
  brief: { episodes: 2, episode_seconds: 10, shot_seconds: 5, variants_per_asset: 2 },
  candidates: [], assets: [],
  episodes: [1, 2].map(number => ({ script: { number }, shots: [] })),
};
const job = {
  id: "board", status: "running", stage: "auto", episode_numbers: [1, 2],
  created_at: "2026-11-23T12:00:00Z", events: [
    { stage: "variants", message: "开始 variants" },
    { stage: "storyboard", message: "开始 storyboard", at: "2026-11-23T12:01:00Z" },
    { stage: "storyboard", message: "第 1 集分镜 1–2", at: "2026-11-23T12:01:01Z" },
  ],
};
const episodeActivity = (number, jobs = [job], value = project) =>
  stageActivity(value, jobs, ["storyboard"], { stages: ["storyboard"], episodeNumber: number });

test("storyboard shows first response wait, real saved count, stage time and per-episode queue", () => {
  assert.match(episodeActivity(1).label, /正在生成分镜/);
  assert.equal(episodeActivity(1).count, "已完成 0 / 2 个镜头");
  assert.equal(episodeActivity(1).startedAt, job.events[1].at);
  assert.equal(episodeActivity(2).waiting, true);
  assert.match(episodeActivity(2).message, /处理第 1 集/);
  const onlySecond = { ...job, episode_numbers: [2], events: [{ stage: "storyboard", message: "处理第 2 集" }] };
  assert.equal(episodeActivity(1, [onlySecond]), null);
  assert.equal(episodeActivity(2, [onlySecond]).waiting, false);
});

test("reviewing draft is readable but not counted as saved; old and failed drafts never animate", () => {
  const draft = { job_id: job.id, shots: [{ order: 1 }], round: 0 };
  const value = { ...project, episodes: [{ ...project.episodes[0], storyboard_draft: draft }] };
  assert.equal(episodeActivity(1, [job], value).reviewing, true);
  assert.equal(stageActivity(value, [job]).reviewing, true);
  assert.match(episodeActivity(1, [job], value).label, /正在审阅分镜/);
  assert.equal(episodeActivity(1, [job], value).count, "已完成 0 / 2 个镜头");
  draft.round = 1;
  assert.match(episodeActivity(1, [job], value).label, /优化并复审/);
  draft.job_id = "old";
  assert.equal(episodeActivity(1, [job], value).reviewing, false);
  for (const status of ["failed", "cancelled", "succeeded"]) {
    assert.equal(episodeActivity(1, [{ ...job, status }], value), null);
  }
  assert.equal(episodeActivity(1, [{ ...job, status: "queued" }], value).waiting, true);
});

test("finished episodes retain completion rather than looking queued behind another episode", () => {
  const value = { ...project, episodes: [
    { ...project.episodes[0], shots: [{ order: 1 }, { order: 2 }] }, project.episodes[1],
  ] };
  const other = { ...job, events: [...job.events, { stage: "storyboard", message: "处理第 2 集" }] };
  assert.equal(episodeActivity(1, [other], value), null);
  assert.equal(episodeActivity(2, [other], value).waiting, false);
});

test("all long stages expose safe notices before any output and ignore other stages", () => {
  for (const stage of ["script", "discover", "prompts", "voice", "video", "edit", "optimize", "postprocess"]) {
    const activity = stageActivity(project, [{ ...job, stage, events: [] }]);
    assert.equal(activity.stage, stage);
    assert.match(activity.label, /正在/);
    assert.ok(activity.message);
  }
  assert.equal(stageActivity(project, [job], undefined, { stages: ["voice"] }), null);
  assert.equal(stageActivity(project, []), null);
  const active = stageActivity(project, [job, { ...job, id: "later", status: "queued",
    updated_at: "2026-11-23T13:00:00Z" }]);
  assert.equal(active.job.id, job.id);
  assert.match(stageActivity(project, [{ ...job, cancel_requested: true }]).label, /停止/);
});

test("automatic stage changes discard old episode scope, including historical checkpoints", () => {
  const switched = { ...job, events: [...job.events, { message: "开始 prompts" }] };
  const activity = stageActivity(project, [switched], undefined, { episodeNumber: 2 });
  assert.equal(activity.stage, "prompts");
  assert.equal(activity.currentEpisode, null);
  assert.equal(activity.waiting, false);
});
