# SQL 实际字段字典

由 `scripts/generate_schema.py` 根据 `app/persistence/database/schema.py` 生成；运行 `--check` 同时检查 SQL 与本字典。

所有业务表使用数据库自增 `id` 与唯一字符串业务标识；API 的 `id` 映射到业务标识。除不可变原件表外均使用 `revision` 做 CAS。未知集合或字段直接拒绝。

`thinkreel_documents` 已拆为聊天回合、事件、用量、模型配置四张表；消息流映射合并到回合的唯一 `message_id`。所有实体均已移除通用 `extra`。

固定属性使用普通列；目录路径和风格使用有界 VARCHAR，SHA256 保持 VARCHAR(64)。项目原文、制作要求、错误和本地笔记使用 TEXT。云端正文存 OpenSearch，SQL 仅存正文引用；JSON 用于模型映射、附件、请求、协议事件及恢复状态。

本地项目原文超过16 KiB外置，笔记规范 JSON 超过60 KiB外置，其他正文默认256 KiB外置。云端消息、记忆、原文、笔记、组件、产物和文本结果不受内联阈值影响，全部保存 OpenSearch。配置、请求、事件、附件列表不经过统一正文分流。默认值由数据库适配器写入，不是 SQL 服务端 DEFAULT；直接执行 INSERT 时需提供非空字段。

## 01 原件登记

先登记原件位置；消息/记忆外键依赖此表。

### thinkreel_blobs

不可变原件登记；原件存磁盘或对象存储，此表仅存位置和校验信息

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| blob_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 不可变原件唯一业务标识；正文外键引用此字段 |
| provider | VARCHAR(16) | VARCHAR(16) | 否 | — | 原件存储提供方：local/oss/cos/tos |
| bucket | VARCHAR(255) | VARCHAR(255) | 否 | — | 原存储桶名称 |
| endpoint | VARCHAR(1024) | VARCHAR(1024) | 否 | — | 原对象存储端点 |
| region | VARCHAR(100) | VARCHAR(100) | 否 | — | 原对象存储区域 |
| prefix | VARCHAR(255) | VARCHAR(255) | 否 | — | 原对象键前缀 |
| access_key_env | VARCHAR(200) | VARCHAR(200) | 否 | — | 访问密钥环境变量名；不存密钥值 |
| secret_key_env | VARCHAR(200) | VARCHAR(200) | 否 | — | 私钥环境变量名；不存密钥值 |
| session_token_env | VARCHAR(200) | VARCHAR(200) | 否 | — | 临时凭证环境变量名；不存凭证值 |
| root | VARCHAR(1024) | VARCHAR(1024) | 是 | NULL | 本地原件原始根路径 |
| object_key | VARCHAR(1024) | VARCHAR(1024) | 否 | — | 原存储位置的稳定对象键；不是临时签名 URL |
| sha256 | VARCHAR(64) | VARCHAR(64) | 否 | — | 文件或原件内容的 SHA256，用于完整性校验 |
| byte_size | BIGINT | BIGINT | 否 | — | 原件字节数 |
| mime | VARCHAR(128) | VARCHAR(128) | 否 | — | 内容 MIME 类型 |
| schema_version | INTEGER | INTEGER | 否 | — | 原件序列化格式版本 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |

约束与索引：

