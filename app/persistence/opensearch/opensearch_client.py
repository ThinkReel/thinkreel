# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""沿用原正文索引/用户过滤设计，索引前缀隔离制作 Agent 数据。

Reuse original content indexes and user filters; index prefixes isolate production Agent data.
"""
import json
import hashlib
import uuid
from urllib.parse import urlparse


class OpenSearchClient:
    def __init__(self, url, prefix="thinkreel", username="", password="", client=None):
        if client is None:
            from opensearchpy import OpenSearch
            parsed = urlparse(url)
            if (parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username
                    or parsed.password or parsed.query or parsed.fragment):
                raise ValueError("OpenSearch URL 必须为无凭证 HTTP/HTTPS 地址")
            client = OpenSearch(hosts=[url], http_auth=(username, password) if username else None,
                                verify_certs=True, timeout=5, max_retries=0)
        self.client, self.prefix = client, prefix

    def index_name(self, collection):
        return f"{self.prefix}-{collection.replace('_', '-')}"

    def put_content(self, data):
        """每次写入创建独立正文，CAS 失败不会覆盖已提交版本。

        Create independent content on each write; failed CAS never overwrites committed versions.
        """
        index, id = self.index_name("contents"), uuid.uuid4().hex
        self.client.index(index=index, id=id, op_type="create", refresh=False,
                          body={"data": data.decode("utf-8"), "sha256": hashlib.sha256(data).hexdigest()})
        return {"content_id": id, "content_index": index}

    def get_contents(self, references):
        loaded = {}
        for start in range(0, len(references), 200):
            group = references[start:start + 200]
            response = self.client.mget(body={"docs": [
                {"_index": index, "_id": id} for index, id in group]})
            docs = response.get("docs", [])
            if len(docs) != len(group):
                raise ValueError("正文批量响应数量不符")
            for reference, document in zip(group, docs, strict=True):
                if not document.get("found") or document.get("error"):
                    raise ValueError("OpenSearch 正文不存在或读取失败")
                if (document["_index"], document["_id"]) != reference:
                    raise ValueError("OpenSearch 正文引用不匹配")
                source = document["_source"]
                data = source["data"].encode("utf-8")
                if hashlib.sha256(data).hexdigest() != source["sha256"]:
                    raise ValueError("OpenSearch 正文哈希不匹配")
                loaded[reference] = json.loads(data)
        return loaded

    def delete_content(self, reference):
        try:
            self.client.delete(index=reference["content_index"], id=reference["content_id"], refresh=False)
        except Exception as exc:
            if getattr(exc, "status_code", None) != 404:
                raise

    def delete_projection(self, collection, id, version):
        try:
            self.client.delete(index=self.index_name(collection), id=id, version=version,
                               version_type="external_gte", refresh=False)
        except Exception as exc:
            if getattr(exc, "status_code", None) not in {404, 409}:
                raise

    def add(self, collection, document):
        self.client.index(index=self.index_name(collection), id=document["id"], refresh=False,
                          body={**document, "content": json.dumps(document["content"], ensure_ascii=False)})

    def bulk_versioned(self, writes):
        body = []
        for collection, document, version in writes:
            body.extend([{"index": {"_index": self.index_name(collection), "_id": document["id"],
                                    "version": version, "version_type": "external_gte"}},
                         {**document, "content": json.dumps(document.get("content", document), ensure_ascii=False)}])
        response = self.client.bulk(body=body, refresh=False)
        if len(response.get("items", [])) != len(writes):
            raise ValueError("索引批量响应数量不符")
        errors = []
        for item in response["items"]:
            result = item["index"]
            status = result["status"]
            # 相同版本的 payload 由 SQL 唯一键固定；旧版本仅接受明确的版本冲突。
            # SQL unique keys fix payloads for each version; older versions accept only explicit version
            # conflicts.
            conflict = status == 409 and result.get("error", {}).get("type") == "version_conflict_engine_exception"
            errors.append(None if 200 <= status < 300 or conflict else RuntimeError(f"index status {status}"))
        return errors

    def read(self, collection, id):
        try:
            document = self.client.get(index=self.index_name(collection), id=id)["_source"]
        except Exception as exc:
            if getattr(exc, "status_code", None) == 404:
                return None
            raise
        return {**document, "content": json.loads(document["content"])}

    def search(self, user_id, query, limit=6):
        result = self.client.search(index=self.index_name("memories"), body={
            "size": limit, "query": {"bool": {"filter": [{"term": {"user_id.keyword": user_id}}],
                                            "must": [{"match": {"content": query}}]}}})
        return [hit["_id"] for hit in result["hits"]["hits"]]

    def close(self):
        self.client.close()
