-- 由 scripts/generate_schema.py 生成；结构与注释来自 schema.py，请勿直接编辑。
-- SQL 基线版本1.0.0，与应用版本独立；推荐通过 thinkreel-sql upgrade 执行。
-- 云端 SQL 存元数据/正文引用，OpenSearch 存正文；本地短正文留SQLite，超限原件存磁盘。
-- IF NOT EXISTS 保证重复创建不报已存在；结构一致性和执行记录由迁移工具校验。
-- thinkreel_schema_migrations 由迁移工具自动创建，不在业务基线中。

-- 目标 MySQL 8.0.16+；先选择目标库，手动建库见 create_database.sql。

-- ============================================================
-- 01 原件登记
-- 先登记原件位置；消息/记忆外键依赖此表。
-- ============================================================

-- thinkreel_blobs：不可变原件登记；原件存磁盘或对象存储，此表仅存位置和校验信息
CREATE TABLE IF NOT EXISTS thinkreel_blobs (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	blob_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '不可变原件唯一业务标识；正文外键引用此字段', 
	provider VARCHAR(16) COLLATE utf8mb4_bin NOT NULL COMMENT '原件存储提供方：local/oss/cos/tos', 
	bucket VARCHAR(255) COLLATE utf8mb4_bin NOT NULL COMMENT '原存储桶名称', 
	endpoint VARCHAR(1024) COLLATE utf8mb4_bin NOT NULL COMMENT '原对象存储端点', 
	region VARCHAR(100) COLLATE utf8mb4_bin NOT NULL COMMENT '原对象存储区域', 
	prefix VARCHAR(255) COLLATE utf8mb4_bin NOT NULL COMMENT '原对象键前缀', 
	access_key_env VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '访问密钥环境变量名；不存密钥值', 
	secret_key_env VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '私钥环境变量名；不存密钥值', 
	session_token_env VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '临时凭证环境变量名；不存凭证值', 
	root VARCHAR(1024) COLLATE utf8mb4_bin COMMENT '本地原件原始根路径', 
	object_key VARCHAR(1024) COLLATE utf8mb4_bin NOT NULL COMMENT '原存储位置的稳定对象键；不是临时签名 URL', 
	sha256 VARCHAR(64) COLLATE utf8mb4_bin NOT NULL COMMENT '文件或原件内容的 SHA256，用于完整性校验', 
	byte_size BIGINT NOT NULL COMMENT '原件字节数', 
	mime VARCHAR(128) COLLATE utf8mb4_bin NOT NULL COMMENT '内容 MIME 类型', 
	schema_version INTEGER NOT NULL COMMENT '原件序列化格式版本', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	PRIMARY KEY (id), 
	CONSTRAINT ck_blobs_size CHECK (byte_size >= 0), 
	CONSTRAINT uq_blobs_identity UNIQUE (blob_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='不可变原件登记；原件存磁盘或对象存储，此表仅存位置和校验信息';

-- ============================================================
-- 02 会话与长期记忆
-- 业务身份、消息序号、用户分页和短正文/原件引用。
-- ============================================================

-- thinkreel_sessions：会话元数据与原子消息序号计数
--   索引 ix_sessions_user_updated：按用户列会话，按更新时间和ID倒序分页
CREATE TABLE IF NOT EXISTS thinkreel_sessions (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	session_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '会话唯一业务标识；消息外键引用此字段', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	user_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '所属用户标识；用于租户过滤', 
	name VARCHAR(255) COLLATE utf8mb4_bin NOT NULL COMMENT '会话显示名称', 
	model_code VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '会话所选模型代码', 
	project_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '关联项目标识', 
	next_message_index BIGINT NOT NULL COMMENT '下一条消息序号；会话行锁下原子分配，不扫描历史', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	updated_at VARCHAR(40) NOT NULL COMMENT '最近更新时间；UTC ISO-8601，固定微秒精度', 
	model_overrides JSON NOT NULL COMMENT 'text/image/video/speech 模型覆盖映射', 
	resolution VARCHAR(40) COLLATE utf8mb4_bin COMMENT '视频分辨率', 
	shot_seconds INTEGER COMMENT '单镜头时长（秒）', 
	ratio VARCHAR(16) COLLATE utf8mb4_bin COMMENT '画幅比例', 
	image_size VARCHAR(40) COLLATE utf8mb4_bin COMMENT '图像尺寸配置', 
	voice_id VARCHAR(100) COLLATE utf8mb4_bin COMMENT '配音音色标识', 
	native_audio BOOL COMMENT '是否使用视频原生音频', 
	voiceover BOOL COMMENT '是否使用后期配音', 
	PRIMARY KEY (id), 
	CONSTRAINT ck_sessions_sequence CHECK (next_message_index >= 0), 
	CONSTRAINT uq_sessions_identity UNIQUE (session_id), 
	CONSTRAINT ck_sessions_revision CHECK (revision >= 0), 
	INDEX ix_sessions_user_updated (user_id, updated_at DESC, session_id DESC)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='会话元数据与原子消息序号计数';

-- thinkreel_messages：消息元数据；云端正文引用 OpenSearch，本地正文内联或引用 thinkreel_blobs
CREATE TABLE IF NOT EXISTS thinkreel_messages (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	message_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '消息唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	session_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '来源或所属会话标识', 
	`role` VARCHAR(32) COLLATE utf8mb4_bin NOT NULL COMMENT '消息角色，如 user/assistant/system/tool', 
	user_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '所属用户标识；用于租户过滤', 
	model VARCHAR(200) COLLATE utf8mb4_bin COMMENT '模型代码', 
	attachments JSON NOT NULL COMMENT '消息附件列表 JSON', 
	failed BOOL NOT NULL COMMENT '消息是否生成失败', 
	message_index BIGINT NOT NULL COMMENT '会话内非负消息序号；与 session_id 组合唯一', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	content_inline JSON COMMENT '本地阈值内规范 JSON 正文；云端为空', 
	blob_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '本地超限正文的原件登记 ID；引用 thinkreel_blobs', 
	content_sha256 VARCHAR(64) COLLATE utf8mb4_bin NOT NULL COMMENT '规范 JSON 正文 SHA256；读取恢复后校验', 
	content_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文', 
	content_index VARCHAR(200) COLLATE utf8mb4_bin COMMENT '正文原 OpenSearch 索引名；读取不跟随当前前缀变更', 
	PRIMARY KEY (id), 
	CONSTRAINT fk_messages_session FOREIGN KEY(session_id) REFERENCES thinkreel_sessions (session_id), 
	CONSTRAINT uq_messages_sequence UNIQUE (session_id, message_index), 
	CONSTRAINT ck_messages_sequence CHECK (message_index >= 0), 
	CONSTRAINT ck_messages_content CHECK ((content_inline IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)), 
	CONSTRAINT uq_messages_identity UNIQUE (message_id), 
	CONSTRAINT ck_messages_revision CHECK (revision >= 0), 
	FOREIGN KEY(blob_id) REFERENCES thinkreel_blobs (blob_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='消息元数据；云端正文引用 OpenSearch，本地正文内联或引用 thinkreel_blobs';

-- thinkreel_memories：用户长期记忆元数据；云端正文存 OpenSearch，本地正文存 SQLite/本地原件
--   索引 ix_memories_user_created：按用户列记忆，按创建时间和ID倒序分页
CREATE TABLE IF NOT EXISTS thinkreel_memories (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	memory_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '记忆唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	user_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '所属用户标识；用于租户过滤', 
	session_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '来源或所属会话标识', 
	memory_type VARCHAR(64) COLLATE utf8mb4_bin NOT NULL COMMENT '记忆类别，如 preference', 
	importance NUMERIC(8, 6) NOT NULL COMMENT '记忆重要度评分', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	updated_at VARCHAR(40) NOT NULL COMMENT '最近更新时间；UTC ISO-8601，固定微秒精度', 
	content_inline JSON COMMENT '本地阈值内规范 JSON 正文；云端为空', 
	blob_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '本地超限正文的原件登记 ID；引用 thinkreel_blobs', 
	content_sha256 VARCHAR(64) COLLATE utf8mb4_bin NOT NULL COMMENT '规范 JSON 正文 SHA256；读取恢复后校验', 
	content_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文', 
	content_index VARCHAR(200) COLLATE utf8mb4_bin COMMENT '正文原 OpenSearch 索引名；读取不跟随当前前缀变更', 
	PRIMARY KEY (id), 
	CONSTRAINT ck_memories_content CHECK ((content_inline IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_inline IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)), 
	CONSTRAINT uq_memories_identity UNIQUE (memory_id), 
	CONSTRAINT ck_memories_revision CHECK (revision >= 0), 
	FOREIGN KEY(blob_id) REFERENCES thinkreel_blobs (blob_id), 
	INDEX ix_memories_user_created (user_id, created_at DESC, memory_id DESC)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='用户长期记忆元数据；云端正文存 OpenSearch，本地正文存 SQLite/本地原件';

-- ============================================================
-- 03 制作项目与付费恢复
-- 项目 CAS、独立组件、操作尝试与只追加账本必须组合事务写入。
-- ============================================================

-- thinkreel_projects：项目根设定与预算；组件、恢复状态、账本分别存表
CREATE TABLE IF NOT EXISTS thinkreel_projects (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '项目唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	mode VARCHAR(16) COLLATE utf8mb4_bin NOT NULL COMMENT '项目运行模式，如 mock/real', 
	budget_micro_cny BIGINT NOT NULL COMMENT '项目预算；整数 micro-CNY，1000000=1元', 
	reserved_micro_cny BIGINT NOT NULL COMMENT '项目累计预留金额；须等于账本合计且不超过预算', 
	selected_script VARCHAR(200) COLLATE utf8mb4_bin COMMENT '已选候选剧本 ID；未选择可为空', 
	title VARCHAR(120) COLLATE utf8mb4_bin NOT NULL COMMENT '项目标题', 
	requirements TEXT NOT NULL COMMENT '制作要求文本', 
	style VARCHAR(1000) COLLATE utf8mb4_bin NOT NULL COMMENT '制作风格；最多1000字符', 
	source TEXT COMMENT '本地项目原文 TEXT；超过16 KiB引用原件，云端为空', 
	source_blob_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '本地项目原文原件 ID', 
	source_content_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '项目原文的云端不可变正文 ID', 
	source_content_index VARCHAR(200) COLLATE utf8mb4_bin COMMENT '项目原文的原 OpenSearch 索引名', 
	episodes INTEGER NOT NULL COMMENT '目标集数', 
	episode_seconds INTEGER NOT NULL COMMENT '每集时长（秒）', 
	shot_seconds INTEGER NOT NULL COMMENT '单镜头时长（秒）', 
	ratio VARCHAR(16) COLLATE utf8mb4_bin NOT NULL COMMENT '画幅比例', 
	resolution VARCHAR(40) COLLATE utf8mb4_bin NOT NULL COMMENT '视频分辨率', 
	image_size VARCHAR(40) COLLATE utf8mb4_bin COMMENT '图像尺寸配置', 
	variants_per_asset INTEGER NOT NULL COMMENT '每个素材的变体数量', 
	model_overrides JSON NOT NULL COMMENT 'text/image/video/speech 模型覆盖映射', 
	voiceover BOOL NOT NULL COMMENT '是否使用后期配音', 
	voice_id VARCHAR(100) COLLATE utf8mb4_bin COMMENT '配音音色标识', 
	native_audio BOOL NOT NULL COMMENT '是否使用视频原生音频', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	updated_at VARCHAR(40) NOT NULL COMMENT '最近更新时间；UTC ISO-8601，固定微秒精度', 
	PRIMARY KEY (id), 
	CONSTRAINT ck_projects_budget CHECK (reserved_micro_cny >= 0 AND budget_micro_cny >= reserved_micro_cny), 
	CONSTRAINT ck_projects_content CHECK ((source IS NOT NULL AND source_blob_id IS NULL AND source_content_id IS NULL AND source_content_index IS NULL) OR (source IS NULL AND source_blob_id IS NOT NULL AND source_content_id IS NULL AND source_content_index IS NULL) OR (source IS NULL AND source_blob_id IS NULL AND source_content_id IS NOT NULL AND source_content_index IS NOT NULL)), 
	CONSTRAINT uq_projects_identity UNIQUE (project_id), 
	CONSTRAINT ck_projects_revision CHECK (revision >= 0), 
	FOREIGN KEY(source_blob_id) REFERENCES thinkreel_blobs (blob_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='项目根设定与预算；组件、恢复状态、账本分别存表';

-- thinkreel_project_components：项目候选/素材/集/镜头组件；独立修订，减少整项目重写
--   索引 ix_components_project：按项目批量加载组件并支持ID排序
CREATE TABLE IF NOT EXISTS thinkreel_project_components (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	record_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '组件记录唯一业务标识；区别于项目内 component_id', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '关联项目标识', 
	kind VARCHAR(32) COLLATE utf8mb4_bin NOT NULL COMMENT '组件类型：candidate/asset/episode/shot', 
	component_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '组件业务标识；与 project_id/kind 组合唯一', 
	payload JSON NOT NULL COMMENT '单组件正文 envelope：本地 inline/blob_id，云端 content_id/content_index', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_components_identity UNIQUE (project_id, kind, component_id), 
	CONSTRAINT uq_project_components_identity UNIQUE (record_id), 
	CONSTRAINT ck_project_components_revision CHECK (revision >= 0), 
	INDEX ix_components_project (project_id, record_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='项目候选/素材/集/镜头组件；独立修订，减少整项目重写';

-- thinkreel_generation_operations：生成操作尝试与付费恢复状态；显式重试保留旧尝试
--   索引 ix_operations_project_active：按项目批量加载当前有效尝试
--   索引 ix_operations_project_status：按项目和操作状态筛选恢复任务
CREATE TABLE IF NOT EXISTS thinkreel_generation_operations (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	operation_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '生成操作唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '关联项目标识', 
	purpose VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '操作用途键，如 text:摘要、asset:ID:槽位、shot:ID', 
	attempt_no INTEGER NOT NULL COMMENT '该项目该用途的尝试编号；显式重试追加新尝试', 
	status VARCHAR(32) COLLATE utf8mb4_bin NOT NULL COMMENT '当前状态', 
	model_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '生成所用模型标识', 
	provider_task_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '供应商任务 ID；恢复轮询使用，不依赖搜索索引', 
	active BOOL NOT NULL COMMENT '是否当前有效尝试；旧尝试保留审计', 
	state JSON NOT NULL COMMENT '付费恢复 JSON：submitting/请求/任务等；文本结果使用 result_payload envelope，超限状态拒绝', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_operations_attempt UNIQUE (project_id, purpose, attempt_no), 
	CONSTRAINT uq_generation_operations_identity UNIQUE (operation_id), 
	CONSTRAINT ck_generation_operations_revision CHECK (revision >= 0), 
	INDEX ix_operations_project_active (project_id, active, operation_id), 
	INDEX ix_operations_project_status (project_id, status, operation_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='生成操作尝试与付费恢复状态；显式重试保留旧尝试';

-- thinkreel_project_ledger：只追加费用账本；金额使用整数 micro-CNY
CREATE TABLE IF NOT EXISTS thinkreel_project_ledger (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	ledger_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '账本记录唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '关联项目标识', 
	entry_index INTEGER NOT NULL COMMENT '项目账本追加序号；与 project_id 组合唯一', 
	amount_micro_cny BIGINT NOT NULL COMMENT '本笔预留金额；整数 micro-CNY，1000000=1元', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	model VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '模型代码', 
	purpose VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '操作用途键，如 text:摘要、asset:ID:槽位、shot:ID', 
	units NUMERIC(20, 6) NOT NULL COMMENT '本次生成计费数量', 
	mock BOOL NOT NULL COMMENT '是否模拟调用', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_ledger_entry UNIQUE (project_id, entry_index), 
	CONSTRAINT uq_project_ledger_identity UNIQUE (ledger_id), 
	CONSTRAINT ck_project_ledger_revision CHECK (revision >= 0)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='只追加费用账本；金额使用整数 micro-CNY';

-- ============================================================
-- 04 任务与媒体归档
-- SQL 到期领取、租约与退避；媒体二进制不写入 SQL。
-- ============================================================

-- thinkreel_jobs：制作任务队列；请求唯一键、到期时间和 SQL 租约
--   索引 ix_jobs_lease：按运行状态回收过期任务租约
--   索引 ix_jobs_project：按项目查询任务与更新时间
--   索引 ix_jobs_ready：按状态和最早重试时间领取到期任务
CREATE TABLE IF NOT EXISTS thinkreel_jobs (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	job_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '任务唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '关联项目标识', 
	`key` VARCHAR(150) COLLATE utf8mb4_bin NOT NULL COMMENT '任务幂等请求键；与 project_id 组合唯一', 
	status VARCHAR(32) COLLATE utf8mb4_bin NOT NULL COMMENT 'queued/running/succeeded/failed/cancelled', 
	stage VARCHAR(32) COLLATE utf8mb4_bin NOT NULL COMMENT '制作执行阶段', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	updated_at VARCHAR(40) NOT NULL COMMENT '最近更新时间；UTC ISO-8601，固定微秒精度', 
	next_attempt_at VARCHAR(40) NOT NULL COMMENT '最早可领取或重试时间；UTC ISO-8601', 
	lease_token VARCHAR(64) COLLATE utf8mb4_bin COMMENT '领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖', 
	lease_until VARCHAR(40) COLLATE utf8mb4_bin COMMENT '租约到期时间；过期后允许重新领取', 
	payload JSON NOT NULL COMMENT '制作请求 JSON；内容随阶段变化', 
	episode_numbers JSON NOT NULL COMMENT '任务目标集序号列表 JSON', 
	cancel_requested BOOL NOT NULL COMMENT '是否请求取消任务', 
	error TEXT NOT NULL COMMENT '任务错误文本', 
	events JSON NOT NULL COMMENT '任务执行进度事件列表 JSON', 
	output JSON COMMENT '后处理产物元信息 JSON；完成前为空，不存媒体二进制', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_jobs_request UNIQUE (project_id, `key`), 
	CONSTRAINT uq_jobs_identity UNIQUE (job_id), 
	CONSTRAINT ck_jobs_revision CHECK (revision >= 0), 
	INDEX ix_jobs_lease (status, lease_until, id), 
	INDEX ix_jobs_project (project_id, updated_at, job_id), 
	INDEX ix_jobs_ready (status, next_attempt_at, id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='制作任务队列；请求唯一键、到期时间和 SQL 租约';

-- thinkreel_media_files：媒体文件清单；本地工作副本、云归档位置和恢复校验信息
--   索引 ix_media_lease：定位待归档媒体的过期租约
--   索引 ix_media_pending：领取待归档且到期的媒体文件
CREATE TABLE IF NOT EXISTS thinkreel_media_files (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	file_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '媒体目录内相对文件名；历史恢复的唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	sha256 VARCHAR(64) COLLATE utf8mb4_bin NOT NULL COMMENT '文件或原件内容的 SHA256，用于完整性校验', 
	bytes BIGINT NOT NULL COMMENT '媒体文件字节数', 
	mime VARCHAR(128) COLLATE utf8mb4_bin NOT NULL COMMENT '内容 MIME 类型', 
	archive_pending BOOL NOT NULL COMMENT '是否仍待云归档；成功归档前保留磁盘副本', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	next_attempt_at VARCHAR(40) NOT NULL COMMENT '最早可领取或重试时间；UTC ISO-8601', 
	lease_token VARCHAR(64) COLLATE utf8mb4_bin COMMENT '领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖', 
	lease_until VARCHAR(40) COLLATE utf8mb4_bin COMMENT '租约到期时间；过期后允许重新领取', 
	file VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '媒体目录内相对文件路径；与 file_id 同为最多200字符', 
	object_key VARCHAR(1024) COLLATE utf8mb4_bin NOT NULL COMMENT '原存储位置的稳定对象键；不是临时签名 URL', 
	provider VARCHAR(16) COLLATE utf8mb4_bin NOT NULL COMMENT '原件存储提供方：local/oss/cos/tos', 
	bucket VARCHAR(255) COLLATE utf8mb4_bin NOT NULL COMMENT '原存储桶名称', 
	endpoint VARCHAR(1024) COLLATE utf8mb4_bin NOT NULL COMMENT '原对象存储端点', 
	region VARCHAR(100) COLLATE utf8mb4_bin NOT NULL COMMENT '原对象存储区域', 
	prefix VARCHAR(255) COLLATE utf8mb4_bin NOT NULL COMMENT '原对象键前缀', 
	access_key_env VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '访问密钥环境变量名；不存密钥值', 
	secret_key_env VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '私钥环境变量名；不存密钥值', 
	session_token_env VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '临时凭证环境变量名；不存凭证值', 
	attempts INTEGER NOT NULL COMMENT '索引失败尝试次数；12次后进入 failed', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_media_files_identity UNIQUE (file_id), 
	CONSTRAINT ck_media_files_revision CHECK (revision >= 0), 
	INDEX ix_media_lease (archive_pending, lease_until, id), 
	INDEX ix_media_pending (archive_pending, next_attempt_at, id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='媒体文件清单；本地工作副本、云归档位置和恢复校验信息';

-- ============================================================
-- 05 产物历史与制作笔记
-- 正文 envelope 可内联或引用原件，历史不包含重复的付费账本。
-- ============================================================

-- thinkreel_artifacts：项目各修订的初始快照或变更增量
CREATE TABLE IF NOT EXISTS thinkreel_artifacts (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	artifact_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '产物唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '关联项目标识', 
	project_revision BIGINT NOT NULL COMMENT '该产物对应的项目修订号；与 project_id 组合唯一', 
	base_revision BIGINT COMMENT '增量快照基于的项目修订；初始快照为空', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	payload JSON NOT NULL COMMENT '初始快照或变更增量 envelope：本地 inline/blob_id，云端 content_id/content_index', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_artifact_revision UNIQUE (project_id, project_revision), 
	CONSTRAINT uq_artifacts_identity UNIQUE (artifact_id), 
	CONSTRAINT ck_artifacts_revision CHECK (revision >= 0)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='项目各修订的初始快照或变更增量';

-- thinkreel_production_notes：策划/评审/质检/发布笔记；正文按阈值分流
--   索引 ix_notes_project：按项目与创建时间查询制作笔记
CREATE TABLE IF NOT EXISTS thinkreel_production_notes (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	note_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '制作笔记唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '关联项目标识', 
	kind VARCHAR(64) COLLATE utf8mb4_bin NOT NULL COMMENT '笔记类型，如 strategy/quality/publishing', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	content_text TEXT COMMENT '本地内联笔记正文；规范 JSON 超过60 KiB外置，云端为空', 
	content_format VARCHAR(16) COLLATE utf8mb4_bin NOT NULL COMMENT '笔记正文格式：text/json', 
	content_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '云端不可变正文 ID；每次写入独立创建，避免 CAS 冲突覆盖正文', 
	content_index VARCHAR(200) COLLATE utf8mb4_bin COMMENT '正文原 OpenSearch 索引名；读取不跟随当前前缀变更', 
	blob_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '本地超限正文的原件登记 ID；引用 thinkreel_blobs', 
	PRIMARY KEY (id), 
	CONSTRAINT ck_notes_content CHECK ((content_text IS NOT NULL AND blob_id IS NULL AND content_id IS NULL AND content_index IS NULL) OR (content_text IS NULL AND blob_id IS NOT NULL AND content_id IS NULL AND content_index IS NULL) OR (content_text IS NULL AND blob_id IS NULL AND content_id IS NOT NULL AND content_index IS NOT NULL)), 
	CONSTRAINT uq_production_notes_identity UNIQUE (note_id), 
	CONSTRAINT ck_production_notes_revision CHECK (revision >= 0), 
	FOREIGN KEY(blob_id) REFERENCES thinkreel_blobs (blob_id), 
	INDEX ix_notes_project (project_id, created_at, note_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='策划/评审/质检/发布笔记；正文按阈值分流';

-- ============================================================
-- 06 检索投影队列
-- 与实体同事务提交；后台投影到 OpenSearch，完成后释放正文。
-- ============================================================

-- thinkreel_index_outbox：不可变检索投影队列；SQL 提交后异步处理
--   索引 ix_outbox_lease：回收索引任务的过期租约
--   索引 ix_outbox_ready：按待处理状态和重试时间有界领取索引任务
CREATE TABLE IF NOT EXISTS thinkreel_index_outbox (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	outbox_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '检索投影任务唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	aggregate_type VARCHAR(64) COLLATE utf8mb4_bin NOT NULL COMMENT '待索引实体集合，如 messages/memories/projects', 
	aggregate_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '待索引实体 ID', 
	aggregate_revision BIGINT NOT NULL COMMENT '业务修订号；索引外部版本为此值加1', 
	operation VARCHAR(16) COLLATE utf8mb4_bin NOT NULL COMMENT '任务操作 upsert/delete；删除元数据后重试清理正文与投影', 
	payload JSON COMMENT '不可变索引投影 envelope；复用正文引用，完成后为SQL NULL', 
	status VARCHAR(16) COLLATE utf8mb4_bin NOT NULL COMMENT 'pending/leased/completed/failed', 
	attempts INTEGER NOT NULL COMMENT '索引失败尝试次数；12次后进入 failed', 
	next_attempt_at VARCHAR(40) NOT NULL COMMENT '最早可领取或重试时间；UTC ISO-8601', 
	lease_token VARCHAR(64) COLLATE utf8mb4_bin COMMENT '领取者随机令牌；确认/续租必须匹配，防止过期领取者覆盖', 
	lease_until VARCHAR(40) COLLATE utf8mb4_bin COMMENT '租约到期时间；过期后允许重新领取', 
	last_error VARCHAR(1024) COLLATE utf8mb4_bin COMMENT '最后错误的脱敏分类；不存凭证或完整异常参数', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	completed_at VARCHAR(40) COLLATE utf8mb4_bin COMMENT '索引完成时间；完成后 payload 清空', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_outbox_revision UNIQUE (aggregate_type, aggregate_id, aggregate_revision), 
	CONSTRAINT ck_outbox_operation CHECK (operation IN ('upsert', 'delete')), 
	CONSTRAINT ck_outbox_status CHECK (status IN ('pending', 'leased', 'completed', 'failed')), 
	CONSTRAINT ck_outbox_payload CHECK (payload IS NOT NULL OR operation = 'delete' OR status = 'completed'), 
	CONSTRAINT uq_index_outbox_identity UNIQUE (outbox_id), 
	CONSTRAINT ck_index_outbox_revision CHECK (revision >= 0), 
	INDEX ix_outbox_lease (status, lease_until, id), 
	INDEX ix_outbox_ready (status, next_attempt_at, id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='不可变检索投影队列；SQL 提交后异步处理';

-- ============================================================
-- 07 聊天事件与配置
-- 回合、单事件、用量和模型配置分别建表；消息流映射合并到回合。
-- ============================================================

-- thinkreel_chat_turns：聊天请求与回合状态；message_id 唯一关联回答流
--   索引 ix_turns_session：按会话查询回合
--   索引 ix_turns_status：按状态查询未完成回合
CREATE TABLE IF NOT EXISTS thinkreel_chat_turns (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	turn_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '聊天回合业务标识；session_id:request_id', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	session_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '来源或所属会话标识', 
	request JSON NOT NULL COMMENT '可变聊天或动作请求 JSON', 
	status VARCHAR(32) COLLATE utf8mb4_bin NOT NULL COMMENT '当前状态', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	event_count BIGINT NOT NULL COMMENT '已持久化事件数量；追加事件时原子递增', 
	message_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '消息唯一业务标识', 
	user_message_id VARCHAR(200) COLLATE utf8mb4_bin COMMENT '该回合用户消息业务标识', 
	stream_error TEXT COMMENT '流执行错误文本', 
	PRIMARY KEY (id), 
	FOREIGN KEY(session_id) REFERENCES thinkreel_sessions (session_id), 
	CONSTRAINT uq_turns_message UNIQUE (message_id), 
	CONSTRAINT ck_turns_event_count CHECK (event_count >= 0), 
	CONSTRAINT uq_chat_turns_identity UNIQUE (turn_id), 
	CONSTRAINT ck_chat_turns_revision CHECK (revision >= 0), 
	INDEX ix_turns_session (session_id, turn_id), 
	INDEX ix_turns_status (status, turn_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='聊天请求与回合状态；message_id 唯一关联回答流';

-- thinkreel_chat_events：逐条追加的聊天事件；回合与序号组合唯一
CREATE TABLE IF NOT EXISTS thinkreel_chat_events (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	event_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '事件唯一业务标识；turn_id:补零序号', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	turn_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '聊天回合业务标识；session_id:request_id', 
	event_index BIGINT NOT NULL COMMENT '回合内非负事件序号；支持断点续读', 
	type VARCHAR(100) COLLATE utf8mb4_bin NOT NULL COMMENT '事件类型，如 RUN_STARTED/TEXT_MESSAGE_CONTENT', 
	event JSON NOT NULL COMMENT '单个协议事件 JSON；字段因事件类型变化', 
	PRIMARY KEY (id), 
	FOREIGN KEY(turn_id) REFERENCES thinkreel_chat_turns (turn_id), 
	CONSTRAINT uq_events_sequence UNIQUE (turn_id, event_index), 
	CONSTRAINT ck_events_sequence CHECK (event_index >= 0), 
	CONSTRAINT uq_chat_events_identity UNIQUE (event_id), 
	CONSTRAINT ck_chat_events_revision CHECK (revision >= 0)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='逐条追加的聊天事件；回合与序号组合唯一';

-- thinkreel_chat_usage：模型调用用量与保守预算预留
--   索引 ix_usage_session：按会话读取用量和预算记录
CREATE TABLE IF NOT EXISTS thinkreel_chat_usage (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	usage_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '模型调用用量唯一业务标识', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	session_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '来源或所属会话标识', 
	model VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '模型代码', 
	reserved_cny NUMERIC(20, 10) NOT NULL COMMENT '本次调用保守预留金额（元）', 
	status VARCHAR(32) COLLATE utf8mb4_bin NOT NULL COMMENT '当前状态', 
	created_at VARCHAR(40) NOT NULL COMMENT '创建时间；UTC ISO-8601，固定微秒精度', 
	`usage` JSON COMMENT '供应商返回的可变 token 用量 JSON', 
	PRIMARY KEY (id), 
	FOREIGN KEY(session_id) REFERENCES thinkreel_sessions (session_id), 
	CONSTRAINT uq_chat_usage_identity UNIQUE (usage_id), 
	CONSTRAINT ck_chat_usage_revision CHECK (revision >= 0), 
	INDEX ix_usage_session (session_id, usage_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='模型调用用量与保守预算预留';

-- thinkreel_model_configs：模型目录及配置分区；不存明文凭证
CREATE TABLE IF NOT EXISTS thinkreel_model_configs (
	id BIGINT NOT NULL COMMENT '数据库自增主键；仅用于内部行标识，不作为业务ID' AUTO_INCREMENT, 
	config_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL COMMENT '模型配置唯一业务标识；默认 active', 
	revision BIGINT NOT NULL COMMENT '非负修订号；CAS 更新使用旧修订校验', 
	models JSON NOT NULL COMMENT '按模型代码映射的模型目录 JSON', 
	endpoints JSON NOT NULL COMMENT '按连接代码映射的模型端点 JSON', 
	default_models JSON NOT NULL COMMENT '按生成类别映射的默认模型 JSON', 
	persistence JSON COMMENT '可选存储配置 JSON；凭证仅记录环境变量名', 
	PRIMARY KEY (id), 
	CONSTRAINT uq_model_configs_identity UNIQUE (config_id), 
	CONSTRAINT ck_model_configs_revision CHECK (revision >= 0)
)ENGINE=InnoDB CHARSET=utf8mb4 COMMENT='模型目录及配置分区；不存明文凭证';