- CheckConstraint：`byte_size >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`blob_id`

## 02 会话与长期记忆

业务身份、消息序号、用户分页和短正文/原件引用。

### thinkreel_sessions

会话元数据与原子消息序号计数

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| session_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 会话唯一业务标识；消息外键引用此字段 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| user_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 所属用户标识；用于租户过滤 |
| name | VARCHAR(255) | VARCHAR(255) | 否 | — | 会话显示名称 |
| model_code | VARCHAR(200) | VARCHAR(200) | 否 | — | 会话所选模型代码 |
| project_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 关联项目标识 |
| next_message_index | BIGINT | BIGINT | 否 | — | 下一条消息序号；会话行锁下原子分配，不扫描历史 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| updated_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 最近更新时间；UTC ISO-8601，固定微秒精度 |
| model_overrides | JSON | JSON | 否 | `{}` | text/image/video/speech 模型覆盖映射 |
| resolution | VARCHAR(40) | VARCHAR(40) | 是 | NULL | 视频分辨率 |
| shot_seconds | INTEGER | INTEGER | 是 | NULL | 单镜头时长（秒） |
| ratio | VARCHAR(16) | VARCHAR(16) | 是 | NULL | 画幅比例 |
| image_size | VARCHAR(40) | VARCHAR(40) | 是 | NULL | 图像尺寸配置 |
| voice_id | VARCHAR(100) | VARCHAR(100) | 是 | NULL | 配音音色标识 |
| native_audio | BOOL | BOOLEAN | 是 | NULL | 是否使用视频原生音频 |
| voiceover | BOOL | BOOLEAN | 是 | NULL | 是否使用后期配音 |
| delivery | JSON | JSON | 是 | NULL | 后期交付配置：字幕语言；历史空值使用中文字幕 |
| pinned | BOOL | BOOLEAN | 否 | `False` | 会话是否置顶；列表中置顶会话优先展示 |
| content_language | VARCHAR(8) | VARCHAR(8) | 是 | NULL | 项目创作语言：zh/en；历史项目默认 zh，会话空值跟随新项目设置 |

约束与索引：

- CheckConstraint：`revision >= 0`
- CheckConstraint：`next_message_index >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`session_id`
- `ix_sessions_user_updated`（`thinkreel_sessions.user_id, thinkreel_sessions.updated_at DESC, thinkreel_sessions.session_id DESC`）：按用户列会话，按更新时间和ID倒序分页

### thinkreel_messages

消息元数据；云端正文引用 OpenSearch，本地正文内联或引用 thinkreel_blobs

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| message_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 消息唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| session_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 来源或所属会话标识 |
| role | VARCHAR(32) | VARCHAR(32) | 否 | — | 消息角色，如 user/assistant/system/tool |
| user_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 所属用户标识；用于租户过滤 |
| model | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 模型代码 |
| attachments | JSON | JSON | 否 | `[]` | 消息附件列表 JSON |
| failed | BOOL | BOOLEAN | 否 | `False` | 消息是否生成失败 |
| message_index | BIGINT | BIGINT | 否 | — | 会话内非负消息序号；与 session_id 组合唯一 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| content_inline | JSON | JSON | 是 | NULL | 本地阈值内规范 JSON 正文；云端为空 |
| blob_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 本地超限正文的原件登记 ID；引用 thinkreel_blobs |
| content_sha256 | VARCHAR(64) | VARCHAR(64) | 否 | — | 规范 JSON 正文 SHA256；读取恢复后校验 |
| content_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文 |
| content_index | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 正文原 OpenSearch 索引名；读取不跟随当前前缀变更 |

约束与索引：

- CheckConstraint：`(content_inline IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)`
- CheckConstraint：`revision >= 0`
- CheckConstraint：`message_index >= 0`
- ForeignKeyConstraint：`blob_id → thinkreel_blobs.blob_id`
- ForeignKeyConstraint：`session_id → thinkreel_sessions.session_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`message_id`
- UniqueConstraint：`session_id, message_index`

### thinkreel_memories

用户长期记忆元数据；云端正文存 OpenSearch，本地正文存 SQLite/本地原件

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| memory_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 记忆唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| user_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 所属用户标识；用于租户过滤 |
| session_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 来源或所属会话标识 |
| memory_type | VARCHAR(64) | VARCHAR(64) | 否 | — | 记忆类别，如 preference |
| importance | NUMERIC(8, 6) | NUMERIC(8, 6) | 否 | — | 记忆重要度评分 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| updated_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 最近更新时间；UTC ISO-8601，固定微秒精度 |
| content_inline | JSON | JSON | 是 | NULL | 本地阈值内规范 JSON 正文；云端为空 |
| blob_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 本地超限正文的原件登记 ID；引用 thinkreel_blobs |
| content_sha256 | VARCHAR(64) | VARCHAR(64) | 否 | — | 规范 JSON 正文 SHA256；读取恢复后校验 |
| content_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文 |
| content_index | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 正文原 OpenSearch 索引名；读取不跟随当前前缀变更 |

约束与索引：

- CheckConstraint：`(content_inline IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)`
- CheckConstraint：`revision >= 0`
- ForeignKeyConstraint：`blob_id → thinkreel_blobs.blob_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`memory_id`
- `ix_memories_user_created`（`thinkreel_memories.user_id, thinkreel_memories.created_at DESC, thinkreel_memories.memory_id DESC`）：按用户列记忆，按创建时间和ID倒序分页

