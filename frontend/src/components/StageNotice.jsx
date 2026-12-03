/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React, { useEffect, useState } from "react";
import { formatDuration } from "../productionProgress";

export default function StageNotice({ activity, compact = false, children }) {
  const [now, setNow] = useState(Date.now);
  const active = !!activity;
  useEffect(() => {
    if (!active) return;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [active, activity?.startedAt]);
  if (!activity) return null;
  const elapsed = now - Date.parse(activity.startedAt);
  return <div className={`stage-notice${compact ? " compact" : ""}`} role="status" aria-live="polite">
    <div className="stage-notice-heading">
      <i className="reference-spinner" aria-hidden="true" /><b>{t(activity.label)}</b>
      {activity.count && <span>{t(activity.count)}</span>}
      {children}
    </div>
    <p>{t(activity.message)}</p>
    {Number.isFinite(elapsed) && <small aria-live="off">{activity.clockLabel || t("任务已等待")} {formatDuration(elapsed)}</small>}
  </div>;
}
