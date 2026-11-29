/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import { t } from "./i18n.js";

const safeMessages = new Set([
  "上次分镜优化的文本请求未收到完整结果，本次已停止，未重复调用审稿或生成视频。请核实原请求；确认可能再次计费后才能重试。",
  "视频服务无法读取参考图片。请恢复图片访问后再重试，已生成的内容会保留。",
  "镜头内容更新后需要重新检查，系统会重新校验后继续制作。",
  "生成前问题尚未解决，原任务已保留，本次未重新生成；请查看镜头的优化建议。",
  "自动优化已达到本次处理上限，请查看保存的镜头问题并调整制作方案。",
  "参考图片自动适配未完成，请调整该素材描述或导入参考图后继续；已完成素材会保留。",
  "分镜参考与当前视频模型不兼容，请在分镜工作台调整拍法或模型后继续。",
  "剧本修改范围经自动纠正仍不符合要求，请缩小修改范围后重试；原稿和已完成分集已保留。",
  "分镜对白与当前声音方案不匹配，请在分镜工作台调整声音方案后重新确认。",
  "操作未完成，请稍后重试；已完成的内容会保留。",
  "参考图片未通过内容检查，请调整素材描述或导入参考图片后继续。",
  "生成结果待确认，请先核实已有结果，再决定是否重新生成，避免重复付费。",
  "项目预算不足，请提高预算或调整制作方案。",
  "模型账户余额不足，请补足余额后继续；已完成的内容会保留。",
  "模型服务认证失败，请检查 API Key 和访问权限后重试；已完成的内容会保留。",
  "模型服务请求过于频繁，请稍后重试；已完成的内容会保留。",
  "模型服务连接中断，提交结果可能未确认。请先查看已有任务，再决定是否重新提交。",
  "原任务编号缺失，请关联已有任务，或确认提交结果未知时重新提交的风险后重试。",
  "当前操作正在处理中，请等待完成或刷新状态后再操作。",
  "当前版本已进入制作，请创建新项目版本后修改。",
  "请先准备并确认参考素材，再继续制作。",
  "重新生成可能再次计费，请确认后再操作。",
  "内容处理未完成，请调整要求或稍后重试。",
  "参考图片无法导入，请使用公开可访问的 HTTPS 图片地址。",
  "素材不可用，请重新选择或上传文件。",
  "操作状态已变化，请刷新后重试。",
  "输入信息不符合要求，请检查后重新提交。",
  "当前操作暂时无法执行，请刷新项目状态后重试。",
  "项目、任务或文件不存在。",
  "请先登录或检查连接设置。",
  "本轮对话处理步骤已达到上限。请查看项目进度后发送新消息继续。",
  "运行被中断。请查看项目状态后发送新消息继续。",
  "这条消息未完成处理，请在当前会话继续。",
  "服务暂时不可用，请稍后重试。",
]);

export function userError(text) {
  // #region debug-point C:error-allowlist
  if (typeof window !== "undefined" && new URLSearchParams(window.location.search).has("debugStoryboard")) fetch("http://127.0.0.1:7777/event", { method: "POST", body: JSON.stringify({ sessionId: "storyboard-confirmation-block", runId: new URLSearchParams(window.location.search).get("debugRun") || "pre-fix", hypothesisId: "C", location: "publicErrors:userError", msg: "[DEBUG] error allowlist", data: { allowed: safeMessages.has(text), speechMismatch: text === "分镜对白与当前声音方案不匹配，请在分镜工作台调整声音方案后重新确认。" } }) }).catch(() => {});
  // #endregion
  const duration = /^配音实测 \d{1,5}(?:\.\d{1,3})? 秒，超过镜头可用的 \d{1,5}(?:\.\d{1,3})? 秒。请缩短旁白或调整镜头时长。$/;
  const measured = typeof text === "string" && duration.test(text)
    ? text.match(/[\d.]+/g) : null;
  if (measured) return t("配音实测 {0} 秒，超过镜头可用的 {1} 秒。请缩短旁白或调整镜头时长。", measured);
  const narration = typeof text === "string" && text.match(/^镜头 (\d{1,5}(?:、\d{1,5})*) 的旁白仍超时，自动压缩未通过验收。请修改这些镜头的旁白后继续；已完成内容会保留。$/);
  if (narration) return t("镜头 {0} 的旁白仍超时，自动压缩未通过验收。请修改这些镜头的旁白后继续；已完成内容会保留。", [narration[1]]);
  // Classify legacy failures into fixed messages without exposing provider text.
  if (typeof text === "string" && !safeMessages.has(text)) {
    if (/余额不足|insufficient[ _-]?(?:balance|credit|quota)|not enough (?:balance|credit)|Arrearage/i.test(text))
      return t("模型账户余额不足，请补足余额后继续；已完成的内容会保留。");
    if (/预算不足|预算不能低于/.test(text))
      return t("项目预算不足，请提高预算或调整制作方案。");
    if (/HTTP\s*40[13]|invalid[_ -]?(?:api[_ -]?)?key|authentication|unauthorized/i.test(text))
      return t("模型服务认证失败，请检查 API Key 和访问权限后重试；已完成的内容会保留。");
    if (/HTTP\s*429|rate[_ -]?limit|too many requests/i.test(text))
      return t("模型服务请求过于频繁，请稍后重试；已完成的内容会保留。");
  }
  return t(safeMessages.has(text) ? text : "操作未完成，请稍后重试；已完成的内容会保留。");
}
