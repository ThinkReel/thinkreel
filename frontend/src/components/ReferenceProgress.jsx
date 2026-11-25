/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React, { useEffect, useState } from "react";
import { imageProgress } from "../imageProgress";
import { formatDuration } from "../productionProgress";

export default function ReferenceProgress({ record, jobs, stage = "references", next, compact = false, label }) {
  const progress = imageProgress(record, jobs, stage, next);
  const [now, setNow] = useState(Date.now);
  const active = !!progress?.active;
  useEffect(() => {
    if (!active) return;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [active, progress?.startedAt]);
  if (!progress) return null;
  const elapsed = now - Date.parse(progress.startedAt);
  return <div className={`reference-progress${compact ? " compact" : ""}`} role="status" aria-live="polite">
    <div className="reference-progress-heading">
      {active && <i className="reference-spinner" aria-hidden="true" />}
      <b>{label && `${label} · `}{t(progress.label)}</b>
    </div>
    <p>{t(progress.message)}</p>
    {active && Number.isFinite(elapsed) && <small aria-live="off">{t("本轮已等待")}{formatDuration(elapsed)}
    </small>}
  </div>;
}
