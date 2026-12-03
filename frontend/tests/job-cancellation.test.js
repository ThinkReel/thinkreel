/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import test from "node:test";
import assert from "node:assert/strict";
import { createJobCancellation } from "../src/api/jobCancellation.js";
import { SessionState } from "../src/sessionState.js";

test("concurrent stop controls share a request and stale polls cannot erase accepted cancellation", async () => {
  let resolve, calls = 0;
  const client = createJobCancellation({ json: (path, body, options) => {
    calls++;
    assert.equal(path, "/api/jobs/job%2Fone/cancel");
    assert.deepEqual(body, {});
    assert.equal(options.signal.aborted, false);
    return new Promise(done => { resolve = done; });
  } });
  const first = client.cancel("job/one"), second = client.cancel("job/one");
  assert.equal(first, second);
  assert.equal(calls, 1);
  resolve({ id: "job/one", revision: 2, status: "running", cancel_requested: true });
  await first;
  const state = new SessionState();
  const snapshot = { session: { id: "s", project_id: "p", revision: 0 },
    project: { id: "p", revision: 0 }, jobs: [
      { id: "job/one", status: "running", revision: 1, cancel_requested: false },
      { id: "other", status: "running", revision: 1, cancel_requested: false },
    ] };
  assert.equal(state.snapshot(client.reconcile(snapshot)).jobs[0].cancel_requested, true);
  assert.equal(snapshot.jobs[0].cancel_requested, false);
  assert.equal(client.reconcile(snapshot).jobs[1].cancel_requested, false);
  const terminal = { ...snapshot, jobs: [{ id: "job/one", status: "succeeded", revision: 3 }] };
  assert.equal(state.snapshot(client.reconcile(terminal)).jobs[0].status, "succeeded");
  const retried = { jobs: [{ id: "job/one", status: "queued", revision: 4, cancel_requested: false }] };
  assert.equal(client.reconcile(retried).jobs[0].cancel_requested, false);
  assert.deepEqual(createJobCancellation({}).reconcile(snapshot), snapshot);
});

test("failed cancellation is retryable and never fabricates a cancellation flag", async () => {
  let calls = 0;
  const client = createJobCancellation({ json: async () => {
    if (++calls === 1) throw new Error("offline");
    return { id: "j", status: "failed", cancel_requested: false };
  } });
  await assert.rejects(client.cancel("j"), /offline/);
  const data = { jobs: [{ id: "j", status: "running", cancel_requested: false }] };
  assert.equal(client.reconcile(data).jobs[0].cancel_requested, false);
  assert.equal((await client.cancel("j")).status, "failed");
  assert.equal(client.reconcile(data).jobs[0].cancel_requested, false);
});
