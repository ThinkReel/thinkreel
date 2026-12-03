/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

export function createJobCancellation(api) {
  const pending = new Map();
  const accepted = new Map();
  return {
    cancel(id) {
      if (pending.has(id)) return pending.get(id);
      const request = api.json(`/api/jobs/${encodeURIComponent(id)}/cancel`, {},
        { signal: AbortSignal.timeout(10000) }).then(job => {
        if (job.cancel_requested) accepted.set(id, job.revision);
        return job;
      }).finally(() => pending.delete(id));
      pending.set(id, request);
      return request;
    },
    reconcile(data) {
      if (!data?.jobs) return data;
      return { ...data, jobs: data.jobs.map(job =>
        accepted.has(job.id) && (job.revision ?? 0) <= accepted.get(job.id)
          && ["queued", "running"].includes(job.status)
          ? { ...job, cancel_requested: true } : job) };
    },
  };
}