## 03 制作项目与付费恢复

项目 CAS、独立组件、操作尝试与只追加账本必须组合事务写入。

### thinkreel_projects

项目根设定与预算；组件、恢复状态、账本分别存表

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 项目唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| mode | VARCHAR(16) | VARCHAR(16) | 否 | — | 项目运行模式，如 mock/real |
| budget_micro_cny | BIGINT | BIGINT | 否 | — | 历史兼容字段；整数 micro-CNY，1000000=1元；写入时自动扩至至少累计费用，不作为金额上限 |
| reserved_micro_cny | BIGINT | BIGINT | 否 | — | 项目累计费用预留与结算调整；须等于账本合计 |
| selected_script | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 已选候选剧本 ID；未选择可为空 |
| title | VARCHAR(120) | VARCHAR(120) | 否 | — | 项目标题 |
| requirements | TEXT | TEXT | 否 | — | 制作要求文本 |
| style | VARCHAR(1000) | VARCHAR(1000) | 否 | — | 制作风格；最多1000字符 |
| source | TEXT | TEXT | 是 | NULL | 本地项目原文 TEXT；超过16 KiB引用原件，云端为空 |
| source_blob_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 本地项目原文原件 ID |
| source_content_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 项目原文的云端不可变正文 ID |
| source_content_index | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 项目原文的原 OpenSearch 索引名 |
| episodes | INTEGER | INTEGER | 否 | — | 目标集数 |
| episode_seconds | INTEGER | INTEGER | 否 | — | 每集时长（秒） |
| shot_seconds | INTEGER | INTEGER | 否 | — | 单镜头时长（秒） |
| ratio | VARCHAR(16) | VARCHAR(16) | 否 | — | 画幅比例 |
| resolution | VARCHAR(40) | VARCHAR(40) | 否 | — | 视频分辨率 |
| image_size | VARCHAR(40) | VARCHAR(40) | 是 | NULL | 图像尺寸配置 |
| variants_per_asset | INTEGER | INTEGER | 否 | — | 每个素材的变体数量 |
| model_overrides | JSON | JSON | 否 | — | text/image/video/speech 模型覆盖映射 |
| voiceover | BOOL | BOOLEAN | 否 | — | 是否使用后期配音 |
| voice_id | VARCHAR(100) | VARCHAR(100) | 是 | NULL | 配音音色标识 |
| native_audio | BOOL | BOOLEAN | 否 | — | 是否使用视频原生音频 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| updated_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 最近更新时间；UTC ISO-8601，固定微秒精度 |
| delivery | JSON | JSON | 是 | NULL | 后期交付配置：字幕语言；历史空值使用中文字幕 |
| content_language | VARCHAR(8) | VARCHAR(8) | 否 | `'zh'` | 项目创作语言：zh/en；历史项目默认 zh，会话空值跟随新项目设置 |

约束与索引：

- CheckConstraint：`reserved_micro_cny >= 0 AND budget_micro_cny >= reserved_micro_cny`
- CheckConstraint：`(source IS NOT NULL AND source_blob_id IS NULL AND source_content_id IS NULL AND source_content_index IS NULL) OR (source IS NULL AND source_blob_id IS NOT NULL AND source_content_id IS NULL AND source_content_index IS NULL) OR (source IS NULL AND source_blob_id IS NULL AND source_content_id IS NOT NULL AND source_content_index IS NOT NULL)`
- CheckConstraint：`revision >= 0`
- ForeignKeyConstraint：`source_blob_id → thinkreel_blobs.blob_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`project_id`

### thinkreel_project_components

项目候选/素材/集/镜头组件；独立修订，减少整项目重写

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| record_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 组件记录唯一业务标识；区别于项目内 component_id |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 关联项目标识 |
| kind | VARCHAR(32) | VARCHAR(32) | 否 | — | 组件类型：candidate/asset/episode/shot |
| component_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 组件业务标识；与 project_id/kind 组合唯一 |
| payload | JSON | JSON | 否 | — | 单组件正文 envelope：本地 inline/blob_id，云端 content_id/content_index |

约束与索引：

- CheckConstraint：`revision >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`project_id, kind, component_id`
- UniqueConstraint：`record_id`
- `ix_components_project`（`thinkreel_project_components.project_id, thinkreel_project_components.record_id`）：按项目批量加载组件并支持ID排序

