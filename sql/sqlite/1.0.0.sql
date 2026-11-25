-- 由 scripts/generate_schema.py 生成；结构与注释来自 schema.py，请勿直接编辑。
-- SQL 基线版本1.0.0，与应用版本独立；推荐通过 thinkreel-sql upgrade 执行。
-- 云端 SQL 存元数据/正文引用，OpenSearch 存正文；本地短正文留SQLite，超限原件存磁盘。
-- IF NOT EXISTS 保证重复创建不报已存在；结构一致性和执行记录由迁移工具校验。
-- thinkreel_schema_migrations 由迁移工具自动创建，不在业务基线中。

-- SQLite 不支持表内普通 INDEX 或原生字段COMMENT；使用独立幂等索引和行注释。

-- ============================================================
-- 01 原件登记
-- 先登记原件位置；消息/记忆外键依赖此表。
-- ============================================================

-- thinkreel_blobs：不可变原件登记；原件存磁盘或对象存储，此表仅存位置和校验信息
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   blob_id：不可变原件唯一业务标识；正文外键引用此字段
--   provider：原件存储提供方：local/oss/cos/tos
--   bucket：原存储桶名称
--   endpoint：原对象存储端点
--   region：原对象存储区域
--   prefix：原对象键前缀
--   access_key_env：访问密钥环境变量名；不存密钥值
--   secret_key_env：私钥环境变量名；不存密钥值
--   session_token_env：临时凭证环境变量名；不存凭证值
--   root：本地原件原始根路径
--   object_key：原存储位置的稳定对象键；不是临时签名 URL
--   sha256：文件或原件内容的 SHA256，用于完整性校验
--   byte_size：原件字节数
--   mime：内容 MIME 类型
--   schema_version：原件序列化格式版本
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
CREATE TABLE IF NOT EXISTS thinkreel_blobs (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	blob_id VARCHAR(200) NOT NULL, 
	provider VARCHAR(16) NOT NULL, 
	bucket VARCHAR(255) NOT NULL, 
	endpoint VARCHAR(1024) NOT NULL, 
	region VARCHAR(100) NOT NULL, 
	prefix VARCHAR(255) NOT NULL, 
	access_key_env VARCHAR(200) NOT NULL, 
	secret_key_env VARCHAR(200) NOT NULL, 
	session_token_env VARCHAR(200) NOT NULL, 
	root VARCHAR(1024), 
	object_key VARCHAR(1024) NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	byte_size BIGINT NOT NULL, 
	mime VARCHAR(128) NOT NULL, 
	schema_version INTEGER NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	CONSTRAINT ck_blobs_size CHECK (byte_size >= 0), 
	CONSTRAINT uq_blobs_identity UNIQUE (blob_id)
);

-- ============================================================
-- 02 会话与长期记忆
-- 业务身份、消息序号、用户分页和短正文/原件引用。
-- ============================================================

-- thinkreel_sessions：会话元数据与原子消息序号计数
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   session_id：会话唯一业务标识；消息外键引用此字段
--   revision：非负修订号；CAS 更新使用旧修订校验
--   user_id：所属用户标识；用于租户过滤
--   name：会话显示名称
--   model_code：会话所选模型代码
--   project_id：关联项目标识
--   next_message_index：下一条消息序号；会话行锁下原子分配，不扫描历史
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   updated_at：最近更新时间；UTC ISO-8601，固定微秒精度
--   model_overrides：text/image/video/speech 模型覆盖映射
--   resolution：视频分辨率
--   shot_seconds：单镜头时长（秒）
--   ratio：画幅比例
--   image_size：图像尺寸配置
--   voice_id：配音音色标识
--   native_audio：是否使用视频原生音频
--   voiceover：是否使用后期配音
--   索引 ix_sessions_user_updated：按用户列会话，按更新时间和ID倒序分页
CREATE TABLE IF NOT EXISTS thinkreel_sessions (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	session_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	user_id VARCHAR(200) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	model_code VARCHAR(200) NOT NULL, 
	project_id VARCHAR(200), 
	next_message_index BIGINT NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	updated_at VARCHAR(40) NOT NULL, 
	model_overrides JSON NOT NULL, 
	resolution VARCHAR(40), 
	shot_seconds INTEGER, 
	ratio VARCHAR(16), 
	image_size VARCHAR(40), 
	voice_id VARCHAR(100), 
	native_audio BOOLEAN, 
	voiceover BOOLEAN, 
	CONSTRAINT ck_sessions_sequence CHECK (next_message_index >= 0), 
	CONSTRAINT uq_sessions_identity UNIQUE (session_id), 
	CONSTRAINT ck_sessions_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_sessions_model_overrides_json CHECK (model_overrides IS NULL OR json_valid(model_overrides))
);

