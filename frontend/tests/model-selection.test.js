/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */
import test from "node:test";
import assert from "node:assert/strict";
import { setImmediate } from "node:timers/promises";
import { compatibleSettings, modelPreferences, restoreSettings } from "../src/api/composerSettings.js";
import { SessionPreferences } from "../src/api/sessionPreferences.js";

const models = [
  { id: "seedance-pro", kind: "video", resolutions: ["480p", "720p", "1080p"],
    durations: [5, 10], aspect_ratios: ["9:16"], native_audio: true },
  { id: "minimax-h3", kind: "video", resolutions: ["768P", "2K"],
    durations: [10], aspect_ratios: ["9:16"] },
  { id: "image", kind: "image", aspect_ratios: ["9:16"] },
];
const session = { id: "session", project_id: "project", resolution: "768P",
  ratio: "9:16", shot_seconds: 10, model_overrides: { video: "seedance-pro", image: "image" } };

test("existing projects restore selected Seedance with supported resolution and unchanged timing", () => {
  const restored = restoreSettings(models, "mock", session);
  assert.equal(restored.choices.video, "seedance-pro");
  assert.equal(restored.resolution, "720p");
  assert.equal(restored.seconds, 10);
  assert.equal(modelPreferences(restored.choices, restored).Resolution, "720p");
  const h3 = compatibleSettings({ ...restored, choices: { ...restored.choices, video: "minimax-h3" } },
    models, "mock", session);
  assert.equal(h3.resolution, "768P");
});

test("explicit unsupported model capabilities never change fixed project timing or sound", () => {
  const value = compatibleSettings({ choices: { video: "minimax-h3", image: "image" },
    seconds: 7, ratio: "16:9", resolution: "768P", audio: "native" }, models, "mock", session);
  assert.equal(value.seconds, 7);
  assert.equal(value.ratio, "16:9");
  assert.equal(value.audio, "native");
});

test("submission waits until the final selection is saved and rejected writes block submission", async () => {
  const writes = [], releases = [];
  const preferences = new SessionPreferences((_id, choice) => new Promise((resolve, reject) => {
    writes.push(choice); releases.push({ resolve, reject });
  }));
  const first = preferences.save("session", "h3");
  const last = preferences.save("session", "seedance");
  let ready = false;
  const flush = preferences.flush("session").then(() => { ready = true; });
  await setImmediate();
  assert.deepEqual(writes, ["h3"]);
  releases[0].resolve();
  await first;
  await setImmediate();
  assert.deepEqual(writes, ["h3", "seedance"]);
  assert.equal(ready, false);
  releases[1].resolve();
  await last;
  await flush;
  const failed = preferences.save("session", "failed");
  await setImmediate();
  releases[2].reject(new Error("not saved"));
  await assert.rejects(failed, /not saved/);
  await assert.rejects(preferences.flush("session"), /not saved/);
  await preferences.flush("session", { requireSaved: false });
  const retry = preferences.save("session", "accepted");
  await setImmediate();
  releases[3].resolve();
  await retry;
  await preferences.flush("session");
});