### thinkreel_generation_operations

生成操作尝试与付费恢复状态；显式重试保留旧尝试

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| operation_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 生成操作唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 关联项目标识 |
| purpose | VARCHAR(200) | VARCHAR(200) | 否 | — | 操作用途键，如 text:摘要、asset:ID:槽位、shot:ID |
| attempt_no | INTEGER | INTEGER | 否 | — | 该项目该用途的尝试编号；显式重试追加新尝试 |
| status | VARCHAR(32) | VARCHAR(32) | 否 | — | 当前状态 |
| model_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 生成所用模型标识 |
| provider_task_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 供应商任务 ID；恢复轮询使用，不依赖搜索索引 |
| active | BOOL | BOOLEAN | 否 | — | 是否当前有效尝试；旧尝试保留审计 |
| state | JSON | JSON | 否 | — | 付费恢复 JSON：submitting/请求/任务等；文本结果使用 result_payload envelope，超限状态拒绝 |

约束与索引：

- CheckConstraint：`revision >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`operation_id`
- UniqueConstraint：`project_id, purpose, attempt_no`
- `ix_operations_project_active`（`thinkreel_generation_operations.project_id, thinkreel_generation_operations.active, thinkreel_generation_operations.operation_id`）：按项目批量加载当前有效尝试
- `ix_operations_project_status`（`thinkreel_generation_operations.project_id, thinkreel_generation_operations.status, thinkreel_generation_operations.operation_id`）：按项目和操作状态筛选恢复任务

### thinkreel_project_ledger

只追加费用账本；金额使用整数 micro-CNY

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| ledger_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 账本记录唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 关联项目标识 |
| entry_index | INTEGER | INTEGER | 否 | — | 项目账本追加序号；与 project_id 组合唯一 |
| amount_micro_cny | BIGINT | BIGINT | 否 | — | 本笔预留金额；整数 micro-CNY，1000000=1元 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| model | VARCHAR(200) | VARCHAR(200) | 否 | — | 模型代码 |
| purpose | VARCHAR(200) | VARCHAR(200) | 否 | — | 操作用途键，如 text:摘要、asset:ID:槽位、shot:ID |
| units | NUMERIC(20, 6) | NUMERIC(20, 6) | 否 | — | 本次生成计费数量 |
| mock | BOOL | BOOLEAN | 否 | — | 是否模拟调用 |

约束与索引：

- CheckConstraint：`revision >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`project_id, entry_index`
- UniqueConstraint：`ledger_id`

## 04 任务与媒体归档

SQL 到期领取、租约与退避；媒体二进制不写入 SQL。

### thinkreel_jobs

制作任务队列；请求唯一键、到期时间和 SQL 租约

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| job_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 任务唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 关联项目标识 |
| key | VARCHAR(150) | VARCHAR(150) | 否 | — | 任务幂等请求键；与 project_id 组合唯一 |
| status | VARCHAR(32) | VARCHAR(32) | 否 | — | queued/running/succeeded/failed/cancelled |
| stage | VARCHAR(32) | VARCHAR(32) | 否 | — | 制作执行阶段 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| updated_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 最近更新时间；UTC ISO-8601，固定微秒精度 |
| next_attempt_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 最早可领取或重试时间；UTC ISO-8601 |
| lease_token | VARCHAR(64) | VARCHAR(64) | 是 | NULL | 领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖 |
| lease_until | VARCHAR(40) | VARCHAR(40) | 是 | NULL | 租约到期时间；过期后允许重新领取 |
| payload | JSON | JSON | 否 | `{}` | 制作请求 JSON；内容随阶段变化 |
| episode_numbers | JSON | JSON | 否 | `[]` | 任务目标集序号列表 JSON |
| cancel_requested | BOOL | BOOLEAN | 否 | `False` | 是否请求取消任务 |
| error | TEXT | TEXT | 否 | `''` | 任务错误文本 |
| events | JSON | JSON | 否 | `[]` | 任务执行进度事件列表 JSON |
| output | JSON | JSON | 是 | NULL | 后处理产物元信息 JSON；完成前为空，不存媒体二进制 |