CREATE INDEX IF NOT EXISTS ix_sessions_user_updated ON thinkreel_sessions (user_id, updated_at DESC, session_id DESC);

-- thinkreel_messages：消息元数据；云端正文引用 OpenSearch，本地正文内联或引用 thinkreel_blobs
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   message_id：消息唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   session_id：来源或所属会话标识
--   role：消息角色，如 user/assistant/system/tool
--   user_id：所属用户标识；用于租户过滤
--   model：模型代码
--   attachments：消息附件列表 JSON
--   failed：消息是否生成失败
--   message_index：会话内非负消息序号；与 session_id 组合唯一
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   content_inline：本地阈值内规范 JSON 正文；云端为空
--   blob_id：本地超限正文的原件登记 ID；引用 thinkreel_blobs
--   content_sha256：规范 JSON 正文 SHA256；读取恢复后校验
--   content_id：云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文
--   content_index：正文原 OpenSearch 索引名；读取不跟随当前前缀变更
CREATE TABLE IF NOT EXISTS thinkreel_messages (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	message_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	session_id VARCHAR(200) NOT NULL, 
	role VARCHAR(32) NOT NULL, 
	user_id VARCHAR(200) NOT NULL, 
	model VARCHAR(200), 
	attachments JSON NOT NULL, 
	failed BOOLEAN NOT NULL, 
	message_index BIGINT NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	content_inline JSON, 
	blob_id VARCHAR(200), 
	content_sha256 VARCHAR(64) NOT NULL, 
	content_id VARCHAR(200), 
	content_index VARCHAR(200), 
	CONSTRAINT fk_messages_session FOREIGN KEY(session_id) REFERENCES thinkreel_sessions (session_id), 
	CONSTRAINT uq_messages_sequence UNIQUE (session_id, message_index), 
	CONSTRAINT ck_messages_sequence CHECK (message_index >= 0), 
	CONSTRAINT ck_messages_content CHECK ((content_inline IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)), 
	CONSTRAINT uq_messages_identity UNIQUE (message_id), 
	CONSTRAINT ck_messages_revision CHECK (revision >= 0), 
	FOREIGN KEY(blob_id) REFERENCES thinkreel_blobs (blob_id), 
	CONSTRAINT ck_thinkreel_messages_attachments_json CHECK (attachments IS NULL OR json_valid(attachments)), 
	CONSTRAINT ck_thinkreel_messages_content_inline_json CHECK (content_inline IS NULL OR json_valid(content_inline))
);

-- thinkreel_memories：用户长期记忆元数据；云端正文存 OpenSearch，本地正文存 SQLite/本地原件
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   memory_id：记忆唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   user_id：所属用户标识；用于租户过滤
--   session_id：来源或所属会话标识
--   memory_type：记忆类别，如 preference
--   importance：记忆重要度评分
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   updated_at：最近更新时间；UTC ISO-8601，固定微秒精度
--   content_inline：本地阈值内规范 JSON 正文；云端为空
--   blob_id：本地超限正文的原件登记 ID；引用 thinkreel_blobs
--   content_sha256：规范 JSON 正文 SHA256；读取恢复后校验
--   content_id：云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文
--   content_index：正文原 OpenSearch 索引名；读取不跟随当前前缀变更
--   索引 ix_memories_user_created：按用户列记忆，按创建时间和ID倒序分页
CREATE TABLE IF NOT EXISTS thinkreel_memories (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	memory_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	user_id VARCHAR(200) NOT NULL, 
	session_id VARCHAR(200), 
	memory_type VARCHAR(64) NOT NULL, 
	importance NUMERIC(8, 6) NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	updated_at VARCHAR(40) NOT NULL, 
	content_inline JSON, 
	blob_id VARCHAR(200), 
	content_sha256 VARCHAR(64) NOT NULL, 
	content_id VARCHAR(200), 
	content_index VARCHAR(200), 
	CONSTRAINT ck_memories_content CHECK ((content_inline IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)), 
	CONSTRAINT uq_memories_identity UNIQUE (memory_id), 
	CONSTRAINT ck_memories_revision CHECK (revision >= 0), 
	FOREIGN KEY(blob_id) REFERENCES thinkreel_blobs (blob_id), 
	CONSTRAINT ck_thinkreel_memories_content_inline_json CHECK (content_inline IS NULL OR json_valid(content_inline))
);

