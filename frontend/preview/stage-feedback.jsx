/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

// 隔离界面预演：仅使用内存数据和人工释放的上传请求，不调用制作 API。
// Isolated UI walkthrough using only in-memory data and manually released upload requests, without
// production API calls.
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import ProductionResults from "../src/components/ProductionResults";
import Composer from "../src/components/Composer";
import "../src/styles.css";

const started = new Date(Date.now() - 75000).toISOString();
const shot = order => ({ id: `shot-${order}`, order, beat: "发现门外的来客", duration: 5,
  visual: "人物伸手开门，看到等候的来客。", camera: "中景，缓慢推进", sound: "自然环境声",
  narration: "故事从这里开始", asset_ids: ["scene"], clip: {}, remote: {}, voice: {}, request: {} });
const base = {
  id: "stage-feedback-preview", mode: "mock", selected_script: "selected", reserved_cny: 0,
  brief: { title: "生成提示隔离预演", episodes: 2, episode_seconds: 10, shot_seconds: 5,
    variants_per_asset: 2, budget_cny: 100, ratio: "9:16", voiceover: true },
  assets: [{ id: "scene", name: "主场景", description: "安静的室内", approved: true,
    reference: { status: "ready", mock: true }, variants: [{ status: "ready" }, { status: "ready" }],
    invariants: "木桌与侧面自然光", visual_prompt: "窗边的木桌" }],
  episodes: [1, 2].map(number => ({ script: { number, title: "门外的来客", synopsis: "人物发现门外有来客。" },
    shots: [], output: {}, storyboard_approved: false })),
};
let releaseUpload;
const api = { json: async (path, form) => {
  if (path !== "/api/files") throw new Error("预演不调用制作接口");
  const file = form.get("File");
  await new Promise(resolve => { releaseUpload = resolve; });
  return { filename: file.name, name: file.name };
} };

function Preview() {
  const [stage, setStage] = useState("storyboard");
  const [status, setStatus] = useState("running");
  const [draftState, setDraftState] = useState(false);
  const [currentEpisode, setCurrentEpisode] = useState(1);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const project = structuredClone(base);
  if (!["script", "discover", "references", "variants", "storyboard"].includes(stage)) {
    project.episodes.forEach(episode => { episode.shots = [shot(1), shot(2)]; episode.storyboard_approved = true; });
  }
  if (draftState && stage === "storyboard") {
    project.episodes[0].storyboard_draft = { job_id: "preview-job", shots: [shot(1), shot(2)], round: 0 };
  }
  const job = { id: "preview-job", stage: "auto", status, created_at: started, episode_numbers: [1, 2],
    events: [{ message: `开始 ${stage}`, stage, at: started },
      { message: `第 ${currentEpisode} 集${stage === "storyboard" ? "分镜 1–2" : "正在处理"}`, stage, at: started }] };
  const snapshot = { project, jobs: [job], next: [stage, "继续制作"], activity: [] };
  return <main style={{ maxWidth: 1040, margin: "0 auto", padding: 24 }}>
    <div style={{ position: "sticky", top: 0, background: "#141713", padding: 12, zIndex: 1 }}>
      <b>隔离预演 · 不调用模型</b>
      <div className="actions">
        <label>预演阶段 <select aria-label="预演阶段" value={stage} onChange={event => setStage(event.target.value)}>
          {["storyboard", "script", "discover", "prompts", "video", "voice", "edit", "optimize", "postprocess"]
            .map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label>任务状态 <select aria-label="任务状态" value={status} onChange={event => setStatus(event.target.value)}>
          {["running", "queued", "failed", "succeeded", "cancelled"].map(value => <option key={value}>{value}</option>)}
        </select></label>
        <button onClick={() => setDraftState(value => !value)}>切换首稿返回</button>
        <button onClick={() => setCurrentEpisode(value => value === 1 ? 2 : 1)}>切换处理集数</button>
        <button onClick={() => releaseUpload?.()}>完成模拟上传</button>
      </div>
    </div>
    <ProductionResults snapshot={snapshot} api={api} action={async () => ({ ok: true })}
      busy={false} onError={setError} />
    <Composer api={api} models={[]} skills={[]} mode="mock" session={{ id: "preview" }}
      send={async () => true} busy={false} onError={setError} draft={draft} setDraft={setDraft} />
    {error && <p role="alert">{error}</p>}
  </main>;
}
createRoot(document.getElementById("root")).render(<Preview />);
