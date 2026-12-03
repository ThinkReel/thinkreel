/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "./i18n.js";

/**
 * 草稿只用于阅读；保留已审阅集数，候选选择仍等待全部分集完成。
 * Drafts are for reading only; retain reviewed episodes while candidate selection waits for all
 * episodes to finish.
 */
export function scriptPreview(project, jobs = []) {
  const saved = project.candidates || [];
  const draft = project.script_draft || {};
  const drafts = draft.candidates || [];
  const owner = jobs.find(job => job.id === draft.job_id);
  if (draft.operation === "revise") {
    return { candidates: saved, status: "", draftNumber: null,
      selectable: saved.length > 0 && saved.every(c => c.episodes.length === project.brief.episodes),
      revisionDraft: { ...draft, status: owner?.status } };
  }
  const status = !drafts.length ? "" : draft.quality_status === "needs_repair"
    ? (draft.quality_message || t("待复核草稿 · 审稿未完成")) : owner?.status === "running"
    ? t("待审阅初稿 · {0}", [draft.round ? `第 ${draft.round} 轮优化后复审中` : "审稿中"])
    : owner?.status === "queued" ? t("待审阅初稿 · 等待继续审稿") : t("待复核草稿 · 审稿未完成");
  if (project.script_options?.length && !project.selected_script) {
    const selected = saved.find(c => c.id === project.script_choice);
    const working = drafts.find(c => c.id === project.script_choice);
    const finished = selected?.episodes || [];
    return { candidates: project.script_options, selectable: true, options: true,
      choice: project.script_choice, polishStatus: status, draftNumber: draft.episode_number,
      polished: [...finished.filter(e => e.number !== draft.episode_number || !working),
        ...(working?.episodes || [])] };
  }
  const candidates = drafts.length ? drafts.map(candidate => ({
    ...candidate,
    episodes: [
      ...(saved.find(item => item.id === candidate.id)?.episodes || [])
        .filter(episode => episode.number < draft.episode_number),
      ...candidate.episodes,
    ],
  })) : saved;
  return { candidates, status, draftNumber: drafts.length ? draft.episode_number : null,
    selectable: !drafts.length && saved.length > 0 && saved.every(candidate =>
      candidate.episodes.length === project.brief.episodes) };
}