CREATE INDEX IF NOT EXISTS ix_memories_user_created ON thinkreel_memories (user_id, created_at DESC, memory_id DESC);

-- ============================================================
-- 03 制作项目与付费恢复
-- 项目 CAS、独立组件、操作尝试与只追加账本必须组合事务写入。
-- ============================================================

-- thinkreel_projects：项目根设定与预算；组件、恢复状态、账本分别存表
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   project_id：项目唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   mode：项目运行模式，如 mock/real
--   budget_micro_cny：项目预算；整数 micro-CNY，1000000=1元
--   reserved_micro_cny：项目累计预留金额；须等于账本合计且不超过预算
--   selected_script：已选候选剧本 ID；未选择可为空
--   title：项目标题
--   requirements：制作要求文本
--   style：制作风格；最多1000字符
--   source：本地项目原文 TEXT；超过16 KiB引用原件，云端为空
--   source_blob_id：本地项目原文原件 ID
--   source_content_id：项目原文的云端不可变正文 ID
--   source_content_index：项目原文的原 OpenSearch 索引名
--   episodes：目标集数
--   episode_seconds：每集时长（秒）
--   shot_seconds：单镜头时长（秒）
--   ratio：画幅比例
--   resolution：视频分辨率
--   image_size：图像尺寸配置
--   variants_per_asset：每个素材的变体数量
--   model_overrides：text/image/video/speech 模型覆盖映射
--   voiceover：是否使用后期配音
--   voice_id：配音音色标识
--   native_audio：是否使用视频原生音频
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   updated_at：最近更新时间；UTC ISO-8601，固定微秒精度
CREATE TABLE IF NOT EXISTS thinkreel_projects (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	project_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	mode VARCHAR(16) NOT NULL, 
	budget_micro_cny BIGINT NOT NULL, 
	reserved_micro_cny BIGINT NOT NULL, 
	selected_script VARCHAR(200), 
	title VARCHAR(120) NOT NULL, 
	requirements TEXT NOT NULL, 
	style VARCHAR(1000) NOT NULL, 
	source TEXT, 
	source_blob_id VARCHAR(200), 
	source_content_id VARCHAR(200), 
	source_content_index VARCHAR(200), 
	episodes INTEGER NOT NULL, 
	episode_seconds INTEGER NOT NULL, 
	shot_seconds INTEGER NOT NULL, 
	ratio VARCHAR(16) NOT NULL, 
	resolution VARCHAR(40) NOT NULL, 
	image_size VARCHAR(40), 
	variants_per_asset INTEGER NOT NULL, 
	model_overrides JSON NOT NULL, 
	voiceover BOOLEAN NOT NULL, 
	voice_id VARCHAR(100), 
	native_audio BOOLEAN NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	updated_at VARCHAR(40) NOT NULL, 
	CONSTRAINT ck_projects_budget CHECK (reserved_micro_cny >= 0 AND budget_micro_cny >= reserved_micro_cny), 
	CONSTRAINT ck_projects_content CHECK ((source IS NOT NULL AND source_blob_id IS NULL AND source_content_id IS NULL AND source_content_index IS NULL) OR (source IS NULL AND source_blob_id IS NOT NULL AND source_content_id IS NULL AND source_content_index IS NULL) OR (source IS NULL AND source_blob_id IS NULL AND source_content_id IS NOT NULL AND source_content_index IS NOT NULL)), 
	CONSTRAINT uq_projects_identity UNIQUE (project_id), 
	CONSTRAINT ck_projects_revision CHECK (revision >= 0), 
	FOREIGN KEY(source_blob_id) REFERENCES thinkreel_blobs (blob_id), 
	CONSTRAINT ck_thinkreel_projects_model_overrides_json CHECK (model_overrides IS NULL OR json_valid(model_overrides))
);

