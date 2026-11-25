/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React, { Children, useEffect, useRef, useState } from "react";

const defaultRatio = 45;
const preferenceKey = "thinkreel-chat-width";

export default function ResizableWorkspace({ hasProject, panel, children }) {
  const layout = useRef(null);
  const pointer = useRef(null);
  const [width, setWidth] = useState(0);
  const [dragging, setDragging] = useState(false);
  const [ratio, setRatio] = useState(() => {
    const saved = Number(sessionStorage.getItem(preferenceKey));
    return saved >= 20 && saved <= 80 ? saved : defaultRatio;
  });
  useEffect(() => {
    const element = layout.current;
    const observer = new ResizeObserver(() => setWidth(element.clientWidth));
    setWidth(element.clientWidth);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    sessionStorage.setItem(preferenceKey, String(ratio));
  }, [ratio]);

  const usable = Math.max(1, width - 8);
  const min = Math.min(50, 360 / usable * 100);
  const max = Math.max(min, Math.min(80, (usable - 440) / usable * 100));
  const effective = Math.max(min, Math.min(max, ratio));
  const update = value => setRatio(Math.max(min, Math.min(max, value)));
  const panes = Children.toArray(children);
  return <div ref={layout} className={`studio-layout ${hasProject ? "with-project" : ""} showing-${panel}${dragging ? " resizing" : ""}`}
    style={{ "--chat-width": width ? `${usable * effective / 100}px` : `${defaultRatio}%` }}>
    {t(panes[0])}
    {hasProject && <>
      <div className="workspace-divider" role="separator" tabIndex={0} aria-orientation="vertical"
        aria-label={t("调整创作对话宽度")} aria-valuemin={Math.round(min)} aria-valuemax={Math.round(max)}
        aria-valuenow={Math.round(effective)} aria-valuetext={t("创作对话占工作区 {0}%", [Math.round(effective)])}
        aria-describedby="workspace-resize-help" title={t("拖动调整宽度 · 方向键调整 · 双击恢复默认")}
        onPointerDown={event => {
          if (event.button !== 0) return;
          event.preventDefault();
          event.currentTarget.focus();
          pointer.current = event.pointerId;
          event.currentTarget.setPointerCapture(event.pointerId);
          setDragging(true);
        }}
        onPointerMove={event => {
          if (pointer.current !== event.pointerId) return;
          const left = layout.current.getBoundingClientRect().left;
          update((event.clientX - left - 4) / usable * 100);
        }}
        onPointerUp={event => {
          if (pointer.current !== event.pointerId) return;
          event.currentTarget.releasePointerCapture(event.pointerId);
        }}
        onLostPointerCapture={() => { pointer.current = null; setDragging(false); }}
        onDoubleClick={() => setRatio(defaultRatio)}
        onKeyDown={event => {
          const values = { ArrowLeft: effective - 2, ArrowRight: effective + 2, Home: min, End: max, Enter: defaultRatio };
          if (!(event.key in values)) return;
          event.preventDefault();
          update(values[event.key]);
        }} />
      <span id="workspace-resize-help" className="splitter-help">{t("左右方向键调整宽度，双击或按回车恢复默认。")}</span>
    </>}
    {panes.slice(1)}
  </div>;
}
