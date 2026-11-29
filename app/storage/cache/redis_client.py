# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Redis 仅作可失效缓存；不承担唯一的会话/记忆持久化。

Redis is an expendable cache, never the sole persistent store for sessions or memories.
"""
import json
from urllib.parse import urlencode, urlsplit, parse_qs


class RedisClient:
    def __init__(self, url, ttl=300, client=None):
        if client is None:
            from redis import Redis
            client = Redis.from_url(url, socket_connect_timeout=3, socket_timeout=3, decode_responses=True)
        self.client, self.ttl = client, ttl

    @classmethod
    def from_config(cls, config):
        options = config.connection_options()
        url = options.pop("url", None)
        psm = options.pop("psm", "")
        if url and not urlsplit(url).hostname:
            psm = parse_qs(urlsplit(url).query).get("redis_psm", [""])[0]
        if psm:
            try:
                from bytedredis import Client
            except ImportError as exc:
                raise ImportError("Redis PSM 模式需要内部 bytedredis 包；普通云 Redis 请填写 host。") from exc
            if not url:
                if options.get("ssl"):
                    raise ValueError("Redis PSM 模式不支持 tls；请使用平台提供的 host/TLS 连接")
                query = {key: options[key] for key in ("db", "socket_timeout", "socket_connect_timeout")}
                query["redis_psm"] = psm
                url = "redis://?" + urlencode(query)
            client = Client.from_url(url)
        else:
            from redis import Redis
            client = (Redis.from_url(url, decode_responses=True, **options) if url else
                      Redis(decode_responses=True, **options))
        return cls("", ttl=config.ttl, client=client)

    def read(self, key):
        value = self.client.get(key)
        return json.loads(value) if value else None

    def add(self, key, value):
        self.client.set(key, json.dumps(value, ensure_ascii=False), ex=self.ttl)

    def delete(self, key):
        self.client.delete(key)

    def close(self):
        self.client.close()
