# 上游代码说明

以下文件来自上游项目，保留原有版权、许可声明、注释与文档字符串。本文补充中文阅读指引，
具体 API 参数与异常约束以各文件中的原始文档字符串为准。来源与许可见 [第三方声明](../THIRD_PARTY_NOTICES.md)。

| 文件 | 说明 |
| --- | --- |
| `app/engine/core/config.py` | 沙箱与运行环境配置模块；定义可选后端和配置字段。 |
| `app/engine/core/factory.py` | 根据配置创建沙箱后端；统一调用方的实例获取入口。 |
| `app/engine/sandbox/base_sandbox.py` | 沙箱后端抽象接口与请求、响应模型；具体后端遵守同一调用契约。 |
| `app/engine/sandbox/daytona_sandbox.py` | Daytona 云沙箱实现，集成官方 LangChain Daytona 组件。 |
| `app/engine/sandbox/e2b_sandbox.py` | E2B 云沙箱实现；提供远程执行与文件操作适配。 |
| `app/engine/sandbox/local_sandbox.py` | 本地沙箱实现；在本机运行命令并处理工作目录与文件。 |
| `app/engine/sandbox/utils/volc_open_api_client.py` | 火山引擎 OpenAPI 客户端；封装请求签名与服务调用。 |
| `app/engine/sandbox/volc_sandbox.py` | 火山引擎云沙箱实现，集成官方 LangChain Volc 组件。 |
| `app/engine/utils/config_utils.py` | 配置合并工具；将来源配置合并到目标配置模型。 |
| `app/engine/utils/logger.py` | 上游日志模块；提供统一的日志获取与配置方式。 |
