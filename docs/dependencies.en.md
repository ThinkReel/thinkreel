# Dependencies and version compatibility

[English](dependencies.en.md) · [中文](dependencies.md)

Version check date: 2026-11-21. Supported Python range: `>=3.12,<3.14`. `pyproject.toml` declares direct dependencies and compatible ranges; `uv.lock` pins the full resolution. `requirements.lock` and `requirements-extras.lock` are exports of that same lock.

## Agent framework combination

| Package | Selected version | Purpose and constraints |
| --- | --- | --- |
| deepagents | 0.7.41 | Agent factory, skills, subagents, filesystem and sandbox protocols |
| langchain | 1.5.2 | Agent middleware; requires LangGraph `>=1.2.12,<1.3` |
| langchain-core | 1.8.4 | Messages, tools, models and Runnable; OpenAI adapter requires `>=1.8.4` |
| langchain-openai | 1.8.5 | OpenAI-compatible chat |
| langchain-deepseek | 1.2.1 | DeepSeek adapter |
| langgraph | 1.2.24 | Execution graph; satisfies DeepAgents `>=1.2.24,<2` |
| langgraph-prebuilt | 1.1.3 | ToolRuntime context; LangGraph requires `<1.2` |
| langgraph-checkpoint | 4.3.2 | In-memory checkpoints and persistence protocol |
| langgraph-checkpoint-sqlite | 3.1.3 | Sync/async SQLite checkpoints; requires checkpoint `>=4.3.1,<5` |
| tenacity | 9.1.4 | Retry utilities; Google GenAI requires `<9.2`, excluding incompatible 9.2.1 |

Directly used `langchain-core`, `langgraph-prebuilt`, `langgraph-checkpoint`, `requests` and `tenacity` are explicit dependencies. `python-multipart` for upload parsing and `pymysql` for SQL are required even without ordinary imports. Adapter dependencies such as `aiosqlite`, `sqlite-vec` and `openai` enter the lock through their adapters.

Core frameworks stay within the verified minor branches; frozen deployment installs exact locked versions. Before updating, choose a stable, non-yanked, non-prerelease version, inspect upstream metadata constraints, and verify imports and execution. A newer version number does not establish production quality.

DeepAgents 0.7.41 stores message checkpoints incrementally. Read complete history through `await agent.graph.aget_state(config)` and `values["messages"]`; do not assume the latest raw checkpoint `channel_values` contains every message. Chat regression covers history across models, message IDs after restart and history recovery.

## Optional extensions

Object storage, E2B, Daytona and Volc sandboxes retain separate extras and are not forced into the default installation. Search switched to Tavily's official HTTP API on 2026-11-24, reusing base `httpx` and removing DDGS. The `search` extra remains compatible with existing install commands; no search SDK is needed. Network search requires `TAVILY_API_KEY`.

Daytona uses stable 0.233.0 with `<0.234`, compatible with the adapter's `create(params)`, snapshot and file-transfer interfaces. Its 2.x version-namespaced API is not a direct major upgrade. E2B 2.64.0 requires `wcmatch<12`; the lock fixes the intersection with DeepAgents `wcmatch>=11`.

Daytona requires some OpenTelemetry instrumentation packages published only as beta versions. These are explicit transitive SDK requirements, not permission to globally enable prereleases. Ordinary Redis/MySQL use public drivers. `bytedredis`/`bytedmysql` are for internal PSM mode, need an internal source and are outside the public lock.

## Installation and verification

```bash
# Common studio environment
bash bin/install.sh --extra dev --extra object-storage

# All declared SDKs; checks use substitutes, with no cloud resources or paid models
bash bin/install.sh --all-extras
uv pip check --python .venv/bin/python
PYTHONPATH=. .venv/bin/python scripts/check_dependencies.py --all
PYTHONPATH=. .venv/bin/python scripts/verify_optional_sdks.py

# AST import audit and stable PyPI release queries (dev extra required)
.venv/bin/python scripts/audit_dependencies.py
.venv/bin/python scripts/audit_dependencies.py --releases

# Update lock/exports, then run project regressions
bash bin/lock.sh
bash bin/verify.sh
```

Some regression files are maintainer-local and absent from a public checkout; see [scripts](../scripts/README.en.md).

React/ReactDOM and Vite are pinned by `frontend/package-lock.json`. React/ReactDOM both use 19.3.1. Vite remains on the 6.4 branch compatible with Node 20.18; Vite 8.3.8 requires `^20.19.0 || >=22.12.0` and was not adopted. Vite upgrades must satisfy both local Node and Docker image `engines` requirements and pass build/check.

The recorded installation run used Python 3.12: 83 packages in the clean default environment and 296 with all extras passed `uv pip check`; optional SDK imports/interfaces passed. Fourteen backend integration scripts, frontend build/check and real HTTP streaming-client regression reported PASS using isolated data and mock providers. No paid models or cloud resources were used. The wheel was rebuilt and its direct dependency metadata matched `pyproject.toml`. Python 3.13 is included in lock resolution but was not exercised in that recorded regression.