约束与索引：

- CheckConstraint：`revision >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`job_id`
- UniqueConstraint：`project_id, key`
- `ix_jobs_lease`（`thinkreel_jobs.status, thinkreel_jobs.lease_until, thinkreel_jobs.id`）：按运行状态回收过期任务租约
- `ix_jobs_project`（`thinkreel_jobs.project_id, thinkreel_jobs.updated_at, thinkreel_jobs.job_id`）：按项目查询任务与更新时间
- `ix_jobs_ready`（`thinkreel_jobs.status, thinkreel_jobs.next_attempt_at, thinkreel_jobs.id`）：按状态和最早重试时间领取到期任务

### thinkreel_media_files

媒体文件清单；本地工作副本、云归档位置和恢复校验信息

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| file_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 媒体目录内相对文件名；历史恢复的唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| sha256 | VARCHAR(64) | VARCHAR(64) | 否 | — | 文件或原件内容的 SHA256，用于完整性校验 |
| bytes | BIGINT | BIGINT | 否 | — | 媒体文件字节数 |
| mime | VARCHAR(128) | VARCHAR(128) | 否 | — | 内容 MIME 类型 |
| archive_pending | BOOL | BOOLEAN | 否 | — | 是否仍待云归档；成功归档前保留磁盘副本 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| next_attempt_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 最早可领取或重试时间；UTC ISO-8601 |
| lease_token | VARCHAR(64) | VARCHAR(64) | 是 | NULL | 领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖 |
| lease_until | VARCHAR(40) | VARCHAR(40) | 是 | NULL | 租约到期时间；过期后允许重新领取 |
| file | VARCHAR(200) | VARCHAR(200) | 否 | — | 媒体目录内相对文件路径；与 file_id 同为最多200字符 |
| object_key | VARCHAR(1024) | VARCHAR(1024) | 否 | — | 原存储位置的稳定对象键；不是临时签名 URL |
| provider | VARCHAR(16) | VARCHAR(16) | 否 | — | 原件存储提供方：local/oss/cos/tos |
| bucket | VARCHAR(255) | VARCHAR(255) | 否 | — | 原存储桶名称 |
| endpoint | VARCHAR(1024) | VARCHAR(1024) | 否 | — | 原对象存储端点 |
| region | VARCHAR(100) | VARCHAR(100) | 否 | — | 原对象存储区域 |
| prefix | VARCHAR(255) | VARCHAR(255) | 否 | — | 原对象键前缀 |
| access_key_env | VARCHAR(200) | VARCHAR(200) | 否 | — | 访问密钥环境变量名；不存密钥值 |
| secret_key_env | VARCHAR(200) | VARCHAR(200) | 否 | — | 私钥环境变量名；不存密钥值 |
| session_token_env | VARCHAR(200) | VARCHAR(200) | 否 | — | 临时凭证环境变量名；不存凭证值 |
| attempts | INTEGER | INTEGER | 否 | `0` | 索引失败尝试次数；12次后进入 failed |

约束与索引：

- CheckConstraint：`revision >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`file_id`
- `ix_media_lease`（`thinkreel_media_files.archive_pending, thinkreel_media_files.lease_until, thinkreel_media_files.id`）：定位待归档媒体的过期租约
- `ix_media_pending`（`thinkreel_media_files.archive_pending, thinkreel_media_files.next_attempt_at, thinkreel_media_files.id`）：领取待归档且到期的媒体文件

## 05 产物历史与制作笔记

正文 envelope 可内联或引用原件，历史不包含重复的付费账本。

### thinkreel_artifacts

项目各修订的初始快照或变更增量

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| artifact_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 产物唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 关联项目标识 |
| project_revision | BIGINT | BIGINT | 否 | — | 该产物对应的项目修订号；与 project_id 组合唯一 |
| base_revision | BIGINT | BIGINT | 是 | NULL | 增量快照基于的项目修订；初始快照为空 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| payload | JSON | JSON | 否 | — | 初始快照或变更增量 envelope：本地 inline/blob_id，云端 content_id/content_index |

约束与索引：