-- thinkreel_project_components：项目候选/素材/集/镜头组件；独立修订，减少整项目重写
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   record_id：组件记录唯一业务标识；区别于项目内 component_id
--   revision：非负修订号；CAS 更新使用旧修订校验
--   project_id：关联项目标识
--   kind：组件类型：candidate/asset/episode/shot
--   component_id：组件业务标识；与 project_id/kind 组合唯一
--   payload：单组件正文 envelope：本地 inline/blob_id，云端 content_id/content_index
--   索引 ix_components_project：按项目批量加载组件并支持ID排序
CREATE TABLE IF NOT EXISTS thinkreel_project_components (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	record_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	project_id VARCHAR(200) NOT NULL, 
	kind VARCHAR(32) NOT NULL, 
	component_id VARCHAR(200) NOT NULL, 
	payload JSON NOT NULL, 
	CONSTRAINT uq_components_identity UNIQUE (project_id, kind, component_id), 
	CONSTRAINT uq_project_components_identity UNIQUE (record_id), 
	CONSTRAINT ck_project_components_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_project_components_payload_json CHECK (payload IS NULL OR json_valid(payload))
);

CREATE INDEX IF NOT EXISTS ix_components_project ON thinkreel_project_components (project_id, record_id);

-- thinkreel_generation_operations：生成操作尝试与付费恢复状态；显式重试保留旧尝试
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   operation_id：生成操作唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   project_id：关联项目标识
--   purpose：操作用途键，如 text:摘要、asset:ID:槽位、shot:ID
--   attempt_no：该项目该用途的尝试编号；显式重试追加新尝试
--   status：当前状态
--   model_id：生成所用模型标识
--   provider_task_id：供应商任务 ID；恢复轮询使用，不依赖搜索索引
--   active：是否当前有效尝试；旧尝试保留审计
--   state：付费恢复 JSON：submitting/请求/任务等；文本结果使用 result_payload envelope，超限状态拒绝
--   索引 ix_operations_project_active：按项目批量加载当前有效尝试
--   索引 ix_operations_project_status：按项目和操作状态筛选恢复任务
CREATE TABLE IF NOT EXISTS thinkreel_generation_operations (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	operation_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	project_id VARCHAR(200) NOT NULL, 
	purpose VARCHAR(200) NOT NULL, 
	attempt_no INTEGER NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	model_id VARCHAR(200) NOT NULL, 
	provider_task_id VARCHAR(200), 
	active BOOLEAN NOT NULL, 
	state JSON NOT NULL, 
	CONSTRAINT uq_operations_attempt UNIQUE (project_id, purpose, attempt_no), 
	CONSTRAINT uq_generation_operations_identity UNIQUE (operation_id), 
	CONSTRAINT ck_generation_operations_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_generation_operations_state_json CHECK (state IS NULL OR json_valid(state))
);

CREATE INDEX IF NOT EXISTS ix_operations_project_active ON thinkreel_generation_operations (project_id, active, operation_id);

CREATE INDEX IF NOT EXISTS ix_operations_project_status ON thinkreel_generation_operations (project_id, status, operation_id);

-- thinkreel_project_ledger：只追加费用账本；金额使用整数 micro-CNY
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   ledger_id：账本记录唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   project_id：关联项目标识
--   entry_index：项目账本追加序号；与 project_id 组合唯一
--   amount_micro_cny：本笔预留金额；整数 micro-CNY，1000000=1元
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   model：模型代码
--   purpose：操作用途键，如 text:摘要、asset:ID:槽位、shot:ID
--   units：本次生成计费数量
--   mock：是否模拟调用
CREATE TABLE IF NOT EXISTS thinkreel_project_ledger (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	ledger_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	project_id VARCHAR(200) NOT NULL, 
	entry_index INTEGER NOT NULL, 
	amount_micro_cny BIGINT NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	model VARCHAR(200) NOT NULL, 
	purpose VARCHAR(200) NOT NULL, 
	units NUMERIC(20, 6) NOT NULL, 
	mock BOOLEAN NOT NULL, 
	CONSTRAINT uq_ledger_entry UNIQUE (project_id, entry_index), 
	CONSTRAINT uq_project_ledger_identity UNIQUE (ledger_id), 
	CONSTRAINT ck_project_ledger_revision CHECK (revision >= 0)
);

