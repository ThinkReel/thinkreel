# 持久化性能优化与 SQL 结构重构

已按方案完成实现。用户明确“不用兼容旧数据”，因此采用新库 SQL 1.0.0 基线，
移除旧 2.x/local/bootstrap/queries 目录、原工程导入器和旧聊天事件转换。
不会自动删除或转换用户原数据库；请配置独立 DATA_DIR/database。
运行配置、表契约、调用链和示例见 [存储说明](storage.md)。

## 实施结果

| 改造 | 当前实现 | 收益 |
| --- | --- | --- |
| 统一 SQL 适配 | Storage 复用 SQLAlchemy DatabaseClient；schema.py 生成两种基线 | 一套事务/字段契约，减少方言与模型漂移 |
| 热点实体 | sessions/messages/memories 独立表、普通列索引、SQL 分页 | 读取量跟随当前页，不扫描所有用户或逐条取正文 |
| 文档表拆分 | chat_turns/chat_events/chat_usage/model_configs；回答流映射合并到回合 | 明确字段和关联，事件按回合序号分页，用量按会话索引查询 |
| 字段整理 | 移除所有 extra；项目设定、账本、媒体位置普通列；文本 TEXT | 未知字段明确拒绝，保留必要的可变 JSON；[完整字段字典](database-fields.md)随 SQL 生成 |
| 原子消息追加 | 会话锁/计数与消息唯一序号，同事务写正文/outbox | 不扫描长历史；并发追加和 ID 重试可控 |
| 项目拆分 | 根设定、候选/素材/集/镜头组件、generation_operations、追加 ledger | 不再每次修订重写完整项目与长原文 |
| 正文存储 | 云端全部存 OpenSearch；本地默认256 KiB，原文16 KiB，笔记60 KiB外置 | 云端 SQL 管理引用，本地无外部服务依赖 |
| 云端一致性 | 正文先写、元数据后写；元数据先删、正文后删 | SQL 失败只留孤立正文；独立正文 ID 保护 CAS 旧版本 |
| 事务职责 | ContentService/ProjectStorageService 负责规范、预算与拆分；Repository 组合事务 | 通用数据库层不承担业务类型与付费规则 |
| 异步投影与清理 | SQL outbox、版本 bulk、批量确认/释放、租约/退避/死信/重放 | 检索投影和删除清理可重试；不改业务 revision |
| 后台调度 | 生成、检索、归档独立循环；SQL 到期查询与租约 | 可选服务故障不阻塞 SQL 就绪或生成领取 |
| SQL 组织 | 一个 1.0.0 完整基线；唯一 init.json；示例放 examples/sql | 不再拆散初始索引、混淆 bootstrap 与升级 |
| 维护诊断 | outbox stats/replay/prune；只读 audit_blobs | 看见失败、最老任务、原件引用与容量 |

## 已验证的性能证据

以下是本地正文模式下隔离合成数据的数据库访问次数，不是云端延迟或吞吐结论。
此前同一验收逻辑已在 SQLite 和真实 **MySQL 8.0.46** 运行；
本次文档表拆分后复验 SQLite 与 SQLAlchemy SQLite，重新生成并核对 MySQL 方言 SQL，
尚未针对新字段结构复验真实 MySQL：

| 场景 | 改造前 SQLite 证据 | 当前 |
| --- | --- | --- |
| 100 条普通会话消息 | 102 SELECT，冷缓存可能另有100次搜索 GET | 2 SELECT；没有逐条搜索读取 |
| 100 用户/1000 记忆，取单用户10条 | 21 SELECT、1020份文档解码 | 1 SELECT，直接返回该用户10条 |
| 追加消息 | 读取消息历史求最大序号 | 单次会话计数与事务追加，验证20路并发唯一序号 |
| 可选检索不可用时本地提交 | 等待搜索调用/超时 | 本地提交只写 SQL/outbox；验证1000条积压启动可用；云端必需正文服务需在线 |
| 项目文本状态更新 | 完整项目正文反复保存 | 静态组件行保持不变，原文引用不变，账本追加 |
| 媒体领取 | 读取清单后 Python 过滤 | SQL 到期条件、索引、LIMIT25 |

未测 p50/p95、线上吞吐和总 SQL 字节，因此不承诺“p95 提升30%”或固定倍数加速。
本地外置内容需要额外原件查询和最多4路文件读取；云端正文每批最多200条 mget。
项目读取仍要组装组件、操作和账本；保存前需要读取旧状态比较差异。

