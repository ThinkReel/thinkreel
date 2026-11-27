import React from "react";
import { t } from "../i18n.js";

export default function SessionProjects({ projects = [], current, busy, onSwitch }) {
  if (!projects.length) return null;
  const selected = projects.find(project => project.id === current);
  return <div className="session-projects">
    <label htmlFor="session-project">{t("会话项目")}
      <span className="session-projects-count">{projects.length}</span>
    </label>
    <div className="session-projects-control">
      <select id="session-project" value={current || ""} disabled={busy}
        aria-describedby="session-project-help" title={selected ? `${selected.title} · ${selected.id.slice(0, 6)}` : undefined}
        onChange={event => onSwitch(event.target.value)}>
        {projects.map(project => <option key={project.id} value={project.id}>
          {`${project.title}${projects.some(other => other.id !== project.id && other.title === project.title)
            ? ` · ${project.id.slice(0, 6)}` : ""}${project.id === current ? ` · ${t("当前")}` : ""}`}
        </option>)}
      </select>
      <svg className="session-projects-chevron" width="14" height="14" viewBox="0 0 24 24"
        fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
        <path d="m7 10 5 5 5-5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
    <small id="session-project-help">{t("切回已有项目，继续修改制作")}</small>
  </div>;
}