-- ============================================================
-- 04 任务与媒体归档
-- SQL 到期领取、租约与退避；媒体二进制不写入 SQL。
-- ============================================================

-- thinkreel_jobs：制作任务队列；请求唯一键、到期时间和 SQL 租约
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   job_id：任务唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   project_id：关联项目标识
--   key：任务幂等请求键；与 project_id 组合唯一
--   status：queued/running/succeeded/failed/cancelled
--   stage：制作执行阶段
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   updated_at：最近更新时间；UTC ISO-8601，固定微秒精度
--   next_attempt_at：最早可领取或重试时间；UTC ISO-8601
--   lease_token：领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖
--   lease_until：租约到期时间；过期后允许重新领取
--   payload：制作请求 JSON；内容随阶段变化
--   episode_numbers：任务目标集序号列表 JSON
--   cancel_requested：是否请求取消任务
--   error：任务错误文本
--   events：任务执行进度事件列表 JSON
--   output：后处理产物元信息 JSON；完成前为空，不存媒体二进制
--   索引 ix_jobs_lease：按运行状态回收过期任务租约
--   索引 ix_jobs_project：按项目查询任务与更新时间
--   索引 ix_jobs_ready：按状态和最早重试时间领取到期任务
CREATE TABLE IF NOT EXISTS thinkreel_jobs (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	job_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	project_id VARCHAR(200) NOT NULL, 
	"key" VARCHAR(150) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	stage VARCHAR(32) NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	updated_at VARCHAR(40) NOT NULL, 
	next_attempt_at VARCHAR(40) NOT NULL, 
	lease_token VARCHAR(64), 
	lease_until VARCHAR(40), 
	payload JSON NOT NULL, 
	episode_numbers JSON NOT NULL, 
	cancel_requested BOOLEAN NOT NULL, 
	error TEXT NOT NULL, 
	events JSON NOT NULL, 
	output JSON, 
	CONSTRAINT uq_jobs_request UNIQUE (project_id, "key"), 
	CONSTRAINT uq_jobs_identity UNIQUE (job_id), 
	CONSTRAINT ck_jobs_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_jobs_payload_json CHECK (payload IS NULL OR json_valid(payload)), 
	CONSTRAINT ck_thinkreel_jobs_episode_numbers_json CHECK (episode_numbers IS NULL OR json_valid(episode_numbers)), 
	CONSTRAINT ck_thinkreel_jobs_events_json CHECK (events IS NULL OR json_valid(events)), 
	CONSTRAINT ck_thinkreel_jobs_output_json CHECK (output IS NULL OR json_valid(output))
);

CREATE INDEX IF NOT EXISTS ix_jobs_lease ON thinkreel_jobs (status, lease_until, id);

CREATE INDEX IF NOT EXISTS ix_jobs_project ON thinkreel_jobs (project_id, updated_at, job_id);

CREATE INDEX IF NOT EXISTS ix_jobs_ready ON thinkreel_jobs (status, next_attempt_at, id);

-- thinkreel_media_files：媒体文件清单；本地工作副本、云归档位置和恢复校验信息
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   file_id：媒体目录内相对文件名；历史恢复的唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   sha256：文件或原件内容的 SHA256，用于完整性校验
--   bytes：媒体文件字节数
--   mime：内容 MIME 类型
--   archive_pending：是否仍待云归档；成功归档前保留磁盘副本
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   next_attempt_at：最早可领取或重试时间；UTC ISO-8601
--   lease_token：领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖
--   lease_until：租约到期时间；过期后允许重新领取
--   file：媒体目录内相对文件路径；与 file_id 同为最多200字符
--   object_key：原存储位置的稳定对象键；不是临时签名 URL
--   provider：原件存储提供方：local/oss/cos/tos
--   bucket：原存储桶名称
--   endpoint：原对象存储端点
--   region：原对象存储区域
--   prefix：原对象键前缀
--   access_key_env：访问密钥环境变量名；不存密钥值
--   secret_key_env：私钥环境变量名；不存密钥值
--   session_token_env：临时凭证环境变量名；不存凭证值
--   attempts：索引失败尝试次数；12次后进入 failed
--   索引 ix_media_lease：定位待归档媒体的过期租约
--   索引 ix_media_pending：领取待归档且到期的媒体文件
CREATE TABLE IF NOT EXISTS thinkreel_media_files (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	file_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	bytes BIGINT NOT NULL, 
	mime VARCHAR(128) NOT NULL, 
	archive_pending BOOLEAN NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	next_attempt_at VARCHAR(40) NOT NULL, 
	lease_token VARCHAR(64), 
	lease_until VARCHAR(40), 
	file VARCHAR(200) NOT NULL, 
	object_key VARCHAR(1024) NOT NULL, 
	provider VARCHAR(16) NOT NULL, 
	bucket VARCHAR(255) NOT NULL, 
	endpoint VARCHAR(1024) NOT NULL, 
	region VARCHAR(100) NOT NULL, 
	prefix VARCHAR(255) NOT NULL, 
	access_key_env VARCHAR(200) NOT NULL, 
	secret_key_env VARCHAR(200) NOT NULL, 
	session_token_env VARCHAR(200) NOT NULL, 
	attempts INTEGER NOT NULL, 
	CONSTRAINT uq_media_files_identity UNIQUE (file_id), 
	CONSTRAINT ck_media_files_revision CHECK (revision >= 0)
);

