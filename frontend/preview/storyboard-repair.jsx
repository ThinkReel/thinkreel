/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

// 仅内存状态；用于核验声音调整入口、处理提示和重新确认，不调用制作接口。
// In-memory state only; verify audio adjustment entry points, processing feedback and
// reconfirmation without production API calls.
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import StoryboardBoard from "../src/components/StoryboardBoard";
import "../src/styles.css";

function Preview() {
  const [phase, setPhase] = useState("blocked");
  const [confirmed, setConfirmed] = useState(false);
  const project = { id: "repair-preview", assets: [], brief: {
    episode_seconds: 120, shot_seconds: 10, voiceover: true, native_audio: false,
  }, episodes: [{ script: { number: 1, title: "天可汗·押不上韵" }, storyboard_approved: confirmed,
    shots: Array.from({ length: 12 }, (_, i) => ({ id: `shot-${i}`, order: i + 1, duration: 10,
      beat: "众人回应称号", visual: "人物停顿后微笑", camera: "中景",
      narration: phase === "fixed" ? "称号需要众人的认可。" : "", sound: "自然环境声" })) }] };
  const jobs = phase === "running" ? [{ id: "preview-job", stage: "storyboard", status: "running",
    created_at: new Date().toISOString(), episode_numbers: [1], payload: { storyboard_operation: "repair" },
    events: [{ stage: "storyboard", message: "第 1 集：正在调整分镜声音与画面" }] }] : [];
  const checks = { status: phase === "fixed" ? "passed" : "blocked",
    issues: Array.from({ length: 12 }, (_, i) => ({ order: i + 1 })) };
  return <main style={{ maxWidth: 1100, margin: "40px auto", padding: 24 }}>
    <p>分镜声音调整隔离验证 · 不调用制作接口</p>
    {phase === "running" && <button onClick={() => setPhase("fixed")}>模拟调整完成</button>}
    <StoryboardBoard snapshot={{ project, jobs, storyboard_checks: { "1": checks } }}
      repair={() => setPhase("running")} confirm={() => setConfirmed(true)} busy={false} />
  </main>;
}

createRoot(document.getElementById("root")).render(<Preview />);
