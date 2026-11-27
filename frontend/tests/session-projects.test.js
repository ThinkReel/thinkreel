import test from "node:test";
import assert from "node:assert/strict";
import { SessionState } from "../src/sessionState.js";

test("delayed snapshots cannot restore the abandoned project's jobs or preview after switching", () => {
  const state = new SessionState();
  const original = { session: { id: "chat", revision: 2, project_id: "original" },
    project: { id: "original", revision: 20, output: "old.mp4" },
    projects: [{ id: "original" }, { id: "new" }], jobs: [{ id: "old-job", revision: 4 }] };
  state.snapshot(original);
  const selected = { ...original, session: { id: "chat", revision: 3, project_id: "new" },
    project: { id: "new", revision: 1 }, jobs: [{ id: "new-job", revision: 1 }] };
  state.snapshot(selected);
  const stale = state.snapshot({ ...original, project: { ...original.project, revision: 90 } });
  assert.equal(stale.project.id, "new");
  assert.deepEqual(stale.jobs.map(job => job.id), ["new-job"]);
  assert.equal(stale.projects.length, 2);
  const returned = state.snapshot({ ...original, session: { ...original.session, revision: 4 } });
  assert.equal(returned.project.output, "old.mp4");
  assert.deepEqual(returned.jobs.map(job => job.id), ["old-job"]);
});