CREATE INDEX IF NOT EXISTS ix_media_lease ON thinkreel_media_files (archive_pending, lease_until, id);

CREATE INDEX IF NOT EXISTS ix_media_pending ON thinkreel_media_files (archive_pending, next_attempt_at, id);

-- ============================================================
-- 05 产物历史与制作笔记
-- 正文 envelope 可内联或引用原件，历史不包含重复的付费账本。
-- ============================================================

-- thinkreel_artifacts：项目各修订的初始快照或变更增量
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   artifact_id：产物唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   project_id：关联项目标识
--   project_revision：该产物对应的项目修订号；与 project_id 组合唯一
--   base_revision：增量快照基于的项目修订；初始快照为空
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   payload：初始快照或变更增量 envelope：本地 inline/blob_id，云端 content_id/content_index
CREATE TABLE IF NOT EXISTS thinkreel_artifacts (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	artifact_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	project_id VARCHAR(200) NOT NULL, 
	project_revision BIGINT NOT NULL, 
	base_revision BIGINT, 
	created_at VARCHAR(40) NOT NULL, 
	payload JSON NOT NULL, 
	CONSTRAINT uq_artifact_revision UNIQUE (project_id, project_revision), 
	CONSTRAINT uq_artifacts_identity UNIQUE (artifact_id), 
	CONSTRAINT ck_artifacts_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_artifacts_payload_json CHECK (payload IS NULL OR json_valid(payload))
);

-- thinkreel_production_notes：策划/评审/质检/发布笔记；正文按阈值分流
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   note_id：制作笔记唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   project_id：关联项目标识
--   kind：笔记类型，如 strategy/quality/publishing
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   content_text：本地内联笔记正文；规范 JSON 超过60 KiB外置，云端为空
--   content_format：笔记正文格式：text/json
--   content_id：云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文
--   content_index：正文原 OpenSearch 索引名；读取不跟随当前前缀变更
--   blob_id：本地超限正文的原件登记 ID；引用 thinkreel_blobs
--   索引 ix_notes_project：按项目与创建时间查询制作笔记
CREATE TABLE IF NOT EXISTS thinkreel_production_notes (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	note_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	project_id VARCHAR(200) NOT NULL, 
	kind VARCHAR(64) NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	content_text TEXT, 
	content_format VARCHAR(16) NOT NULL, 
	content_id VARCHAR(200), 
	content_index VARCHAR(200), 
	blob_id VARCHAR(200), 
	CONSTRAINT ck_notes_content CHECK ((content_text IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_text IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_text IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)), 
	CONSTRAINT uq_production_notes_identity UNIQUE (note_id), 
	CONSTRAINT ck_production_notes_revision CHECK (revision >= 0), 
	FOREIGN KEY(blob_id) REFERENCES thinkreel_blobs (blob_id)
);

CREATE INDEX IF NOT EXISTS ix_notes_project ON thinkreel_production_notes (project_id, created_at, note_id);

-- ============================================================
-- 06 检索投影队列
-- 与实体同事务提交；后台投影到 OpenSearch，完成后释放正文。
-- ============================================================

