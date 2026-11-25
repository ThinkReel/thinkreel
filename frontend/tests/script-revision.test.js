/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { scriptPreview } from "../src/scriptPreview.js";
import { stageProgress } from "../src/productionProgress.js";
import { actionText } from "../src/productionActions.js";

test("unfinished revision keeps all complete original candidates readable", () => {
  const candidates = [1, 2, 3].map(id => ({ id: String(id), title: `方案 ${id}`,
    episodes: [1, 2].map(number => ({ number, script: `原稿 ${id}/${number}` })) }));
  const project = { brief: { episodes: 2 }, candidates,
    script_draft: { operation: "revise", candidate_id: "1", job_id: "revise",
      episode_number: 2, candidates: [{ id: "1", episodes: [{ number: 2, script: "尚未审阅" }] }],
      completed: { 1: { number: 1, script: "新版第一集" } } } };
  for (const status of ["running", "queued", "failed", "cancelled"]) {
    const preview = scriptPreview(project, [{ id: "revise", status }]);
    assert.deepEqual(preview.candidates, candidates);
    assert.equal(preview.candidates[0].episodes[1].script, "原稿 1/2");
    assert.equal(preview.revisionDraft.status, status);
    assert.equal(preview.status, "");
    assert.equal(preview.selectable, true);
  }
});

test("revision progress uses revised episodes rather than complete original scripts", () => {
  const project = { brief: { episodes: 2 }, candidates: [1, 2, 3].map(id =>
    ({ id, episodes: [{ number: 1 }, { number: 2 }] })) };
  const job = { id: "revise", stage: "script", episode_numbers: [1, 2],
    payload: { script_operation: "revise" } };
  assert.equal(stageProgress(project, job).percent, 0);
  project.script_draft = { job_id: "old", completed: { 1: {}, 2: {} } };
  assert.equal(stageProgress(project, job).percent, 0);
  project.script_draft = { job_id: "revise", completed: { 1: {} } };
  assert.equal(stageProgress(project, job).percent, 50);
  project.script_draft = {};
  project.script_revisions = [{ job_id: "revise" }];
  assert.equal(stageProgress(project, job).percent, 100);
  assert.match(actionText("script", "", false, project), /后台调整并审稿/);
});
