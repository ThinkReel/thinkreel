/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "../i18n.js";

import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

function Icon({ name }) {
  const paths = {
    more: "M5 12h.01M12 12h.01M19 12h.01",
    rename: "m15 5 4 4M4 20l4-1L20 7a2.8 2.8 0 0 0-4-4L4 15z",
    pin: "m16 3 5 5-4 2-2 5-3-3-5 2 2-5-3-3zM9 15l-5 5",
    share: "M15 4l6 6-6 6v-4c-6 0-9 3-11 7 0-8 4-11 11-11z",
    select: "M10 6h10M10 12h10M10 18h10M4 6h.01M4 12h.01M4 18h.01",
    delete: "M3 6h18M9 6V4h6v2M5 6l1 14h12l1-14M10 10v6M14 10v6",
  };
  return <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth={name === "more" ? "3.5" : "1.6"} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={paths[name]} />
  </svg>;
}

function groupSessions(sessions) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const groups = new Map([t("置顶"), t("今天"), t("昨天"), t("7 天内"), t("30 天内"), t("更早")].map(name => [name, []]));
  [...sessions].sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || "") || b.id.localeCompare(a.id))
    .forEach(session => {
      const date = new Date(session.updated_at || session.created_at);
      date.setHours(0, 0, 0, 0);
      const age = Math.round((today - date) / 86400000);
      const name = session.pinned ? t("置顶") : age <= 0 ? t("今天") : age === 1 ? t("昨天")
        : age < 7 ? t("7 天内") : age < 30 ? t("30 天内") : t("更早");
      groups.get(name).push(session);
    });
  return [...groups].filter(([, items]) => items.length);
}

function SessionMenu({ target, dismiss, choose }) {
  const menu = useRef(null);
  const [position, setPosition] = useState({ top: 0, left: 0 });
  useLayoutEffect(() => {
    const anchor = target.anchor.getBoundingClientRect();
    const rect = menu.current.getBoundingClientRect();
    const left = Math.min(window.innerWidth - rect.width - 8, Math.max(8, anchor.right - rect.width));
    const top = anchor.bottom + rect.height + 6 <= window.innerHeight
      ? anchor.bottom + 6 : Math.max(8, anchor.top - rect.height - 6);
    setPosition({ left, top });
    menu.current.querySelector("button")?.focus();
  }, [target]);
  useEffect(() => {
    const outside = event => {
      if (!menu.current?.contains(event.target) && !target.anchor.contains(event.target)) dismiss();
    };
    const reposition = event => { if (!menu.current?.contains(event.target)) dismiss(); };
    document.addEventListener("pointerdown", outside);
    window.addEventListener("resize", dismiss);
    window.addEventListener("scroll", reposition, true);
    return () => {
      document.removeEventListener("pointerdown", outside);
      window.removeEventListener("resize", dismiss);
      window.removeEventListener("scroll", reposition, true);
    };
  }, [target, dismiss]);
  const entries = [["rename", t("重命名")], ["pin", target.session.pinned ? t("取消置顶") : t("置顶")],
    ["share", t("分享")], ["select", t("多选")], ["delete", t("删除")]];
  return createPortal(<div ref={menu} className="session-menu" role="menu" aria-label={t("对话操作")}
    style={position} onKeyDown={event => {
      if (event.key === "Escape") {
        event.preventDefault();
        dismiss();
        target.anchor.focus();
      } else if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
        event.preventDefault();
        const buttons = [...menu.current.querySelectorAll("button")];
        const index = buttons.indexOf(document.activeElement);
        const next = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1
          : (index + (event.key === "ArrowDown" ? 1 : -1) + buttons.length) % buttons.length;
        buttons[next].focus();
      } else if (event.key === "Tab") dismiss();
    }}>
    {entries.map(([action, label]) => <button key={action} type="button" role="menuitem"
      className={action === "delete" ? "danger" : ""} onClick={() => choose(action, target.session)}>
      <Icon name={action} /><span>{label}</span>
    </button>)}
  </div>, document.body);
}