-- thinkreel_index_outbox：不可变检索投影队列；SQL 提交后异步处理
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   outbox_id：检索投影任务唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   aggregate_type：待索引实体集合，如 messages/memories/projects
--   aggregate_id：待索引实体 ID
--   aggregate_revision：业务修订号；索引外部版本为此值加1
--   operation：任务操作 upsert/delete；删除元数据后重试清理正文与投影
--   payload：不可变索引投影 envelope；复用正文引用，完成后为SQL NULL
--   status：pending/leased/completed/failed
--   attempts：索引失败尝试次数；12次后进入 failed
--   next_attempt_at：最早可领取或重试时间；UTC ISO-8601
--   lease_token：领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖
--   lease_until：租约到期时间；过期后允许重新领取
--   last_error：最后错误的脱敏分类；不存凭证或完整异常参数
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   completed_at：索引完成时间；完成后 payload 清空
--   索引 ix_outbox_lease：回收索引任务的过期租约
--   索引 ix_outbox_ready：按待处理状态和重试时间有界领取索引任务
CREATE TABLE IF NOT EXISTS thinkreel_index_outbox (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	outbox_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	aggregate_type VARCHAR(64) NOT NULL, 
	aggregate_id VARCHAR(200) NOT NULL, 
	aggregate_revision BIGINT NOT NULL, 
	operation VARCHAR(16) NOT NULL, 
	payload JSON, 
	status VARCHAR(16) NOT NULL, 
	attempts INTEGER NOT NULL, 
	next_attempt_at VARCHAR(40) NOT NULL, 
	lease_token VARCHAR(64), 
	lease_until VARCHAR(40), 
	last_error VARCHAR(1024), 
	created_at VARCHAR(40) NOT NULL, 
	completed_at VARCHAR(40), 
	CONSTRAINT uq_outbox_revision UNIQUE (aggregate_type, aggregate_id, aggregate_revision), 
	CONSTRAINT ck_outbox_operation CHECK (operation IN ('upsert', 'delete')), 
	CONSTRAINT ck_outbox_status CHECK (status IN ('pending', 'leased', 'completed', 'failed')), 
	CONSTRAINT ck_outbox_payload CHECK (payload IS NOT NULL OR operation = 'delete' OR status = 'completed'), 
	CONSTRAINT uq_index_outbox_identity UNIQUE (outbox_id), 
	CONSTRAINT ck_index_outbox_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_index_outbox_payload_json CHECK (payload IS NULL OR json_valid(payload))
);

CREATE INDEX IF NOT EXISTS ix_outbox_lease ON thinkreel_index_outbox (status, lease_until, id);

CREATE INDEX IF NOT EXISTS ix_outbox_ready ON thinkreel_index_outbox (status, next_attempt_at, id);

-- ============================================================
-- 07 聊天事件与配置
-- 回合、单事件、用量和模型配置分别建表；消息流映射合并到回合。
-- ============================================================

-- thinkreel_chat_turns：聊天请求与回合状态；message_id 唯一关联回答流
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   turn_id：聊天回合业务标识；session_id:request_id
--   revision：非负修订号；CAS 更新使用旧修订校验
--   session_id：来源或所属会话标识
--   request：可变聊天或动作请求 JSON
--   status：当前状态
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   event_count：已持久化事件数量；追加事件时原子递增
--   message_id：消息唯一业务标识
--   user_message_id：该回合用户消息业务标识
--   stream_error：流执行错误文本
--   索引 ix_turns_session：按会话查询回合
--   索引 ix_turns_status：按状态查询未完成回合
CREATE TABLE IF NOT EXISTS thinkreel_chat_turns (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	turn_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	session_id VARCHAR(200) NOT NULL, 
	request JSON NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	event_count BIGINT NOT NULL, 
	message_id VARCHAR(200), 
	user_message_id VARCHAR(200), 
	stream_error TEXT, 
	FOREIGN KEY(session_id) REFERENCES thinkreel_sessions (session_id), 
	CONSTRAINT uq_turns_message UNIQUE (message_id), 
	CONSTRAINT ck_turns_event_count CHECK (event_count >= 0), 
	CONSTRAINT uq_chat_turns_identity UNIQUE (turn_id), 
	CONSTRAINT ck_chat_turns_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_chat_turns_request_json CHECK (request IS NULL OR json_valid(request))
);

