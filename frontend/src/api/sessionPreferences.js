/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

// Serialize writes per conversation; navigation and message submission wait for accepted preferences.
export class SessionPreferences {
  constructor(write) { this.write = write; }
  pending = new Map();
  errors = new Map();

  save(id, choices) {
    const previous = this.pending.get(id) || Promise.resolve();
    const request = previous.then(() => this.write(id, choices));
    const settled = request.then(() => this.errors.delete(id), error => {
      this.errors.set(id, error);
    }).finally(() => {
      if (this.pending.get(id) === settled) this.pending.delete(id);
    });
    this.pending.set(id, settled);
    return request;
  }

  async flush(id, { requireSaved = true } = {}) {
    // Include edits queued while an earlier request was in flight.
    while (this.pending.has(id)) await this.pending.get(id);
    if (requireSaved && this.errors.has(id)) throw this.errors.get(id);
  }
}
