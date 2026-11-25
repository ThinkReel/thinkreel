/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

import english from "./locales/en.js";

export function initialLanguage(storage = globalThis.localStorage, browserLanguage = globalThis.navigator?.language) {
  const query = typeof location === "undefined" ? null : new URLSearchParams(location.search).get("lang");
  const saved = storage?.getItem("thinkreel-language");
  return ["zh", "en"].includes(query) ? query
    : ["zh", "en"].includes(saved) ? saved : browserLanguage?.startsWith("zh") ? "zh" : "en";
}

let language = typeof window === "undefined" ? "zh" : initialLanguage();
const patterns = Object.entries(english).filter(([key]) => /\{\d+\}/.test(key)).map(([key, value]) => {
  const indexes = [...key.matchAll(/\{(\d+)\}/g)].map(match => match[1]);
  const expression = key.split(/(\{\d+\})/).map(part => /^\{\d+\}$/.test(part)
    ? "(.+?)" : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("");
  return { expression: new RegExp(`^${expression}$`), indexes, value };
});
export const getLanguage = () => language;
export function subscribeLanguage(listener) {
  window.addEventListener("thinkreel-language", listener);
  return () => window.removeEventListener("thinkreel-language", listener);
}
export function setLanguage(value) {
  if (!["zh", "en"].includes(value)) return;
  language = value;
  localStorage.setItem("thinkreel-language", value);
  const url = new URL(location.href);
  if (url.searchParams.has("lang")) {
    url.searchParams.set("lang", value);
    history.replaceState(null, "", url);
  }
  document.documentElement.lang = value === "zh" ? "zh-CN" : "en";
  window.dispatchEvent(new Event("thinkreel-language"));
}

export function t(message, values = []) {
  if (typeof message !== "string") return message;
  let result = language === "en" ? english[message] || message : message;
  if (language === "en" && result === message && /[\u3400-\u9fff]/.test(message)) {
    for (const pattern of patterns) {
      const match = message.match(pattern.expression);
      if (match) {
        const parameters = {};
        pattern.indexes.forEach((index, position) => { parameters[index] = match[position + 1]; });
        return pattern.value.replace(/\{(\d+)\}/g, (placeholder, index) => t(parameters[index] ?? placeholder));
      }
    }
  }
  return result.replace(/\{(\d+)\}/g, (match, index) => values[index] === undefined ? match : t(values[index]));
}
