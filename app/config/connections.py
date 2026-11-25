# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""原工程 RDS/Redis 字段；环境变量覆盖、URL 兼容与安全连接组装。

Original RDS/Redis fields, environment overrides, URL compatibility and safe connection
assembly.
"""
import os
from pathlib import Path

from pydantic import Field, PrivateAttr, model_validator
from sqlalchemy import URL
from sqlalchemy.engine import make_url

from app.domain import Schema
from app.config.env_placeholders import resolve_placeholder


def env_value(prefix, field, fallback):
    value = os.getenv(f"{prefix}_{field.upper()}")
    return fallback if value is None or value == "" else value


class ConnectionConfig(Schema):
    _bindings: dict[str, str] = PrivateAttr(default_factory=dict)

    @model_validator(mode="wrap")
    @classmethod
    def resolve_connections(cls, value, handler):
        if not isinstance(value, dict):
            return handler(value)
        bindings = {key: item for key, item in value.items()
                    if not key.endswith("_env") and isinstance(item, str) and "${" in item}
        url_env = value.get("url_env", cls.model_fields["url_env"].default)
        unused = {"host", "port", "username", "database", "db_psm", "psm", "tls", "db", "driver", "charset", "scheme"}
        if "user_env" in cls.model_fields:
            # OpenSearch 的 URL 不含凭证，认证仍使用独立用户名。
            # Keep credentials out of the OpenSearch URL; authenticate with a separate username.
            unused.discard("username")
        prepared = {}
        for key, item in value.items():
            if key in bindings and os.getenv(url_env) and key in unused:
                # 完整 URL 优先，忽略未使用的拆分占位值；连接池/超时仍按配置校验。
                # Prefer the full URL and ignore unused split placeholders; still validate pool and timeout
                # settings.
                prepared[key] = cls.model_fields[key].default
            else:
                prepared[key] = resolve_placeholder(item) if key in bindings else item
        model = handler(prepared)
        model._bindings = bindings
        return model

    def setting(self, field):
        # 显式占位绑定优先；无占位的旧配置仍按 RDS_*/REDIS_* 约定读取。
        # Prefer explicit placeholder bindings; legacy fields without placeholders follow RDS_*/REDIS_*
        # conventions.
        if field in self._bindings:
            return resolve_placeholder(self._bindings[field])
        return env_value(self.env_prefix, field, getattr(self, field))


def boolean(value):
    if isinstance(value, bool):
        return value
    if str(value).lower() not in {"true", "false", "1", "0"}:
        raise ValueError("TLS 必须为 true/false 或 1/0")
    return str(value).lower() in {"true", "1"}


def integer(value, name, low=1, high=None):
    try:
        result = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} 必须为整数") from None
    if result < low or (high is not None and result > high):
        raise ValueError(f"{name} 超出有效范围")
    return result


class DatabaseConfig(ConnectionConfig):
    url_env: str = "DATABASE_URL"
    env_prefix: str = "RDS"
    driver: str = "mysql+pymysql"
    host: str = ""
    port: int = Field(default=3306, ge=1, le=65535)
    username: str = ""
    password_env: str = "RDS_PASSWORD"
    database: str = ""
    db_psm: str = ""
    charset: str = "utf8mb4"
    pool_size: int = Field(default=20, ge=1)
    pool_recycle: int = Field(default=1800, ge=1)
    pool_timeout: int = Field(default=30, ge=1)
    connect_timeout: int = Field(default=30, ge=1)
    create_schema: bool = False

    def connection_url(self):
        if value := os.getenv(self.url_env):
            try:
                return make_url(value)
            except Exception:
                raise ValueError(f"{self.url_env} 必须为完整 SQLAlchemy 连接 URL") from None
        fields = {key: self.setting(key)
                  for key in ("driver", "host", "port", "username", "database", "db_psm", "charset")}
        if not fields["host"] and not fields["db_psm"]:
            raise ValueError(f"RDS 需要 {self.env_prefix}_HOST 或 {self.env_prefix}_DB_PSM")
        if not fields["username"] or not fields["database"]:
            raise ValueError(f"RDS 需要 {self.env_prefix}_USERNAME 和 {self.env_prefix}_DATABASE")
        # 当前使用同步 SQLAlchemy；原公网配置的 aiomysql 对应 PyMySQL。
        # Use synchronous SQLAlchemy; map aiomysql from the original public configuration to PyMySQL.
        driver = "mysql+pymysql" if fields["driver"] == "mysql+aiomysql" else fields["driver"]
        if driver != "mysql+pymysql":
            raise ValueError("拆分 RDS 配置仅支持 mysql+pymysql（兼容原 mysql+aiomysql）")
        query = {"charset": fields["charset"]}
        if fields["db_psm"]:
            query["db_psm"] = fields["db_psm"]
        return URL.create(driver, username=fields["username"], password=os.getenv(self.password_env, ""),
                          host=fields["host"] or None,
                          port=integer(fields["port"], "RDS port", high=65535) if fields["host"] else None,
                          database=fields["database"], query=query)

    def engine_options(self, url):
        if url.get_backend_name() != "mysql":
            return {}
        values = {key: integer(self.setting(key), f"RDS {key}")
                  for key in ("pool_size", "pool_recycle", "pool_timeout", "connect_timeout")}
        return dict(pool_size=values["pool_size"], pool_recycle=values["pool_recycle"],
                    pool_timeout=values["pool_timeout"], connect_args={"connect_timeout": values["connect_timeout"]})


class RedisConfig(ConnectionConfig):
    url_env: str = "REDIS_URL"
    env_prefix: str = "REDIS"
    host: str = ""
    port: int = Field(default=6379, ge=1, le=65535)
    username: str = ""
    password_env: str = "REDIS_PASSWORD"
    psm: str = ""
    db: int = Field(default=0, ge=0)
    tls: bool = False
    ttl: int = Field(default=300, ge=1, le=86400)
    socket_timeout: int = Field(default=30, ge=1)
    socket_connect_timeout: int = Field(default=10, ge=1)
    health_check_interval: int = Field(default=30, ge=1)
    max_connections: int = Field(default=100, ge=1)

    def connection_options(self):
        options = {key: integer(self.setting(key), f"Redis {key}")
                   for key in ("socket_timeout", "socket_connect_timeout", "health_check_interval", "max_connections")}
        url = os.getenv(self.url_env, "")
        if url:
            from urllib.parse import urlsplit, parse_qs
            parsed = urlsplit(url)
            if parsed.scheme not in {"redis", "rediss", "unix"}:
                raise ValueError(f"{self.url_env} 必须为完整 redis:// 或 rediss:// URL；域名请填 REDIS_HOST")
            if parsed.scheme != "unix" and not parsed.hostname and "redis_psm" not in parse_qs(parsed.query):
                raise ValueError(f"{self.url_env} 缺少 Redis 主机")
            return dict(url=url, **options)
        host = self.setting("host")
        psm = self.setting("psm")
        if not host and not psm:
            raise ValueError(f"Redis 需要 {self.env_prefix}_HOST 或 {self.env_prefix}_PSM")
        return dict(host=host, port=integer(self.setting("port"), "Redis port", high=65535),
                    username=self.setting("username") or None,
                    password=os.getenv(self.password_env) or None, psm=psm,
                    db=integer(self.setting("db"), "Redis db", low=0),
                    ssl=boolean(self.setting("tls")), **options)


def persistence_connections(document):
    """统一 persistence 内连接分组；旧顶层 rds/redis/opensearch 作为兼容回退。

    Group connections under persistence; legacy top-level rds/redis/opensearch fields remain
    fallbacks.
    """
    value = dict(document.get("persistence", {}))
    for original, current in (("rds", "database"), ("redis", "redis"), ("opensearch", "opensearch")):
        if original in document and current not in value and original not in value:
            value[current] = document[original]
    return value


def database_config(document, *, config_store=False, url_env=None):
    raw = persistence_connections(document)
    value = dict(raw.get("database", raw.get("rds", {})))
    if "database_url_env" in raw:
        value.setdefault("url_env", raw["database_url_env"])
    if config_store:
        store = document.get("config_store", {})
        configured_url = store.get("database_url_env", "CONFIG_DATABASE_URL")
        # 默认与会话/记忆复用原工程的一份 rds；显式旧配置仍兼容独立库。
        # Reuse the original RDS instance for sessions and memory by default; explicit legacy settings
        # still support a separate database.
        if "rds" in store or any(os.getenv(f"CONFIG_RDS_{key}") for key in ("HOST", "DB_PSM")):
            value = dict(store.get("rds", {}))
            value.setdefault("url_env", configured_url)
            value.setdefault("env_prefix", "CONFIG_RDS")
            value.setdefault("password_env", "CONFIG_RDS_PASSWORD")
        elif os.getenv(configured_url):
            value["url_env"] = configured_url
    if url_env:
        value["url_env"] = url_env
    return DatabaseConfig.model_validate(value)


def load_connection_document(path=None):
    """只读本地引导 YAML；SQL 命令不先加载数据库模型目录。

    Read only the local bootstrap YAML; SQL commands do not load the database model catalog first.
    """
    import sys
    from app.config.yaml_config_loader import YamlConfigLoader
    default = Path(__file__).resolve().parents[2] / "config/studio.yaml"
    if not default.exists():
        default = Path(sys.prefix) / "config/studio.yaml"
    path = Path(path or os.getenv("CONFIG", default)).resolve()
    return YamlConfigLoader(path.parent).load(path.name)
