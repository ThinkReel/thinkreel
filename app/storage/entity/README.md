# 历史 ORM 兼容模型

本目录保留旧工程的会话、消息和记忆 ORM 定义，供已有导入工具或扩展使用。新运行链路以 `repository.py` 为持久化入口，SQL 元数据由 `database/` 与 `local_store.py` 实现，不将这些历史 ORM 实体当作领域对象。

制作领域实体位于 `app/domain/entities.py`；制作和会话命令分别位于 `app/domain/commands.py`、`chat_commands.py`。新增业务应使用这些类型和应用服务，避免混用历史表结构。
