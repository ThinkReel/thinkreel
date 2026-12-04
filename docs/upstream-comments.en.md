# Upstream code reference

[English](upstream-comments.en.md) · [中文](upstream-comments.md)

These upstream files retain original copyright, license notices, comments and docstrings. This companion explains their roles; original docstrings control API parameters and exception contracts. See [third-party notices](../THIRD_PARTY_NOTICES.en.md).

| File | Role |
| --- | --- |
| `app/engine/core/config.py` | Sandbox/runtime configuration, available backends and fields |
| `app/engine/core/factory.py` | Creates sandbox backends from configuration through a common entrypoint |
| `app/engine/sandbox/base_sandbox.py` | Abstract interface and request/response models shared by concrete backends |
| `app/engine/sandbox/daytona_sandbox.py` | Daytona cloud sandbox integrated with official LangChain Daytona components |
| `app/engine/sandbox/e2b_sandbox.py` | E2B remote execution/file adapters |
| `app/engine/sandbox/local_sandbox.py` | Host command execution, working directories and files |
| `app/engine/sandbox/utils/volc_open_api_client.py` | Volcengine OpenAPI signing and calls |
| `app/engine/sandbox/volc_sandbox.py` | Volcengine sandbox integrated with official LangChain Volc components |
| `app/engine/utils/config_utils.py` | Merges source configuration into the target model |
| `app/engine/utils/logger.py` | Common upstream logger access/configuration |