CREATE INDEX IF NOT EXISTS ix_turns_session ON thinkreel_chat_turns (session_id, turn_id);

CREATE INDEX IF NOT EXISTS ix_turns_status ON thinkreel_chat_turns (status, turn_id);

-- thinkreel_chat_events：逐条追加的聊天事件；回合与序号组合唯一
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   event_id：事件唯一业务标识；turn_id:补零序号
--   revision：非负修订号；CAS 更新使用旧修订校验
--   turn_id：聊天回合业务标识；session_id:request_id
--   event_index：回合内非负事件序号；支持断点续读
--   type：事件类型，如 RUN_STARTED/TEXT_MESSAGE_CONTENT
--   event：单个协议事件 JSON；字段因事件类型变化
CREATE TABLE IF NOT EXISTS thinkreel_chat_events (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	event_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	turn_id VARCHAR(200) NOT NULL, 
	event_index BIGINT NOT NULL, 
	type VARCHAR(100) NOT NULL, 
	event JSON NOT NULL, 
	FOREIGN KEY(turn_id) REFERENCES thinkreel_chat_turns (turn_id), 
	CONSTRAINT uq_events_sequence UNIQUE (turn_id, event_index), 
	CONSTRAINT ck_events_sequence CHECK (event_index >= 0), 
	CONSTRAINT uq_chat_events_identity UNIQUE (event_id), 
	CONSTRAINT ck_chat_events_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_chat_events_event_json CHECK (event IS NULL OR json_valid(event))
);

-- thinkreel_chat_usage：模型调用用量与保守预算预留
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   usage_id：模型调用用量唯一业务标识
--   revision：非负修订号；CAS 更新使用旧修订校验
--   session_id：来源或所属会话标识
--   model：模型代码
--   reserved_cny：本次调用保守预留金额（元）
--   status：当前状态
--   created_at：创建时间；UTC ISO-8601，固定微秒精度
--   usage：供应商返回的可变 token 用量 JSON
--   索引 ix_usage_session：按会话读取用量和预算记录
CREATE TABLE IF NOT EXISTS thinkreel_chat_usage (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	usage_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	session_id VARCHAR(200) NOT NULL, 
	model VARCHAR(200) NOT NULL, 
	reserved_cny NUMERIC(20, 10) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	created_at VARCHAR(40) NOT NULL, 
	usage JSON, 
	FOREIGN KEY(session_id) REFERENCES thinkreel_sessions (session_id), 
	CONSTRAINT uq_chat_usage_identity UNIQUE (usage_id), 
	CONSTRAINT ck_chat_usage_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_chat_usage_usage_json CHECK (usage IS NULL OR json_valid(usage))
);

CREATE INDEX IF NOT EXISTS ix_usage_session ON thinkreel_chat_usage (session_id, usage_id);

-- thinkreel_model_configs：模型目录及配置分区；不存明文凭证
--   id：数据库自增主键；仅用于内部行标识，不作为业务ID
--   config_id：模型配置唯一业务标识；默认 active
--   revision：非负修订号；CAS 更新使用旧修订校验
--   models：按模型代码映射的模型目录 JSON
--   endpoints：按连接代码映射的模型端点 JSON
--   default_models：按生成类别映射的默认模型 JSON
--   persistence：可选存储配置 JSON；凭证仅记录环境变量名
CREATE TABLE IF NOT EXISTS thinkreel_model_configs (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
	config_id VARCHAR(200) NOT NULL, 
	revision BIGINT NOT NULL, 
	models JSON NOT NULL, 
	endpoints JSON NOT NULL, 
	default_models JSON NOT NULL, 
	persistence JSON, 
	CONSTRAINT uq_model_configs_identity UNIQUE (config_id), 
	CONSTRAINT ck_model_configs_revision CHECK (revision >= 0), 
	CONSTRAINT ck_thinkreel_model_configs_models_json CHECK (models IS NULL OR json_valid(models)), 
	CONSTRAINT ck_thinkreel_model_configs_endpoints_json CHECK (endpoints IS NULL OR json_valid(endpoints)), 
	CONSTRAINT ck_thinkreel_model_configs_default_models_json CHECK (default_models IS NULL OR json_valid(default_models)), 
	CONSTRAINT ck_thinkreel_model_configs_persistence_json CHECK (persistence IS NULL OR json_valid(persistence))
);
