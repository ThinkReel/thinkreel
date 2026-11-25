# SQL 字段类型检查

按当前领域模型、请求限制、实际写入值和查询方式检查全部业务表。
字段明细见 [实际字段字典](database-fields.md)，定义来自 `app/persistence/database/schema.py`。

## 已修正

| 字段 | 原类型 | 当前类型 | 依据 |
| --- | --- | --- | --- |
| blobs.root | TEXT | VARCHAR(1024) | 本地绝对目录路径，属于有界位置元数据 |
| media_files.file | TEXT | VARCHAR(200) | 与唯一业务标识 file_id 保存同一个相对路径；两者长度一致 |
| projects.style | TEXT | VARCHAR(1000) | Brief 已限制最多1000字符，适合有界字符串 |
| production_notes.content_text | 曾采用 MySQL LONGTEXT | TEXT | 云端正文全部存 OpenSearch，只保存 ID/索引名；本地规范 JSON 超过60 KiB后外置 |

按元数据管理设计，云端 RDS、OpenSearch、对象存储必须同时配置。
消息、记忆、项目原文、组件、文本结果、产物、笔记正文先存 OpenSearch，再提交 RDS 引用；
删除先提交元数据删除，再清理正文。写入失败或 CAS 冲突只产生孤立正文，
检索命中回 SQL 校验，因此不会让未提交或已删除记录重新可见。

本地仍只依赖 SQLite/本地文件。验证包含180000字节中文笔记的本地外置恢复及云端正文读取，
无需 MySQL LONGTEXT。普通 SQL TEXT 保留给本地内联笔记、项目原文、制作要求和错误文本。

## 保留的类型与理由

| 字段类别 | 当前选择 | 判断 |
| --- | --- | --- |
| 自增主键 id | MySQL BIGINT / SQLite INTEGER | 两个后端分别满足原生自增语法，API 仍使用字符串业务标识 |
| SHA256 字段 | VARCHAR(64) | 按用户要求保持现有类型；能够完整保存64位十六进制摘要 |
| 业务标识和关联 ID | VARCHAR(200) | 支持 UUID、哈希和组合标识；关联列与目标列保持一致。部分入口接受自定义 ID，不统一缩为 CHAR(32) |
| 用户、模型代码、供应商任务 ID | VARCHAR | 变量长度标识；供应商任务编号不假定为 UUID |
| 状态、阶段、类别、格式 | VARCHAR(16/32/64/100) | 当前短字符串能容纳，使用 VARCHAR 便于两个后端共用契约及协议扩展 |
| 名称、标题、分辨率、音色 | VARCHAR | 名称和展示元数据有明确或保守长度边界；title/resolution/image_size/voice_id 与领域上限一致 |
| 原目录、对象键、端点、桶及凭证变量名 | VARCHAR | 元数据，不保存大正文或密钥值；root/endpoint/object_key 使用1024字符容量 |
| 项目 requirements | TEXT | 最大10000字符，即使每字符4字节也低于65535字节；避免占用过大的 VARCHAR 行容量 |
| 项目 source | TEXT + source_blob_id / source_content_id、source_content_index | 本地超过16 KiB外置；云端正文列为空，仅记录 OpenSearch 引用 |
| 云端正文关联 | VARCHAR(200) content_id、content_index | 独立正文版本 ID 与原索引名；前缀变更后仍按原位置读取 |
| 任务 error、回合 stream_error | TEXT | 错误消息可包含多行详情；没有与普通标识相同的小型固定长度契约 |
| outbox.last_error | VARCHAR(1024) | 实际仅写异常类名，现有容量足够；不承载完整异常文本 |
| 预算、累计预留、项目账本金额 | BIGINT micro-CNY | 按六位小数换算整数，避免金额使用 FLOAT；覆盖最高100000元项目预算 |
| 聊天 reserved_cny | DECIMAL(20,10) | 保留比项目金额更细的模型成本估算精度，数据库按十位小数保存 |
| 账本 units | DECIMAL(20,6) | 图像次数、视频秒数是整数；文本计费数量除以1000000、语音字符数除以1000，六位小数足够 |
| 记忆 importance | DECIMAL(8,6) | 评分使用定点小数；无金额语义，现有精度足够。服务未强制限定为0到1，不额外收紧范围 |
| 消息/事件序号、修订、字节数 | BIGINT | 支持累计计数、外部版本和文件大小，避免长期增长受到32位限制 |
| 集数、时长、变体数、尝试次数、账本序号 | INTEGER | 当前业务范围远小于32位上限，保持两后端一致；不为少量空间收益引入 MySQL 特有小整数 |
| 布尔值 | SQLAlchemy Boolean | SQLite BOOLEAN、MySQL BOOL/TINYINT(1) 的方言差异由适配器处理 |
| 创建、更新、重试、租约和完成时间 | VARCHAR(40) UTC ISO-8601 | 实际值统一UTC、固定微秒格式，用于排序、游标和租约比较。当前无 SQL 时间运算，保留既定跨后端契约；未来使用原生日期运算时再统一调整为日期时间类型 |
| 正文、请求、事件、模型映射、组件和恢复状态 | JSON | 实际内容为结构化对象/列表或可变协议载荷；固定字段已拆列，保留 JSON 的解析与有效性约束 |

`VARCHAR(n)` 的 n 表示字符数，MySQL TEXT 家族的容量按字节计算。
SQLite 不强制 VARCHAR/CHAR 的声明长度；业务校验与 MySQL 容量不能仅由 SQLite 验证替代。

## 验证与适用范围

通过 SQL 生成一致性、SQLite 迁移、项目/原件/笔记恢复和媒体归档验证。
MySQL SQL 已同步生成，本轮未在真实 MySQL 实例执行。
仍按新空库1.0.0基线维护，不自动改动既有数据库。

```bash
PYTHONPATH=. .venv/bin/python scripts/generate_schema.py --check
PYTHONPATH=. .venv/bin/python scripts/verify_sql_migrations.py
PYTHONPATH=. .venv/bin/python scripts/verify_persistence_refactor.py
PYTHONPATH=. .venv/bin/python scripts/verify_cloud_content.py
PYTHONPATH=. .venv/bin/python scripts/verify_media.py
```