## 保留的正确性边界

1. SQL 管理元数据及业务可见性；云端正文先写 OpenSearch，再提交 SQL 引用。
   删除先提交元数据删除，再用 outbox 清理正文和投影；失败仍不可见。
   本地短正文 inline，大正文先可靠写本地文件；云端必须同时配置 RDS/OpenSearch/对象存储。
2. 项目 revision CAS 原子保护预算、账本、组件与恢复状态；金额使用整数 micro-CNY。
3. 付费前同步持久化预留/submitting，供应商 task ID 落 SQL；
   最终状态保存失败只重试保存，不重新执行业务。显式重试保留旧 attempt。
4. outbox 保存每个修订的不可变投影/正文引用；bulk external_gte 使用 revision+1，
   旧任务不能覆盖新版。完成任务清空 payload，业务 revision 不变。
5. SQLite 显式读快照/BEGIN IMMEDIATE 写事务；MySQL 行锁与 SKIP LOCKED 领取。
6. 基线验证现有字段、主键、唯一约束、外键与索引；历史 checksum、断层、未知版本拒绝。
   MySQL DDL 隐式提交，半完成结构匹配后可重试；SQLite DDL 失败回滚。

## 验收入口

所有脚本使用隔离临时目录/随机测试数据库，不调用付费模型。

```bash
PYTHONPATH=. .venv/bin/python scripts/verify_persistence_refactor.py
PYTHONPATH=. .venv/bin/python scripts/verify_cloud_content.py
PYTHONPATH=. .venv/bin/python scripts/verify_sql_migrations.py

# 仅指定自己的本地 MySQL 8.0 测试实例；创建随机库并在结束时删除
THINKREEL_VERIFY_MYSQL_PORT=3306 PYTHONPATH=. .venv/bin/python scripts/verify_mysql_migrations.py

PYTHONPATH=. .venv/bin/python scripts/verify_backends.py
PYTHONPATH=. .venv/bin/python scripts/verify_runtime_fixes.py
PYTHONPATH=. .venv/bin/python scripts/verify_media.py
PYTHONPATH=. .venv/bin/python scripts/verify.py
PYTHONPATH=. .venv/bin/python scripts/generate_schema.py --check
```

覆盖租户隔离、分页游标、并发序号、同 ID 冲突、1000条 outbox、
乱序版本、部分 bulk 失败、过期 token、死信重放、正文哈希、长原文、SQL submitting、追加账本、
项目/产物事务回滚、Worker 提交回包丢失、最终保存失败、Pending/取消/停机锁、
媒体归档退避、缺失恢复、Range/HEAD、鉴权和重启。
云端验证额外覆盖正文写失败、SQL 失败、CAS 冲突旧正文保护、JSON null、
批量读取/哈希校验/前缀变更、元数据先删与清理失败重试、项目各类正文及对象媒体恢复。

## 运行限制与后续选择

- 当前读取先查 SQL，云端再批量读取 OpenSearch 正文。Redis 适配保留，未启用正文缓存。
- 检索与媒体为后台最终一致；真实 OpenSearch/OSS/COS/TOS 集群联调未完成，
  当前搜索版本与云存储协议使用替身验证；此前 MySQL 使用真实8.0实例，
  本次字段拆分尚未在真实 MySQL 上复验。
- 索引每轮100条/分组20条/5秒后续发送预算/60秒租约/12次死信。
  没有积压容量硬限制；完成记录显式保留清理，pending/failed 不自动丢弃。
- Repository/ProductionStore 提供内部消息、记忆、项目、产物、笔记删除，未新增 HTTP 删除路由。
  投影删除使用版本号，旧任务检查 SQL；搜索结果回 SQL 校验。旧正文与失败写入孤立正文不自动回收。
- OpenSearch 正文是云端必要数据源，需单独备份；SQL 无法重建丢失正文。
- 原件盘点只读，全量扫描；不自动 GC、不自动删除工作副本，不包含云桶孤立对象枚举。
  回收需考虑当前引用、历史、操作、outbox、并发写入及备份窗口。
- 仍按单进程工作室运行，检查点仍为 SQLite。数据库租约不是完整的多实例部署认证。
- 新库路径不包含旧数据转换、在线双写、旧版本回滚转换；配置参数入口与领域/API 行为保持延续。
