# 依赖与版本兼容

版本核对日期：2026-11-21。Python 支持范围为 `>=3.12,<3.14`。
`pyproject.toml` 声明直接依赖和兼容范围，`uv.lock` 固定完整解析结果；
`requirements.lock` 与 `requirements-extras.lock` 由同一锁文件导出。

## Agent 核心组合

| 包 | 本次选择 | 用途与约束 |
| --- | --- | --- |
| deepagents | 0.7.41 | Agent 工厂、技能、子代理、文件系统与沙箱协议 |
| langchain | 1.5.2 | Agent 中间件；要求 LangGraph `>=1.2.12,<1.3` |
| langchain-core | 1.8.4 | 消息、工具、模型与 Runnable；OpenAI 适配器要求 `>=1.8.4` |
| langchain-openai | 1.8.5 | OpenAI 兼容聊天模型 |
| langchain-deepseek | 1.2.1 | DeepSeek 模型适配 |
| langgraph | 1.2.24 | 执行图；满足 DeepAgents 的 `>=1.2.24,<2` |
| langgraph-prebuilt | 1.1.3 | 工具运行上下文 ToolRuntime；LangGraph 要求 `<1.2` |
| langgraph-checkpoint | 4.3.2 | 内存检查点与通用持久化协议 |
| langgraph-checkpoint-sqlite | 3.1.3 | 同步/异步 SQLite 检查点；要求 checkpoint `>=4.3.1,<5` |
| tenacity | 9.1.4 | 重试工具；Google GenAI 依赖要求 `<9.2`，不选择不兼容的 9.2.1 |

源码直接使用的 `langchain-core`、`langgraph-prebuilt`、`langgraph-checkpoint`、
`requests`、`tenacity` 均显式声明。上传解析的 `python-multipart` 和 SQL 驱动
`pymysql` 虽不以普通 import 出现，也属于必要运行依赖。
`aiosqlite`、`sqlite-vec` 和 `openai` 等由对应适配器声明并纳入锁文件。

核心框架限定在本次验证的 minor 分支；部署使用 frozen 安装，固定到锁文件中的版本。
更新时先选未撤回、非预发布的正式版本，再检查上游元数据约束、实际导入和执行链路。
新版本号不等于生产质量保证，仍需项目回归确认兼容。

DeepAgents 0.7.41 的消息检查点使用增量存储；完整历史应通过
`await agent.graph.aget_state(config)` 的 `values["messages"]` 读取，
不能假设最新检查点原始 `channel_values` 包含完整消息。
聊天回归验证跨模型历史、重启后的消息 ID 和历史恢复。

## 可选扩展

对象存储、E2B、Daytona、火山沙箱各自使用已有 extras，不强制进入默认安装。
搜索于 2026-11-24 改用 Tavily 官方 HTTP API，复用基础依赖 `httpx`，移除 DDGS；
保留 `search` extra 兼容已有安装命令，无需另装搜索 SDK。联网时须配置 `TAVILY_API_KEY`。
Daytona 选择兼容当前 `create(params)` / snapshot / 文件传输接口的最新 0.x 正式发行版
`0.233.0`，上限设为 `<0.234`；2.x 已改为版本命名空间 API，不直接跨 major 升级。
E2B 2.64.0 要求 `wcmatch<12`，与新版 DeepAgents 的 `wcmatch>=11` 的交集由锁文件固定。

Daytona 的上游依赖包含仅以 beta 版本发布的 OpenTelemetry instrumentation；
这些属于 SDK 明确要求的传递依赖，不通过全局允许预发布来升级其他包。
普通 Redis/MySQL 使用公开驱动；`bytedredis`、`bytedmysql` 仅用于内部 PSM 模式，
需要内部包源，不纳入公开依赖锁。

## 安装与验证

```bash
# 常用工作室环境
bash bin/install.sh --extra dev --extra object-storage

# 验证所有声明的可选 SDK；不创建云资源、不请求付费模型
bash bin/install.sh --all-extras
uv pip check --python .venv/bin/python
PYTHONPATH=. .venv/bin/python scripts/check_dependencies.py --all
PYTHONPATH=. .venv/bin/python scripts/verify_optional_sdks.py

# AST 导入审计与 PyPI 正式版本查询（需要 dev 扩展）
.venv/bin/python scripts/audit_dependencies.py
.venv/bin/python scripts/audit_dependencies.py --releases

# 更新锁和导出文件，再运行项目回归
bash bin/lock.sh
bash bin/verify.sh
```

前端的 React/ReactDOM 与 Vite 使用 `frontend/package-lock.json` 固定版本。
React/ReactDOM 选择 `19.3.1`，两者保持相同版本；Vite 保持兼容 Node 20.18 的
`6.4` 分支。Vite 8.3.8 要求 Node `^20.19.0 || >=22.12.0`，当前不升级到该版本。
Vite 升级也必须满足本机 Node 和 Docker Node 镜像的 engines 要求，并通过 build/check。

本次实际安装验证使用 Python 3.12；干净默认环境的 83 个包和全扩展环境的
296 个包均通过 `uv pip check`，可选 SDK 导入与现有适配接口检查通过。
14 项后端集成脚本、前端 build/check 和真实 HTTP 流客户端回归均输出 PASS。
集成验证使用隔离数据与 mock 供应商；未调用付费模型或创建云资源。
已重建 wheel，并核对其直接依赖元数据与 `pyproject.toml` 一致。
Python 3.13 纳入锁文件解析范围，本次未运行该解释器下的回归。
