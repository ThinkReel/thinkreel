# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Tavily 检索适配：网页摘要只作为带出处的外部资料，不另行调用回答模型。

Tavily search adapter: treat sourced web summaries as external material without separately
invoking an answer model.
"""
import asyncio
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import re
import math
import os
import time
from urllib.parse import urlsplit, urlunsplit

import httpx


NOTICE = "搜索摘要是未核实的外部资料，需判断相关性；检索时间不等于发表时间，不能据此证明热度或爆款。"
SEARCH_URL = "https://api.tavily.com/search"
COUNTRIES = {"cn-zh": "china", "us-en": "united states", "uk-en": "united kingdom"}
TIME_RANGES = {"d": "day", "w": "week", "m": "month", "y": "year"}


def configuration():
    depth = os.environ.get("TAVILY_SEARCH_DEPTH", "").strip() or "advanced"
    if depth not in {"basic", "advanced", "fast", "ultra-fast"}:
        raise ValueError("TAVILY_SEARCH_DEPTH 须为 basic/advanced/fast/ultra-fast")
    try:
        timeout = float(os.environ.get("TAVILY_TIMEOUT_SECONDS", "").strip() or "20")
    except ValueError as error:
        raise ValueError("TAVILY_TIMEOUT_SECONDS 须为 1–20 秒") from error
    if not math.isfinite(timeout) or not 1 <= timeout <= 20:
        raise ValueError("TAVILY_TIMEOUT_SECONDS 须为 1–20 秒")
    return depth, timeout


def relevant(query, text):
    """粗筛完全无关的摘要；事实可靠性仍由创作流程核实。

    Filter clearly irrelevant summaries coarsely; the creative workflow still verifies factual
    reliability.
    """
    chinese = re.findall(r"[\u3400-\u9fff]+", query)
    pairs = {part[i:i + 2] for part in chinese for i in range(len(part) - 1)}
    words = {word for word in re.findall(r"[a-z0-9]{2,}", query.lower())
             if word not in {"the", "and", "for", "with", "site", "https", "http", "www", "com"}}
    text = text.lower()
    if pairs:
        return sum(pair in text for pair in pairs) >= max(1, math.ceil(len(pairs) * 0.3))
    if words:
        return any(re.search(rf"\b{re.escape(word)}\b", text) for word in words)
    return query.lower() in text


def response(query, status, notice=NOTICE, results=None):
    return {"query": query, "status": status, "provider": "tavily",
            "searched_at": datetime.now(timezone.utc).isoformat(),
            "results": results or [], "notice": notice, "cached": False}


def parameters(query, max_results, topic, region, timelimit):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 500:
        raise ValueError("搜索词须为 1–500 字符")
    if isinstance(max_results, bool) or not isinstance(max_results, int) or not 1 <= max_results <= 10:
        raise ValueError("结果条数须为 1–10")
    if topic not in {"general", "news", "finance"}:
        raise ValueError("搜索类别须为 general/news/finance")
    if region not in {"cn-zh", "us-en", "wt-wt", "uk-en"}:
        raise ValueError("地区须为 cn-zh/us-en/wt-wt/uk-en")
    if timelimit not in {None, "d", "w", "m", "y"}:
        raise ValueError("时间范围须为 d/w/m/y 或留空")
    return query.strip(), max_results, topic, region, timelimit


def search_web(query, max_results=5, topic="general", region="cn-zh", timelimit=None):
    """同步兼容入口；一次 Tavily POST，异常转为可继续创作的结果。

    Synchronous compatibility entry point; one Tavily POST converts exceptions into results that
    allow creation to continue.
    """
    try:
        query, max_results, topic, region, timelimit = parameters(
            query, max_results, topic, region, timelimit)
    except ValueError as exc:
        return response(query, "invalid", str(exc))
    api_key = os.environ.get("TAVILY_API_KEY", "").strip()
    if not api_key:
        return response(query, "unavailable", "Tavily 未配置：请在 .env 填写 TAVILY_API_KEY 并重启服务；可沿用已有素材继续创作。")
    try:
        depth, timeout = configuration()
    except ValueError as error:
        return response(query, "unavailable", str(error) + "；请修改配置并重启服务，可沿用已有素材继续创作。")
    body = {"query": query, "max_results": max_results, "topic": topic,
            "search_depth": depth, "auto_parameters": False, "include_answer": False,
            "include_raw_content": False, "include_images": False, "include_published_date": True}
    if topic == "general" and region in COUNTRIES:
        body["country"] = COUNTRIES[region]
    if timelimit:
        body["time_range"] = TIME_RANGES[timelimit]
    try:
        # 密钥仅在 HTTPS 授权头中发送；不跟随重定向，不自动重发可能已计费的请求。
        # Send secrets only in HTTPS authorization headers; do not follow redirects or automatically
        # resend potentially billed requests.
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            remote = client.post(SEARCH_URL, json=body, headers={"Authorization": f"Bearer {api_key}"})
        if remote.status_code in {401, 403}:
            return response(query, "unavailable", "Tavily 密钥无效或无访问权限：请检查 TAVILY_API_KEY 并重启服务；可沿用已有素材继续创作。")
        if remote.status_code in {432, 433}:
            return response(query, "unavailable", "Tavily 搜索额度已用尽或达到账号费用上限：请检查 Tavily 控制台；可沿用已有素材继续创作。")
        if remote.status_code in {429, 434}:
            return response(query, "unavailable", "Tavily 暂时限流或繁忙；请勿连续重试，可沿用已有素材继续创作。")
        remote.raise_for_status()
        payload = remote.json()
        rows = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            return response(query, "unavailable", "Tavily 返回的搜索结果格式异常；可沿用已有素材继续创作。")
        results, seen = [], set()
        for row in rows:
            if not isinstance(row, dict):
                continue
            url = row.get("url")
            if not isinstance(url, str) or len(url) > 2048:
                continue
            try:
                parts = urlsplit(url.strip())
                if (parts.scheme.lower() not in {"http", "https"} or not parts.hostname
                        or parts.username or parts.password or re.search(r"\s", url)):
                    continue
                url = urlunsplit(parts._replace(fragment=""))
            except ValueError:
                continue
            title = str(row.get("title") or "").strip()[:300]
            snippet = str(row.get("content") or "")[:1500]
            # Tavily 提供语义排序；不以中文词面匹配删除同义表达或英文原始来源。
            # Tavily supplies semantic ranking; do not remove synonyms or English original sources based on
            # Chinese lexical matching.
            if not title or url in seen:
                continue
            seen.add(url)
            results.append({"title": title, "url": url, "snippet": snippet,
                            "published_at": str(row.get("published_date") or "")[:80] or None,
                            "source": str(row.get("source") or parts.hostname)[:200]})
            if len(results) >= max_results:
                break
        return response(query, "ok" if results else "empty",
                        notice=NOTICE if results else "未获取相关、可用的搜索摘要；可换公开关键词或沿用已有素材，事实标为待核实。",
                        results=results)
    except httpx.TimeoutException:
        return response(query, "unavailable", "Tavily 搜索超时；可沿用已有素材继续创作，相关事实标为待核实。")
    except Exception:
        # 不向模型返回可能含代理凭证的供应商异常。
        # Do not return provider exceptions that may contain proxy credentials to the model.
        return response(query, "unavailable", "Tavily 搜索暂时不可用；可沿用已有素材继续创作，相关事实标为待核实。")


class TavilyWebSearch:
    """每个运行时最多一个在途请求；超时不再排队，缓存最多 128 条。

    At most one in-flight request per runtime; do not queue after timeout and retain at most 128
    cache entries.
    """
    def __init__(self, offline=False, timeout=25):
        self.offline, self.timeout = offline, timeout
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tavily-search")
        self.active = None
        self.cache = OrderedDict()
        self.closed = False

    async def search(self, query, max_results=5, topic="general", region="cn-zh", timelimit=None):
        try:
            key = parameters(query, max_results, topic, region, timelimit)
        except ValueError as exc:
            return response(query, "invalid", str(exc))
        if self.offline:
            return response(key[0], "offline", "当前为离线预演，未执行联网搜索；不能提供真实联网证据。")
        saved = self.cache.get(key)
        if saved and saved[0] > time.monotonic():
            self.cache.move_to_end(key)
            result = deepcopy(saved[1])
            result["cached"] = True
            return result
        if self.closed or (self.active is not None and not self.active.done()):
            return response(key[0], "unavailable", "Tavily 搜索正在处理或已关闭；请勿连续重试，可沿用已有素材继续创作。")
        self.active = self.executor.submit(search_web, *key)
        try:
            result = await asyncio.wait_for(asyncio.shield(asyncio.wrap_future(self.active)), self.timeout)
        except TimeoutError:
            result = response(key[0], "unavailable", "Tavily 搜索超时；可沿用已有素材继续创作，相关事实标为待核实。")
        self.cache[key] = (time.monotonic() + (600 if result["status"] == "ok" else 60), deepcopy(result))
        self.cache.move_to_end(key)
        while len(self.cache) > 128:
            self.cache.popitem(last=False)
        return result

    def close(self):
        self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)


# 历史同步/异步入口继续可用，实际供应商统一为 Tavily。
# Retain historical synchronous/asynchronous entry points, all using Tavily.
FreeWebSearch = TavilyWebSearch
