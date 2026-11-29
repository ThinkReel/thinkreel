# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""SQLite/MySQL 共用的实体字段契约；SQL 基线由本模块生成并纳管。

Shared SQLite/MySQL entity field contract; generate and manage SQL baselines from this module.
"""
from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, ForeignKey, ForeignKeyConstraint, Index, Integer,
    JSON, MetaData, Numeric, String, Table, Text, UniqueConstraint,
)

metadata = MetaData()


BUSINESS_IDS = {
    "sessions": "session_id", "messages": "message_id", "memories": "memory_id",
    "projects": "project_id", "project_components": "record_id",
    "generation_operations": "operation_id", "project_ledger": "ledger_id",
    "jobs": "job_id", "media_files": "file_id", "artifacts": "artifact_id",
    "production_notes": "note_id", "index_outbox": "outbox_id",
    "chat_turns": "turn_id", "chat_events": "event_id", "chat_usage": "usage_id",
    "model_configs": "config_id",
    "session_projects": "link_id",
}


def identity():
    # SQLite 仅 INTEGER PRIMARY KEY 支持自增；MySQL 使用 BIGINT。
    # SQLite autoincrement requires INTEGER PRIMARY KEY; MySQL uses BIGINT.
    return Column("id", BigInteger().with_variant(Integer, "sqlite"),
                  primary_key=True, autoincrement=True)


def business_key(table):
    return table.c[table.info["business_id"]]


def revision():
    return Column("revision", BigInteger, nullable=False)


def text(name, length=200, nullable=False):
    return Column(name, String(length, collation="utf8mb4_bin").with_variant(String(length), "sqlite"),
                  nullable=nullable)


def timestamp(name):
    # UTC ISO-8601 固定格式，两个后端使用相同排序键与游标。
    # Fixed UTC ISO-8601 format; both backends use identical sort keys and cursors.
    return Column(name, String(40), nullable=False)


def entity(name, *columns, constraints=()):
    key = BUSINESS_IDS[name]
    return Table("thinkreel_" + name, metadata, identity(), text(key), revision(), *columns, *constraints,
                 UniqueConstraint(key, name="uq_" + name + "_identity"),
                 CheckConstraint("revision >= 0", name="ck_" + name + "_revision"),
                 info={"business_id": key}, sqlite_autoincrement=True,
                 mysql_engine="InnoDB", mysql_charset="utf8mb4")


sessions = entity("sessions", text("user_id"), text("name", 255), text("model_code"),
                  text("project_id", nullable=True), Column("next_message_index", BigInteger, nullable=False),
                  timestamp("created_at"), timestamp("updated_at"),
                  Column("pinned", Boolean, nullable=False, default=False),
                  Column("model_overrides", JSON, nullable=False, default=dict),
                  text("resolution", 40, nullable=True), Column("shot_seconds", Integer, nullable=True),
                  text("ratio", 16, nullable=True), text("image_size", 40, nullable=True),
                  text("voice_id", 100, nullable=True), Column("native_audio", Boolean, nullable=True),
                  Column("voiceover", Boolean, nullable=True),
                  Column("delivery", JSON(none_as_null=True), nullable=True),
                  text("content_language", 8, nullable=True),
                  constraints=(CheckConstraint("next_message_index >= 0", name="ck_sessions_sequence"),))
Index("ix_sessions_user_updated", sessions.c.user_id, sessions.c.updated_at.desc(), sessions.c.session_id.desc())

def location_columns(*, local_root=False):
    columns = [text("provider", 16), text("bucket", 255), text("endpoint", 1024),
               text("region", 100), text("prefix", 255), text("access_key_env", 200),
               text("secret_key_env", 200), text("session_token_env", 200)]
    if local_root:
        columns.append(text("root", 1024, nullable=True))
    return columns


blobs = Table("thinkreel_blobs", metadata, identity(), text("blob_id"), *location_columns(local_root=True),
              text("object_key", 1024), text("sha256", 64), Column("byte_size", BigInteger, nullable=False),
              text("mime", 128), Column("schema_version", Integer, nullable=False), timestamp("created_at"),
              CheckConstraint("byte_size >= 0", name="ck_blobs_size"),
              UniqueConstraint("blob_id", name="uq_blobs_identity"),
              info={"business_id": "blob_id"}, sqlite_autoincrement=True,
              mysql_engine="InnoDB", mysql_charset="utf8mb4")


def content_columns():
    return (
        Column("content_inline", JSON(none_as_null=True), nullable=True),
        Column("blob_id", String(200, collation="utf8mb4_bin").with_variant(String(200), "sqlite"),
               ForeignKey("thinkreel_blobs.blob_id"), nullable=True),
        text("content_sha256", 64),
        text("content_id", nullable=True),
        text("content_index", nullable=True),
    )


def content_constraint(name, inline="content_inline", blob="blob_id", prefix=""):
    id, index = prefix + "content_id", prefix + "content_index"
    return CheckConstraint(
        f"({inline} IS NOT NULL AND {blob} IS NULL AND {id} IS NULL AND {index} IS NULL) OR "
        f"({inline} IS NULL AND {blob} IS NOT NULL AND {id} IS NULL AND {index} IS NULL) OR "
        f"({inline} IS NULL AND {blob} IS NULL AND {id} IS NOT NULL AND {index} IS NOT NULL)",
        name="ck_" + name + "_content")


messages = entity("messages", text("session_id"), text("role", 32),
                  text("user_id"), text("model", nullable=True),
                  Column("attachments", JSON, nullable=False, default=list),
                  Column("failed", Boolean, nullable=False, default=False),
                  Column("message_index", BigInteger, nullable=False), timestamp("created_at"),
                  *content_columns(), constraints=(
                      ForeignKeyConstraint(
                          ["session_id"], ["thinkreel_sessions.session_id"], name="fk_messages_session"),
                      UniqueConstraint("session_id", "message_index", name="uq_messages_sequence"),
                      CheckConstraint("message_index >= 0", name="ck_messages_sequence"),
                      content_constraint("messages"),
                  ))
memories = entity("memories", text("user_id"), text("session_id", nullable=True), text("memory_type", 64),
                  Column("importance", Numeric(8, 6), nullable=False), timestamp("created_at"),
                  timestamp("updated_at"), *content_columns(), constraints=(content_constraint("memories"),))
Index("ix_memories_user_created", memories.c.user_id, memories.c.created_at.desc(), memories.c.memory_id.desc())

projects = entity("projects", text("mode", 16), Column("budget_micro_cny", BigInteger, nullable=False),
                  Column("reserved_micro_cny", BigInteger, nullable=False), text("selected_script", nullable=True),
                  text("title", 120), Column("requirements", Text, nullable=False),
                  text("style", 1000), Column("source", Text, nullable=True),
                  Column("source_blob_id", String(200, collation="utf8mb4_bin").with_variant(String(200), "sqlite"),
                         ForeignKey("thinkreel_blobs.blob_id"), nullable=True),
                  text("source_content_id", nullable=True), text("source_content_index", nullable=True),
                  Column("episodes", Integer, nullable=False), Column("episode_seconds", Integer, nullable=False),
                  Column("shot_seconds", Integer, nullable=False), text("ratio", 16), text("resolution", 40),
                  text("image_size", 40, nullable=True), Column("variants_per_asset", Integer, nullable=False),
                  Column("model_overrides", JSON, nullable=False),
                  Column("voiceover", Boolean, nullable=False), text("voice_id", 100, nullable=True),
                  Column("native_audio", Boolean, nullable=False),
                  Column("delivery", JSON(none_as_null=True), nullable=True),
                  Column("content_language", String(8), nullable=False, default="zh"),
                  timestamp("created_at"), timestamp("updated_at"),
                  constraints=(CheckConstraint(
                      "reserved_micro_cny >= 0 AND budget_micro_cny >= reserved_micro_cny",
                      name="ck_projects_budget"),
                      content_constraint("projects", "source", "source_blob_id", "source_"),))
components = entity("project_components", text("project_id"), text("kind", 32), text("component_id"),
                    Column("payload", JSON, nullable=False),
                    constraints=(UniqueConstraint("project_id", "kind", "component_id",
                                                  name="uq_components_identity"),))
Index("ix_components_project", components.c.project_id, components.c.record_id)
operations = entity("generation_operations", text("project_id"), text("purpose"),
                    Column("attempt_no", Integer, nullable=False), text("status", 32), text("model_id"),
                    text("provider_task_id", nullable=True), Column("active", Boolean, nullable=False),
                    Column("state", JSON, nullable=False),
                    constraints=(UniqueConstraint("project_id", "purpose", "attempt_no",
                                                  name="uq_operations_attempt"),))
Index("ix_operations_project_status", operations.c.project_id, operations.c.status, operations.c.operation_id)
Index("ix_operations_project_active", operations.c.project_id, operations.c.active, operations.c.operation_id)
ledger = entity("project_ledger", text("project_id"), Column("entry_index", Integer, nullable=False),
                Column("amount_micro_cny", BigInteger, nullable=False), timestamp("created_at"),
                text("model"), text("purpose"), Column("units", Numeric(20, 6), nullable=False),
                Column("mock", Boolean, nullable=False),
                constraints=(UniqueConstraint("project_id", "entry_index", name="uq_ledger_entry"),))

jobs = entity("jobs", text("project_id"), text("key", 150), text("status", 32), text("stage", 32),
              timestamp("created_at"), timestamp("updated_at"), timestamp("next_attempt_at"),
              text("lease_token", 64, nullable=True), text("lease_until", 40, nullable=True),
              Column("payload", JSON, nullable=False, default=dict),
              Column("episode_numbers", JSON, nullable=False, default=list),
              Column("cancel_requested", Boolean, nullable=False, default=False),
              Column("error", Text, nullable=False, default=""),
              Column("events", JSON, nullable=False, default=list),
              Column("output", JSON(none_as_null=True), nullable=True),
              constraints=(UniqueConstraint("project_id", "key", name="uq_jobs_request"),))
Index("ix_jobs_ready", jobs.c.status, jobs.c.next_attempt_at, jobs.c.id)
Index("ix_jobs_project", jobs.c.project_id, jobs.c.updated_at, jobs.c.job_id)
Index("ix_jobs_lease", jobs.c.status, jobs.c.lease_until, jobs.c.id)

media_files = entity("media_files", text("sha256", 64), Column("bytes", BigInteger, nullable=False),
                     text("mime", 128), Column("archive_pending", Boolean, nullable=False),
                     timestamp("created_at"), timestamp("next_attempt_at"),
                     text("lease_token", 64, nullable=True), text("lease_until", 40, nullable=True),
                     text("file", 200), text("object_key", 1024),
                     *location_columns(), Column("attempts", Integer, nullable=False, default=0))
Index("ix_media_pending", media_files.c.archive_pending, media_files.c.next_attempt_at, media_files.c.id)
Index("ix_media_lease", media_files.c.archive_pending, media_files.c.lease_until, media_files.c.id)
artifacts = entity("artifacts", text("project_id"), Column("project_revision", BigInteger, nullable=False),
                   Column("base_revision", BigInteger, nullable=True),
                   timestamp("created_at"), Column("payload", JSON, nullable=False),
                   constraints=(UniqueConstraint("project_id", "project_revision", name="uq_artifact_revision"),))
notes = entity("production_notes", text("project_id"), text("kind", 64), timestamp("created_at"),
               Column("content_text", Text, nullable=True),
               text("content_format", 16),
               text("content_id", nullable=True), text("content_index", nullable=True),
               Column("blob_id", String(200, collation="utf8mb4_bin").with_variant(String(200), "sqlite"),
                      ForeignKey("thinkreel_blobs.blob_id"), nullable=True),
               constraints=(content_constraint("notes", "content_text"),))
Index("ix_notes_project", notes.c.project_id, notes.c.created_at, notes.c.note_id)

outbox = entity("index_outbox", text("aggregate_type", 64), text("aggregate_id"),
                Column("aggregate_revision", BigInteger, nullable=False), text("operation", 16),
                Column("payload", JSON(none_as_null=True), nullable=True), text("status", 16),
                Column("attempts", Integer, nullable=False), timestamp("next_attempt_at"),
                text("lease_token", 64, nullable=True), text("lease_until", 40, nullable=True),
                text("last_error", 1024, nullable=True), timestamp("created_at"),
                text("completed_at", 40, nullable=True), constraints=(
                    UniqueConstraint("aggregate_type", "aggregate_id", "aggregate_revision",
                                     name="uq_outbox_revision"),
                    CheckConstraint("operation IN ('upsert', 'delete')", name="ck_outbox_operation"),
                    CheckConstraint("status IN ('pending', 'leased', 'completed', 'failed')",
                                    name="ck_outbox_status"),
                    CheckConstraint("payload IS NOT NULL OR operation = 'delete' OR status = 'completed'",
                                    name="ck_outbox_payload"),
                ))
Index("ix_outbox_ready", outbox.c.status, outbox.c.next_attempt_at, outbox.c.id)
Index("ix_outbox_lease", outbox.c.status, outbox.c.lease_until, outbox.c.id)

turns = entity("chat_turns", text("session_id"), Column("request", JSON, nullable=False),
               text("status", 32), timestamp("created_at"), Column("event_count", BigInteger, nullable=False),
               text("message_id", nullable=True), text("user_message_id", nullable=True),
               Column("stream_error", Text, nullable=True),
               constraints=(ForeignKeyConstraint(["session_id"], ["thinkreel_sessions.session_id"]),
                            UniqueConstraint("message_id", name="uq_turns_message"),
                            CheckConstraint("event_count >= 0", name="ck_turns_event_count")))
Index("ix_turns_session", turns.c.session_id, turns.c.turn_id)
Index("ix_turns_status", turns.c.status, turns.c.turn_id)
events = entity("chat_events", text("turn_id"), Column("event_index", BigInteger, nullable=False),
                text("type", 100), Column("event", JSON, nullable=False),
                constraints=(ForeignKeyConstraint(["turn_id"], ["thinkreel_chat_turns.turn_id"]),
                             UniqueConstraint("turn_id", "event_index", name="uq_events_sequence"),
                             CheckConstraint("event_index >= 0", name="ck_events_sequence")))
usage = entity("chat_usage", text("session_id"), text("model"),
               Column("reserved_cny", Numeric(20, 10), nullable=False), text("status", 32),
               timestamp("created_at"), Column("usage", JSON(none_as_null=True), nullable=True),
               constraints=(ForeignKeyConstraint(["session_id"], ["thinkreel_sessions.session_id"]),))
Index("ix_usage_session", usage.c.session_id, usage.c.usage_id)
configs = entity("model_configs", Column("models", JSON, nullable=False),
                 Column("endpoints", JSON, nullable=False, default=dict),
                 Column("default_models", JSON, nullable=False, default=dict),
                 Column("persistence", JSON(none_as_null=True), nullable=True))

ENTITIES = {
    "sessions": sessions, "messages": messages, "memories": memories, "projects": projects,
    "project_components": components, "generation_operations": operations, "project_ledger": ledger,
    "jobs": jobs, "media_files": media_files, "artifacts": artifacts, "production_notes": notes,
    "index_outbox": outbox,
    "chat_turns": turns, "chat_events": events, "chat_usage": usage, "model_configs": configs,
}

for table in metadata.tables.values():
    for col in table.c:
        if isinstance(col.type, JSON):
            table.append_constraint(CheckConstraint(
                f"{col.name} IS NULL OR json_valid({col.name})",
                name=f"ck_{table.name}_{col.name}_json").ddl_if(dialect="sqlite"))

# 同一结构模型提供表/字段说明；MySQL 写入 COMMENT，SQLite 生成 SQL 行注释。
# A shared schema model supplies table/field descriptions; MySQL uses COMMENT and SQLite emits SQL
# line comments.
TABLE_GROUPS = (
    ("01 原件登记", "先登记原件位置；消息/记忆外键依赖此表。", ("thinkreel_blobs",)),
    ("02 会话与长期记忆", "业务身份、消息序号、用户分页和短正文/原件引用。",
     ("thinkreel_sessions", "thinkreel_messages", "thinkreel_memories")),
    ("03 制作项目与付费恢复", "项目 CAS、独立组件、操作尝试与只追加账本必须组合事务写入。",
     ("thinkreel_projects", "thinkreel_project_components", "thinkreel_generation_operations", "thinkreel_project_ledger")),
    ("04 任务与媒体归档", "SQL 到期领取、租约与退避；媒体二进制不写入 SQL。",
     ("thinkreel_jobs", "thinkreel_media_files")),
    ("05 产物历史与制作笔记", "正文 envelope 可内联或引用原件，历史不包含重复的付费账本。",
     ("thinkreel_artifacts", "thinkreel_production_notes")),
    ("06 检索投影队列", "与实体同事务提交；后台投影到 OpenSearch，完成后释放正文。",
     ("thinkreel_index_outbox",)),
    ("07 聊天事件与配置", "回合、单事件、用量和模型配置分别建表；消息流映射合并到回合。",
     ("thinkreel_chat_turns", "thinkreel_chat_events", "thinkreel_chat_usage", "thinkreel_model_configs")),
)

TABLE_COMMENTS = {
    "thinkreel_blobs": "不可变原件登记；原件存磁盘或对象存储，此表仅存位置和校验信息",
    "thinkreel_sessions": "会话元数据与原子消息序号计数",
    "thinkreel_messages": "消息元数据；云端正文引用 OpenSearch，本地正文内联或引用 thinkreel_blobs",
    "thinkreel_memories": "用户长期记忆元数据；云端正文存 OpenSearch，本地正文存 SQLite/本地原件",
    "thinkreel_projects": "项目根设定与预算；组件、恢复状态、账本分别存表",
    "thinkreel_project_components": "项目候选/素材/集/镜头组件；独立修订，减少整项目重写",
    "thinkreel_generation_operations": "生成操作尝试与付费恢复状态；显式重试保留旧尝试",
    "thinkreel_project_ledger": "只追加费用账本；金额使用整数 micro-CNY",
    "thinkreel_jobs": "制作任务队列；请求唯一键、到期时间和 SQL 租约",
    "thinkreel_media_files": "媒体文件清单；本地工作副本、云归档位置和恢复校验信息",
    "thinkreel_artifacts": "项目各修订的初始快照或变更增量",
    "thinkreel_production_notes": "策划/评审/质检/发布笔记；正文按阈值分流",
    "thinkreel_index_outbox": "不可变检索投影队列；SQL 提交后异步处理",
    "thinkreel_chat_turns": "聊天请求与回合状态；message_id 唯一关联回答流",
    "thinkreel_chat_events": "逐条追加的聊天事件；回合与序号组合唯一",
    "thinkreel_chat_usage": "模型调用用量与保守预算预留",
    "thinkreel_model_configs": "模型目录及配置分区；不存明文凭证",
}

FIELD_COMMENTS = {
    "link_id": "会话项目关联唯一业务标识",
    "id": "数据库自增主键；仅用于内部行标识，不作为业务ID",
    "message_id": "消息唯一业务标识",
    "memory_id": "记忆唯一业务标识",
    "record_id": "组件记录唯一业务标识；区别于项目内 component_id",
    "operation_id": "生成操作唯一业务标识",
    "ledger_id": "账本记录唯一业务标识",
    "job_id": "任务唯一业务标识",
    "file_id": "媒体目录内相对文件名；历史恢复的唯一业务标识",
    "artifact_id": "产物唯一业务标识",
    "note_id": "制作笔记唯一业务标识",
    "outbox_id": "检索投影任务唯一业务标识",
    "revision": "非负修订号；CAS 更新使用旧修订校验",
    "user_id": "所属用户标识；用于租户过滤",
    "session_id": "来源或所属会话标识",
    "pinned": "会话是否置顶；列表中置顶会话优先展示",
    "name": "会话显示名称",
    "model_code": "会话所选模型代码",
    "project_id": "关联项目标识",
    "next_message_index": "下一条消息序号；会话行锁下原子分配，不扫描历史",
    "created_at": "创建时间；UTC ISO-8601，固定微秒精度",
    "updated_at": "最近更新时间；UTC ISO-8601，固定微秒精度",
    "provider": "原件存储提供方：local/oss/cos/tos",
    "object_key": "原存储位置的稳定对象键；不是临时签名 URL",
    "sha256": "文件或原件内容的 SHA256，用于完整性校验",
    "byte_size": "原件字节数",
    "bytes": "媒体文件字节数",
    "mime": "内容 MIME 类型",
    "schema_version": "原件序列化格式版本",
    "content_inline": "本地阈值内规范 JSON 正文；云端为空",
    "blob_id": "本地超限正文的原件登记 ID；引用 thinkreel_blobs",
    "content_id": "云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文",
    "content_index": "正文原 OpenSearch 索引名；读取不跟随当前前缀变更",
    "source_content_id": "项目原文的云端不可变正文 ID",
    "source_content_index": "项目原文的原 OpenSearch 索引名",
    "content_sha256": "规范 JSON 正文 SHA256；读取恢复后校验",
    "role": "消息角色，如 user/assistant/system/tool",
    "message_index": "会话内非负消息序号；与 session_id 组合唯一",
    "memory_type": "记忆类别，如 preference",
    "importance": "记忆重要度评分",
    "mode": "项目运行模式，如 mock/real",
    "budget_micro_cny": "项目预算；整数 micro-CNY，1000000=1元",
    "reserved_micro_cny": "项目累计预留金额；须等于账本合计且不超过预算",
    "selected_script": "已选候选剧本 ID；未选择可为空",
    "kind": "业务分类",
    "component_id": "组件业务标识；与 project_id/kind 组合唯一",
    "purpose": "操作用途键，如 text:摘要、asset:ID:槽位、shot:ID",
    "attempt_no": "该项目该用途的尝试编号；显式重试追加新尝试",
    "status": "当前状态",
    "model_id": "生成所用模型标识",
    "provider_task_id": "供应商任务 ID；恢复轮询使用，不依赖搜索索引",
    "active": "是否当前有效尝试；旧尝试保留审计",
    "state": "付费恢复 JSON：submitting/请求/任务等；文本结果使用 result_payload envelope，超限状态拒绝",
    "entry_index": "项目账本追加序号；与 project_id 组合唯一",
    "amount_micro_cny": "本笔预留金额；整数 micro-CNY，1000000=1元",
    "key": "任务幂等请求键；与 project_id 组合唯一",
    "stage": "制作执行阶段",
    "next_attempt_at": "最早可领取或重试时间；UTC ISO-8601",
    "lease_token": "领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖",
    "lease_until": "租约到期时间；过期后允许重新领取",
    "archive_pending": "是否仍待云归档；成功归档前保留磁盘副本",
    "project_revision": "该产物对应的项目修订号；与 project_id 组合唯一",
    "aggregate_type": "待索引实体集合，如 messages/memories/projects",
    "aggregate_id": "待索引实体 ID",
    "aggregate_revision": "业务修订号；索引外部版本为此值加1",
    "operation": "任务操作 upsert/delete；删除元数据后重试清理正文与投影",
    "attempts": "索引失败尝试次数；12次后进入 failed",
    "last_error": "最后错误的脱敏分类；不存凭证或完整异常参数",
    "completed_at": "索引完成时间；完成后 payload 清空",
    "turn_id": "聊天回合业务标识；session_id:request_id",
    "event_id": "事件唯一业务标识；turn_id:补零序号",
    "usage_id": "模型调用用量唯一业务标识",
    "config_id": "模型配置唯一业务标识；默认 active",
    "request": "可变聊天或动作请求 JSON",
    "event_count": "已持久化事件数量；追加事件时原子递增",
    "user_message_id": "该回合用户消息业务标识",
    "stream_error": "流执行错误文本",
    "event_index": "回合内非负事件序号；支持断点续读",
    "type": "事件类型，如 RUN_STARTED/TEXT_MESSAGE_CONTENT",
    "event": "单个协议事件 JSON；字段因事件类型变化",
    "reserved_cny": "本次调用保守预留金额（元）",
    "usage": "供应商返回的可变 token 用量 JSON",
    "models": "按模型代码映射的模型目录 JSON",
    "endpoints": "按连接代码映射的模型端点 JSON",
    "default_models": "按生成类别映射的默认模型 JSON",
    "persistence": "可选存储配置 JSON；凭证仅记录环境变量名",
    "model_overrides": "text/image/video/speech 模型覆盖映射",
    "resolution": "视频分辨率",
    "shot_seconds": "单镜头时长（秒）",
    "ratio": "画幅比例",
    "image_size": "图像尺寸配置",
    "voice_id": "配音音色标识",
    "native_audio": "是否使用视频原生音频",
    "delivery": "后期交付配置：字幕语言；历史空值使用中文字幕",
    "content_language": "项目创作语言：zh/en；历史项目默认 zh，会话空值跟随新项目设置",
    "voiceover": "是否使用后期配音",
    "model": "模型代码",
    "attachments": "消息附件列表 JSON",
    "failed": "消息是否生成失败",
    "title": "项目标题",
    "requirements": "制作要求文本",
    "style": "制作风格；最多1000字符",
    "source": "本地项目原文 TEXT；超过16 KiB引用原件，云端为空",
    "source_blob_id": "本地项目原文原件 ID",
    "episodes": "目标集数",
    "episode_seconds": "每集时长（秒）",
    "variants_per_asset": "每个素材的变体数量",
    "units": "本次生成计费数量",
    "mock": "是否模拟调用",
    "episode_numbers": "任务目标集序号列表 JSON",
    "cancel_requested": "是否请求取消任务",
    "error": "任务错误文本",
    "events": "任务执行进度事件列表 JSON",
    "output": "后处理产物元信息 JSON；完成前为空，不存媒体二进制",
    "file": "媒体目录内相对文件路径；与 file_id 同为最多200字符",
    "bucket": "原存储桶名称",
    "endpoint": "原对象存储端点",
    "region": "原对象存储区域",
    "prefix": "原对象键前缀",
    "access_key_env": "访问密钥环境变量名；不存密钥值",
    "secret_key_env": "私钥环境变量名；不存密钥值",
    "session_token_env": "临时凭证环境变量名；不存凭证值",
    "root": "本地原件原始根路径",
    "base_revision": "增量快照基于的项目修订；初始快照为空",
    "content_text": "本地内联笔记正文；规范 JSON 超过60 KiB外置，云端为空",
    "content_format": "笔记正文格式：text/json",
}

FIELD_OVERRIDES = {
    "thinkreel_sessions": {"session_id": "会话唯一业务标识；消息外键引用此字段"},
    "thinkreel_projects": {"project_id": "项目唯一业务标识"},
    "thinkreel_blobs": {"blob_id": "不可变原件唯一业务标识；正文外键引用此字段"},
    "thinkreel_artifacts": {"payload": "初始快照或变更增量 envelope：本地 inline/blob_id，云端 content_id/content_index"},
    "thinkreel_production_notes": {"kind": "笔记类型，如 strategy/quality/publishing"},
    "thinkreel_index_outbox": {
        "payload": "不可变索引投影 envelope；复用正文引用，完成后为SQL NULL",
        "status": "pending/leased/completed/failed",
    },
    "thinkreel_project_components": {
        "kind": "组件类型：candidate/asset/episode/shot",
        "payload": "单组件正文 envelope：本地 inline/blob_id，云端 content_id/content_index",
    },
    "thinkreel_jobs": {"status": "queued/running/succeeded/failed/cancelled",
                   "payload": "制作请求 JSON；内容随阶段变化"},
}

INDEX_COMMENTS = {
    "ix_sessions_user_updated": "按用户列会话，按更新时间和ID倒序分页",
    "ix_memories_user_created": "按用户列记忆，按创建时间和ID倒序分页",
    "ix_components_project": "按项目批量加载组件并支持ID排序",
    "ix_operations_project_status": "按项目和操作状态筛选恢复任务",
    "ix_operations_project_active": "按项目批量加载当前有效尝试",
    "ix_jobs_ready": "按状态和最早重试时间领取到期任务",
    "ix_jobs_project": "按项目查询任务与更新时间",
    "ix_jobs_lease": "按运行状态回收过期任务租约",
    "ix_media_pending": "领取待归档且到期的媒体文件",
    "ix_media_lease": "定位待归档媒体的过期租约",
    "ix_notes_project": "按项目与创建时间查询制作笔记",
    "ix_outbox_ready": "按待处理状态和重试时间有界领取索引任务",
    "ix_outbox_lease": "回收索引任务的过期租约",
    "ix_turns_session": "按会话查询回合",
    "ix_turns_status": "按状态查询未完成回合",
    "ix_usage_session": "按会话读取用量和预算记录",
}

session_projects = entity("session_projects", text("session_id"), text("project_id"),
                          timestamp("created_at"), constraints=(
    ForeignKeyConstraint(["session_id"], ["thinkreel_sessions.session_id"], ondelete="CASCADE"),
    ForeignKeyConstraint(["project_id"], ["thinkreel_projects.project_id"], ondelete="CASCADE"),
    UniqueConstraint("session_id", "project_id", name="uq_session_projects_pair"),
))
Index("ix_session_projects_session", session_projects.c.session_id, session_projects.c.created_at)
TABLE_COMMENTS["thinkreel_session_projects"] = "会话内历史项目关联；切换保留项目、素材与费用"
INDEX_COMMENTS["ix_session_projects_session"] = "按会话读取历史项目"
TABLE_GROUPS = [*TABLE_GROUPS, ("会话项目", "同一会话可保留并切回多个项目", ("thinkreel_session_projects",))]
ENTITIES["session_projects"] = session_projects

for table in metadata.tables.values():
    table.comment = TABLE_COMMENTS[table.name]
    for column in table.c:
        column.comment = FIELD_OVERRIDES.get(table.name, {}).get(column.name) or FIELD_COMMENTS[column.name]
    for index in table.indexes:
        index.info["description"] = INDEX_COMMENTS[index.name]
