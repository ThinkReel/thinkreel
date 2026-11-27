// Isolated visual preview; project switching uses memory only and never calls production APIs.
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import SessionProjects from "../src/components/SessionProjects";
import "../src/styles.css";

const projects = [
  { id: "ca81ef-preview", title: "最后一盏灯" },
  { id: "2a7c6b-preview", title: "三日凌空" },
  { id: "bf320a-preview", title: "三日凌空" },
  { id: "d08f42-preview", title: "一封穿越漫长冬夜、最终抵达海边灯塔的来信" },
];

function Preview() {
  const [current, setCurrent] = useState(projects[1].id);
  const [busy, setBusy] = useState(false);
  const narrow = new URLSearchParams(location.search).has("narrow");
  return <main style={{ width: narrow ? 360 : 760, maxWidth: "100%", margin: "32px auto" }}>
    <div className="actions" style={{ padding: "0 16px 20px" }}>
      <span className="label">隔离预演 · 不调用制作接口</span>
      <a style={{ color: "var(--accent-soft)" }} href={narrow ? "./session-projects.html" : "?narrow"}>
        {narrow ? "桌面布局" : "窄屏布局"}
      </a>
      <label><input type="checkbox" checked={busy} onChange={event => setBusy(event.target.checked)} /> 正在切换</label>
    </div>
    <section className="production-pane" style={{ border: "1px solid var(--line)", borderRadius: 10, overflow: "hidden" }}>
      <div className="pane-heading"><div><span className="pane-symbol">▦</span><b>制作项目</b></div></div>
      <SessionProjects projects={projects} current={current} busy={busy} onSwitch={setCurrent} />
      <div className="production-workspace">
        <h3 style={{ margin: "0 0 10px" }}>{projects.find(project => project.id === current).title}</h3>
        <p style={{ margin: 0, color: "var(--muted)", fontSize: 12 }}>预算 ¥100 · 预留 ¥82.46 · 9:16 · 60秒/集</p>
        <p style={{ margin: "18px 0 0", color: "var(--accent-soft)", fontSize: 12 }}>参考素材 12 / 12 已确认</p>
      </div>
    </section>
  </main>;
}

createRoot(document.getElementById("root")).render(<Preview />);