- CheckConstraint：`revision >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`project_id, project_revision`
- UniqueConstraint：`artifact_id`

### thinkreel_production_notes

策划/评审/质检/发布笔记；正文按阈值分流

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| note_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 制作笔记唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 关联项目标识 |
| kind | VARCHAR(64) | VARCHAR(64) | 否 | — | 笔记类型，如 strategy/quality/publishing |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| content_text | TEXT | TEXT | 是 | NULL | 本地内联笔记正文；规范 JSON 超过60 KiB外置，云端为空 |
| content_format | VARCHAR(16) | VARCHAR(16) | 否 | — | 笔记正文格式：text/json |
| content_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文 |
| content_index | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 正文原 OpenSearch 索引名；读取不跟随当前前缀变更 |
| blob_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 本地超限正文的原件登记 ID；引用 thinkreel_blobs |

约束与索引：

- CheckConstraint：`(content_text IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_text IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_text IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)`
- CheckConstraint：`revision >= 0`
- ForeignKeyConstraint：`blob_id → thinkreel_blobs.blob_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`note_id`
- `ix_notes_project`（`thinkreel_production_notes.project_id, thinkreel_production_notes.created_at, thinkreel_production_notes.note_id`）：按项目与创建时间查询制作笔记

## 06 检索投影队列

与实体同事务提交；后台投影到 OpenSearch，完成后释放正文。

### thinkreel_index_outbox

不可变检索投影队列；SQL 提交后异步处理

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| outbox_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 检索投影任务唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| aggregate_type | VARCHAR(64) | VARCHAR(64) | 否 | — | 待索引实体集合，如 messages/memories/projects |
| aggregate_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 待索引实体 ID |
| aggregate_revision | BIGINT | BIGINT | 否 | — | 业务修订号；索引外部版本为此值加1 |
| operation | VARCHAR(16) | VARCHAR(16) | 否 | — | 任务操作 upsert/delete；删除元数据后重试清理正文与投影 |
| payload | JSON | JSON | 是 | NULL | 不可变索引投影 envelope；复用正文引用，完成后为SQL NULL |
| status | VARCHAR(16) | VARCHAR(16) | 否 | — | pending/leased/completed/failed |
| attempts | INTEGER | INTEGER | 否 | — | 索引失败尝试次数；12次后进入 failed |
| next_attempt_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 最早可领取或重试时间；UTC ISO-8601 |
| lease_token | VARCHAR(64) | VARCHAR(64) | 是 | NULL | 领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖 |
| lease_until | VARCHAR(40) | VARCHAR(40) | 是 | NULL | 租约到期时间；过期后允许重新领取 |
| last_error | VARCHAR(1024) | VARCHAR(1024) | 是 | NULL | 最后错误的脱敏分类；不存凭证或完整异常参数 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| completed_at | VARCHAR(40) | VARCHAR(40) | 是 | NULL | 索引完成时间；完成后 payload 清空 |

约束与索引：

- CheckConstraint：`revision >= 0`
- CheckConstraint：`operation IN ('upsert', 'delete')`
- CheckConstraint：`payload IS NOT NULL OR operation = 'delete' OR status = 'completed'`
- CheckConstraint：`status IN ('pending', 'leased', 'completed', 'failed')`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`outbox_id`
- UniqueConstraint：`aggregate_type, aggregate_id, aggregate_revision`
- `ix_outbox_lease`（`thinkreel_index_outbox.status, thinkreel_index_outbox.lease_until, thinkreel_index_outbox.id`）：回收索引任务的过期租约
- `ix_outbox_ready`（`thinkreel_index_outbox.status, thinkreel_index_outbox.next_attempt_at, thinkreel_index_outbox.id`）：按待处理状态和重试时间有界领取索引任务

## 07 聊天事件与配置

回合、单事件、用量和模型配置分别建表；消息流映射合并到回合。

### thinkreel_chat_turns

聊天请求与回合状态；message_id 唯一关联回答流

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| turn_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 聊天回合业务标识；session_id:request_id |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| session_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 来源或所属会话标识 |
| request | JSON | JSON | 否 | — | 可变聊天或动作请求 JSON |
| status | VARCHAR(32) | VARCHAR(32) | 否 | — | 当前状态 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| event_count | BIGINT | BIGINT | 否 | — | 已持久化事件数量；追加事件时原子递增 |
| message_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 消息唯一业务标识 |
| user_message_id | VARCHAR(200) | VARCHAR(200) | 是 | NULL | 该回合用户消息业务标识 |
| stream_error | TEXT | TEXT | 是 | NULL | 流执行错误文本 |

