/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { scriptPreview } from "../src/scriptPreview.js";
import { stageProgress } from "../src/productionProgress.js";

test("concept drafts stay selectable while only the chosen script contributes to approval progress", () => {
  const concepts = ["a", "b", "c"].map(id => ({ id, episodes: [{ number: 1, script: `Sample ${id}` }] }));
  const job = { id: "polish", stage: "script", status: "failed", payload: { script_choice: "b" } };
  const project = { brief: { episodes: 2 }, script_options: concepts, script_choice: "b", candidates: [
    { id: "b", episodes: [{ number: 1, script: "Approved" }] },
  ], script_draft: { job_id: job.id, episode_number: 2, quality_status: "needs_repair",
    candidates: [{ id: "b", episodes: [{ number: 2, script: "Pending" }] }] } };
  const view = scriptPreview(project, [job]);
  assert.equal(view.selectable, true);
  assert.equal(view.choice, "b");
  assert.deepEqual(view.candidates, concepts);
  assert.deepEqual(view.polished.map(episode => episode.script), ["Approved", "Pending"]);
  const progress = stageProgress(project, job);
  assert.deepEqual([progress.done, progress.total], [1, 2]);
});

test("first draft is readable during review but cannot be selected", () => {
  const project = { brief: { episodes: 2 }, script_draft: { job_id: "j1", episode_number: 1,
    round: 0, candidates: [{ id: "c1", episodes: [{ number: 1, script: "初稿" }] }] } };
  const value = scriptPreview(project, [{ id: "j1", status: "running" }]);
  assert.equal(value.candidates[0].episodes[0].script, "初稿");
  assert.match(value.status, /待审阅初稿.*审稿中/);
  assert.equal(value.selectable, false);
  assert.equal(value.draftNumber, 1);
  assert.match(scriptPreview(project, [{ id: "j1", status: "queued" }]).status, /等待继续/);
  assert.match(scriptPreview(project, [{ id: "j2", status: "running" }]).status, /待复核草稿/);
  assert.match(scriptPreview(project, [{ id: "j1", status: "cancelled" }]).status, /待复核草稿/);
});

test("later draft retains reviewed episodes and only finalized complete candidates enable selection", () => {
  const project = { brief: { episodes: 2 }, candidates: [{ id: "c1", title: "原方向",
    episodes: [{ number: 1, script: "已审阅" }] }], script_draft: { job_id: "j1",
    episode_number: 2, round: 1, candidates: [{ id: "c1", title: "新方向",
      episodes: [{ number: 2, script: "修订版" }] }] } };
  const value = scriptPreview(project, [{ id: "j1", status: "running" }]);
  assert.deepEqual(value.candidates[0].episodes.map(episode => episode.script), ["已审阅", "修订版"]);
  assert.match(value.status, /第 1 轮优化后复审中/);
  assert.equal(value.selectable, false);
  project.script_draft = {};
  assert.equal(scriptPreview(project).selectable, false);
  project.candidates[0].episodes.push({ number: 2, script: "定稿" });
  assert.equal(scriptPreview(project).selectable, true);
  assert.equal(scriptPreview(project).status, "");
});

test("unaccepted draft shows the actual repair reason and remains unselectable", () => {
  const project = { brief: { episodes: 1 }, script_draft: {
    job_id: "j1", episode_number: 1, round: 3, quality_status: "needs_repair",
    quality_message: "草稿已保存，尚未通过验收；儿子对白与旁白争用声音",
    candidates: [{ id: "c1", episodes: [{ number: 1, script: "仍有争用" }] }],
  } };
  const preview = scriptPreview(project, [{ id: "j1", status: "failed" }]);
  assert.equal(preview.status, project.script_draft.quality_message);
  assert.equal(preview.selectable, false);
  assert.equal(preview.candidates[0].episodes[0].script, "仍有争用");
});
