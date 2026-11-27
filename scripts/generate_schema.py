# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""生成/核对两种方言的完整初始基线；模型与 SQL 不允许漂移。

Generate/check complete initial baselines for both dialects; schema models and SQL must not
drift.
"""
import argparse
from pathlib import Path

from sqlalchemy.dialects import mysql, sqlite
from sqlalchemy.dialects.mysql.base import MySQLDDLCompiler
from sqlalchemy.schema import CreateIndex, CreateTable

from app.persistence.database.schema import TABLE_GROUPS, metadata

ROOT = Path(__file__).resolve().parents[1]


class InlineIndexCompiler(MySQLDDLCompiler):
    """MySQL 初始索引随 CREATE TABLE 创建；后续迁移仍可使用 CREATE INDEX。

    MySQL initial indexes are created within CREATE TABLE; subsequent migrations can still use
    CREATE INDEX.
    """

    def create_table_constraints(self, table, _include_foreign_key_constraints=None, **kw):
        constraints = super().create_table_constraints(table, _include_foreign_key_constraints, **kw)
        indexes = []
        for index in sorted(table.indexes, key=lambda item: item.name):
            columns = ", ".join(self.sql_compiler.process(expression, include_table=False, literal_binds=True)
                                for expression in index.expressions)
            indexes.append(f"INDEX {self.preparer.format_index(index)} ({columns})")
        return ", \n\t".join([value for value in [constraints, *indexes] if value])


def render(dialect):
    # 已执行的基线不可改写；后续字段由独立版本增量提供。
    # Never rewrite executed baselines; add later fields through separate versioned increments.
    removed = []
    history = metadata.tables["thinkreel_session_projects"]
    groups = list(TABLE_GROUPS)
    metadata.remove(history)
    TABLE_GROUPS[:] = [group for group in TABLE_GROUPS if "thinkreel_session_projects" not in group[2]]
    for name in ("thinkreel_sessions", "thinkreel_projects"):
        table = metadata.tables[name]
        for field in (("delivery", "pinned", "content_language") if name == "thinkreel_sessions"
                      else ("delivery", "content_language")):
            column = table.c[field]
            checks = [c for c in table.constraints if c.name == f"ck_{name}_{field}_json"]
            removed.append((table, column, checks))
            table._columns.remove(column)
            for check in checks:
                table.constraints.remove(check)
    try:
        return render_baseline(dialect)
    finally:
        metadata._add_table(history.name, history.schema, history)
        TABLE_GROUPS[:] = groups
        for table, column, checks in removed:
            table._columns.add(column)
            table.constraints.update(checks)


def render_baseline(dialect):
    if dialect.name == "mysql":
        dialect = mysql.dialect()
        dialect.ddl_compiler = InlineIndexCompiler
    grouped = [name for _, _, names in TABLE_GROUPS for name in names]
    if len(grouped) != len(set(grouped)) or set(grouped) != set(metadata.tables):
        raise ValueError("SQL 分组必须恰好覆盖全部表")
    available = set()
    statements = [
        "-- 由 scripts/generate_schema.py 生成；结构与注释来自 schema.py，请勿直接编辑。\n"
        "-- SQL 基线版本1.0.0，与应用版本独立；推荐通过 thinkreel-sql upgrade 执行。\n"
        "-- 云端 SQL 存元数据/正文引用，OpenSearch 存正文；本地短正文留SQLite，超限原件存磁盘。\n"
        "-- IF NOT EXISTS 保证重复创建不报已存在；结构一致性和执行记录由迁移工具校验。\n"
        "-- thinkreel_schema_migrations 由迁移工具自动创建，不在业务基线中。\n"
    ]
    if dialect.name == "mysql":
        statements.append("-- 目标 MySQL 8.0.16+；先选择目标库，手动建库见 create_database.sql。\n")
    else:
        statements.append("-- SQLite 不支持表内普通 INDEX 或原生字段COMMENT；使用独立幂等索引和行注释。\n")
    for title, description, names in TABLE_GROUPS:
        statements.append(f"-- ============================================================\n"
                          f"-- {title}\n-- {description}\n"
                          "-- ============================================================\n")
        for name in names:
            table = metadata.tables[name]
            if any(foreign_key.column.table.name not in available for foreign_key in table.foreign_keys):
                raise ValueError(f"SQL 分组顺序未满足外键依赖：{name}")
            comments = [f"-- {table.name}：{table.comment}"]
            if dialect.name == "sqlite":
                comments.extend(f"--   {column.name}：{column.comment}" for column in table.c)
            for index in sorted(table.indexes, key=lambda item: item.name):
                comments.append(f"--   索引 {index.name}：{index.info['description']}")
            statements.append("\n".join(comments))
            statements.append(str(CreateTable(table, if_not_exists=True).compile(dialect=dialect)).strip() + ";\n")
            if dialect.name == "sqlite":
                for index in sorted(table.indexes, key=lambda item: item.name):
                    statements.append(str(CreateIndex(index, if_not_exists=True).compile(dialect=dialect)).strip() + ";\n")
            available.add(name)
    return "\n".join(statements)


def render_fields():
    lines = [
        "# SQL 实际字段字典",
        "",
        "由 `scripts/generate_schema.py` 根据 `app/persistence/database/schema.py` 生成；"
        "运行 `--check` 同时检查 SQL 与本字典。",
        "",
        "所有业务表使用数据库自增 `id` 与唯一字符串业务标识；API 的 `id` 映射到业务标识。"
        "除不可变原件表外均使用 `revision` 做 CAS。未知集合或字段直接拒绝。",
        "",
        "`thinkreel_documents` 已拆为聊天回合、事件、用量、模型配置四张表；"
        "消息流映射合并到回合的唯一 `message_id`。所有实体均已移除通用 `extra`。",
        "",
        "固定属性使用普通列；目录路径和风格使用有界 VARCHAR，SHA256 保持 VARCHAR(64)。"
        "项目原文、制作要求、错误和本地笔记使用 TEXT。"
        "云端正文存 OpenSearch，SQL 仅存正文引用；JSON 用于模型映射、附件、请求、协议事件及恢复状态。",
        "",
        "本地项目原文超过16 KiB外置，笔记规范 JSON 超过60 KiB外置，其他正文默认256 KiB外置。"
        "云端消息、记忆、原文、笔记、组件、产物和文本结果不受内联阈值影响，全部保存 OpenSearch。"
        "配置、请求、事件、附件列表不经过统一正文分流。"
        "默认值由数据库适配器写入，不是 SQL 服务端 DEFAULT；直接执行 INSERT 时需提供非空字段。",
        "",
    ]
    for title, description, names in TABLE_GROUPS:
        lines.extend([f"## {title}", "", description, ""])
        for name in names:
            table = metadata.tables[name]
            lines.extend([f"### {name}", "", table.comment, "",
                          "| 字段 | MySQL 类型 | SQLite 类型 | 可空 | 适配器默认 | 说明 |",
                          "| --- | --- | --- | --- | --- | --- |"])
            for column in table.c:
                default = "—"
                if column.name == "id":
                    default = "自增"
                elif column.name == "revision":
                    default = "0"
                elif column.default:
                    value = column.default.arg(None) if column.default.is_callable else column.default.arg
                    default = f"`{value!r}`"
                elif column.nullable:
                    default = "NULL"
                types = [str(column.type.compile(dialect=dialect)).split(" COLLATE")[0]
                         for dialect in (mysql.dialect(), sqlite.dialect())]
                lines.append(f"| {column.name} | {types[0]} | {types[1]} | "
                             f"{'是' if column.nullable else '否'} | {default} | {column.comment} |")
            lines.extend(["", "约束与索引：", ""])
            for constraint in sorted(table.constraints, key=lambda item: (type(item).__name__, item.name or "")):
                if getattr(constraint, "_ddl_if", None):
                    continue
                if hasattr(constraint, "sqltext"):
                    detail = str(constraint.sqltext)
                elif hasattr(constraint, "elements"):
                    detail = ", ".join(f"{item.parent.name} → {item.target_fullname}"
                                       for item in constraint.elements)
                else:
                    detail = ", ".join(column.name for column in constraint.columns)
                lines.append(f"- {type(constraint).__name__}：`{detail}`")
            for index in sorted(table.indexes, key=lambda item: item.name):
                expressions = ", ".join(str(item) for item in index.expressions)
                lines.append(f"- `{index.name}`（`{expressions}`）：{index.info['description']}")
            lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, dialect in (("mysql", mysql.dialect()), ("sqlite", sqlite.dialect())):
        path = ROOT / "sql" / name / "1.0.0.sql"
        content = render(dialect)
        if args.check:
            if not path.exists() or path.read_text() != content:
                raise SystemExit(f"SQL schema drift: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        print(f"Schema {'checked' if args.check else 'generated'}: {path.relative_to(ROOT)}")
    path = ROOT / "docs" / "database-fields.md"
    content = render_fields()
    if args.check:
        if not path.exists() or path.read_text() != content:
            raise SystemExit(f"Field dictionary drift: {path}")
    else:
        path.write_text(content)
    print(f"Fields {'checked' if args.check else 'generated'}: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
