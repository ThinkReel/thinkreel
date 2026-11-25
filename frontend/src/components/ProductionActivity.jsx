/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t, getLanguage } from "../i18n.js";

import React from "react";
import { activityText } from "../productionActions";

export default function ProductionActivity({ activity = [], project }) {
  if (!activity.length) return null;
  return <details className="production-activity">
    <summary>{t("操作记录")}<span>{activity.length}{t("次")}</span></summary>
    <ol>{activity.slice(-50).reverse().map(event => <li key={event.id}>
      <div><span className="activity-mark" aria-hidden="true">{event.approved ? "✓" : "↳"}</span>
        <span>{activityText(event, project)}</span>
        <time dateTime={event.at}>{new Date(event.at).toLocaleTimeString(getLanguage() === "en" ? "en-US" : "zh-CN",
          { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</time>
      </div>
      {event.feedback && <p className="activity-feedback">{event.feedback}</p>}
    </li>)}</ol>
    {activity.length > 50 && <p className="muted">{t("显示最近 50 次操作")}</p>}
  </details>;
}