约束与索引：

- CheckConstraint：`revision >= 0`
- CheckConstraint：`event_count >= 0`
- ForeignKeyConstraint：`session_id → thinkreel_sessions.session_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`turn_id`
- UniqueConstraint：`message_id`
- `ix_turns_session`（`thinkreel_chat_turns.session_id, thinkreel_chat_turns.turn_id`）：按会话查询回合
- `ix_turns_status`（`thinkreel_chat_turns.status, thinkreel_chat_turns.turn_id`）：按状态查询未完成回合

### thinkreel_chat_events

逐条追加的聊天事件；回合与序号组合唯一

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| event_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 事件唯一业务标识；turn_id:补零序号 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| turn_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 聊天回合业务标识；session_id:request_id |
| event_index | BIGINT | BIGINT | 否 | — | 回合内非负事件序号；支持断点续读 |
| type | VARCHAR(100) | VARCHAR(100) | 否 | — | 事件类型，如 RUN_STARTED/TEXT_MESSAGE_CONTENT |
| event | JSON | JSON | 否 | — | 单个协议事件 JSON；字段因事件类型变化 |

约束与索引：

- CheckConstraint：`revision >= 0`
- CheckConstraint：`event_index >= 0`
- ForeignKeyConstraint：`turn_id → thinkreel_chat_turns.turn_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`event_id`
- UniqueConstraint：`turn_id, event_index`

### thinkreel_chat_usage

模型调用用量与保守预算预留

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| usage_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 模型调用用量唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| session_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 来源或所属会话标识 |
| model | VARCHAR(200) | VARCHAR(200) | 否 | — | 模型代码 |
| reserved_cny | NUMERIC(20, 10) | NUMERIC(20, 10) | 否 | — | 本次调用保守预留金额（元） |
| status | VARCHAR(32) | VARCHAR(32) | 否 | — | 当前状态 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |
| usage | JSON | JSON | 是 | NULL | 供应商返回的可变 token 用量 JSON |

约束与索引：

- CheckConstraint：`revision >= 0`
- ForeignKeyConstraint：`session_id → thinkreel_sessions.session_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`usage_id`
- `ix_usage_session`（`thinkreel_chat_usage.session_id, thinkreel_chat_usage.usage_id`）：按会话读取用量和预算记录

### thinkreel_model_configs

模型目录及配置分区；不存明文凭证

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| config_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 模型配置唯一业务标识；默认 active |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| models | JSON | JSON | 否 | — | 按模型代码映射的模型目录 JSON |
| endpoints | JSON | JSON | 否 | `{}` | 按连接代码映射的模型端点 JSON |
| default_models | JSON | JSON | 否 | `{}` | 按生成类别映射的默认模型 JSON |
| persistence | JSON | JSON | 是 | NULL | 可选存储配置 JSON；凭证仅记录环境变量名 |

约束与索引：

- CheckConstraint：`revision >= 0`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`config_id`

## 会话项目

同一会话可保留并切回多个项目

### thinkreel_session_projects

会话内历史项目关联；切换保留项目、素材与费用

| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |
| --- | --- | --- | --- | --- | --- |
| id | BIGINT | INTEGER | 否 | 自增 | 数据库自增主键；仅用于内部行标识，不作为业务ID |
| link_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 会话项目关联唯一业务标识 |
| revision | BIGINT | BIGINT | 否 | 0 | 非负修订号；CAS 更新使用旧修订校验 |
| session_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 来源或所属会话标识 |
| project_id | VARCHAR(200) | VARCHAR(200) | 否 | — | 关联项目标识 |
| created_at | VARCHAR(40) | VARCHAR(40) | 否 | — | 创建时间；UTC ISO-8601，固定微秒精度 |

约束与索引：

- CheckConstraint：`revision >= 0`
- ForeignKeyConstraint：`session_id → thinkreel_sessions.session_id`
- ForeignKeyConstraint：`project_id → thinkreel_projects.project_id`
- PrimaryKeyConstraint：`id`
- UniqueConstraint：`link_id`
- UniqueConstraint：`session_id, project_id`
- `ix_session_projects_session`（`thinkreel_session_projects.session_id, thinkreel_session_projects.created_at`）：按会话读取历史项目