function SessionDialog({ target, studio, close, deleted }) {
  const dialog = useRef(null);
  const submitting = useRef(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [name, setName] = useState(target.sessions[0].name);
  const [remaining, setRemaining] = useState(target.sessions);
  const [share, setShare] = useState(null);
  const [copied, setCopied] = useState(false);
  const rename = target.action === "rename", sharing = target.action === "share";
  const session = target.sessions[0];
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    if (rename) {
      const input = element.querySelector("input");
      input.focus();
      input.select();
    }
    return () => element.close();
  }, [rename]);
  useEffect(() => {
    if (!sharing) return;
    const controller = new AbortController();
    studio.api.json(`/api/sessions/${encodeURIComponent(session.id)}`, undefined, { signal: controller.signal })
      .then(data => {
        if (controller.signal.aborted) return;
        const text = [`# ${data.session.name}`, ...data.messages.map(message => {
          const body = message.content;
          const content = message.role === "user" ? body?.user_input : body?.response_content;
          const attachments = (message.attachments || []).map(file => t("附件：{0}", [file.filename])).join("\n");
          return `## ${message.role === "user" ? t("我") : "ThinkReel"}\n\n${content || message.text || ""}${attachments ? `\n\n${attachments}` : ""}`;
        })].join("\n\n");
        setShare(text);
      }).catch(failure => { if (!controller.signal.aborted) setError(failure.message); });
    return () => controller.abort();
  }, [sharing, studio.api, session.id]);
  async function submit(event) {
    event.preventDefault();
    if (submitting.current || (rename && !name.trim())) return;
    submitting.current = true;
    setSaving(true);
    setError("");
    try {
      if (rename) {
        await studio.updateSession(session.id, { Name: name.trim() });
        close();
      } else {
        const failures = [];
        for (const item of remaining) {
          try {
            await studio.deleteSession(item.id);
            deleted(item.id);
          } catch (failure) { failures.push({ item, message: failure.message }); }
        }
        if (!failures.length) close();
        else {
          setRemaining(failures.map(failure => failure.item));
          setError(t("有 {0} 段对话未删除：{1}", [failures.length, failures[0].message]));
        }
      }
    } catch (failure) { setError(failure.message || t("操作失败，请稍后重试。")); }
    finally { submitting.current = false; setSaving(false); }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(share);
      setCopied(true);
      setError("");
    } catch { setError(t("复制失败，请选中下方文本复制，或导出文件。")); }
  }
  function download() {
    const url = URL.createObjectURL(new Blob([share], { type: "text/markdown;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${session.name.replace(/[\\/:*?"<>|]/g, "_").slice(0, 60)}.md`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <dialog ref={dialog} className="session-dialog" aria-labelledby="session-dialog-title"
    aria-describedby="session-dialog-description" onCancel={event => {
      if (saving) event.preventDefault();
      else close();
    }}>
    <form onSubmit={submit}>
      <h3 id="session-dialog-title">{rename ? t("重命名对话") : sharing ? t("分享对话")
        : remaining.length === 1 ? t("删除这段对话？") : t("删除这 {0} 段对话？", [remaining.length])}</h3>
      {rename ? <input aria-label={t("对话名称")} value={name} maxLength={120}
        disabled={saving} onChange={event => setName(event.target.value)} /> : sharing
        ? <textarea className="session-share-text" aria-label={t("分享内容")} readOnly value={share ?? t("正在整理对话…")} />
        : <div className="delete-session-name">{remaining.slice(0, 3).map(item =>
          <div key={item.id}>{item.name}</div>)}{remaining.length > 3 && <div>{t("以及另外")}{remaining.length - 3}{t("段对话")}</div>}</div>}
      <p id="session-dialog-description">{rename ? t("为这段对话起一个容易查找的名字。")
        : sharing ? t("预览下方内容，复制对话或导出 Markdown 文件后分享。")
          : t("对话记录删除后无法恢复。制作项目和已生成的视频会保留。")}</p>
      {error && <p className="error" role="alert">{t(error)}</p>}
      <div className="actions">
        <button type="button" autoFocus={!rename} disabled={saving} onClick={close}>{sharing ? t("关闭") : t("取消")}</button>
        {sharing ? <>
          <button type="button" disabled={share === null} onClick={download}>{t("导出文件")}</button>
          <button type="button" disabled={share === null} onClick={copy}>{copied ? t("已复制") : t("复制对话")}</button>
        </> : <button className={rename ? "" : "delete-confirm"} type="submit"
          disabled={saving || (rename && (!name.trim() || name.trim() === session.name))}>
          {saving ? (rename ? t("正在保存…") : t("正在删除…")) : rename ? t("保存") : t("删除对话")}
        </button>}
      </div>
    </form>
  </dialog>;
}

export default function Sidebar({ studio, mobile, close, settings }) {
  const [target, setTarget] = useState(null);
  const [menu, setMenu] = useState(null);
  const [selecting, setSelecting] = useState(false);
  const [selected, setSelected] = useState(new Set());
  const [pending, setPending] = useState(null);
  const live = studio.sessions.filter(session => selected.has(session.id));
  const groups = groupSessions(studio.sessions);
  useEffect(() => { if (!mobile) setMenu(null); }, [mobile]);
  useEffect(() => {
    if (selecting && !studio.sessions.length) { setSelecting(false); setSelected(new Set()); }
  }, [selecting, studio.sessions.length]);
  function toggle(id) {
    setSelected(values => {
      const result = new Set(values);
      if (result.has(id)) result.delete(id); else result.add(id);
      return result;
    });
  }
  function exitSelection() { setSelecting(false); setSelected(new Set()); }
  async function choose(action, session) {
    setMenu(null);
    if (action === "select") { setSelecting(true); setSelected(new Set([session.id])); }
    else if (action === "pin") {
      setPending(session.id);
      try { await studio.updateSession(session.id, { Pinned: !session.pinned }); }
      catch (error) { studio.onError(error.message); }
      finally { setPending(null); }
    } else setTarget({ action, sessions: [session] });
  }
  return <aside className={`rail ${mobile ? "open" : ""}`}>
    <div className="brand"><div className="mark">T</div>ThinkReel <small>AGENT</small></div>
    <button className="new" onClick={() => { setMenu(null); exitSelection(); studio.newChat(); close(); }}>{t("＋ 开启新创作")}</button>
    <div className="session-list-heading"><div className="label">{selecting ? t("已选 {0} 段对话", [live.length]) : t("最近对话")}</div>
      {selecting ? <button onClick={exitSelection}>{t("取消")}</button>
        : <button title={t("多选对话")} aria-label={t("多选对话")} disabled={!studio.sessions.length}
          onClick={() => { setMenu(null); setSelecting(true); }}><Icon name="select" /></button>}
    </div>
    <nav className="sessions" aria-label={t("会话历史")} onScroll={() => setMenu(null)}>
      {groups.map(([label, items]) => <section className="session-group" key={label} aria-label={label}>
        <div className="session-group-label">{label}</div>
        {items.map(session => <div key={session.id}
          className={`session-row ${studio.current === session.id ? "active" : ""} ${selecting && selected.has(session.id) ? "selected" : ""}`}>
          {selecting && <input type="checkbox" aria-label={t("选择对话：{0}", [session.name])} checked={selected.has(session.id)}
            onChange={() => toggle(session.id)} />}
          <button className="session" title={session.name} aria-current={studio.current === session.id ? "true" : undefined}
            onClick={() => {
              setMenu(null);
              if (selecting) toggle(session.id);
              else studio.open(session.id).then(close).catch(error => studio.onError(error.message));
            }}>{session.pinned && <span className="session-pin"><Icon name="pin" /></span>}{session.name}</button>
          {!selecting && <button className={`session-more ${menu?.session.id === session.id ? "expanded" : ""}`}
            aria-label={t("更多操作：{0}", [session.name])} title={t("更多操作")} aria-haspopup="menu"
            aria-expanded={menu?.session.id === session.id} disabled={pending === session.id}
            onClick={event => setMenu(menu?.session.id === session.id ? null : { session, anchor: event.currentTarget })}>
            <Icon name="more" />
          </button>}
        </div>)}
      </section>)}
      {!studio.sessions.length && <p className="sessions-empty">{t("暂无对话，开启一次新创作吧")}</p>}
    </nav>
    {selecting && <div className="session-bulk-actions">
      <button onClick={() => setSelected(live.length === studio.sessions.length ? new Set()
        : new Set(studio.sessions.map(session => session.id)))}>{live.length === studio.sessions.length ? t("取消全选") : t("全选")}</button>
      <button className="danger" disabled={!live.length}
        onClick={() => setTarget({ action: "delete", sessions: live })}><Icon name="delete" />{t("删除")}{live.length ? ` (${live.length})` : ""}</button>
    </div>}
    <div className="railfoot"><span>{t("◉ 视频创作工作室")}</span>
      <button onClick={settings} aria-label={t("连接设置")}>⚙</button></div>
    {menu && <SessionMenu target={menu} dismiss={() => setMenu(null)} choose={choose} />}
    {target && <SessionDialog key={`${target.action}:${target.sessions.map(session => session.id).join(",")}`}
      target={target} studio={studio} close={() => setTarget(null)} deleted={id => {
        setSelected(values => { const result = new Set(values); result.delete(id); return result; });
      }} />}
  </aside>;
}
