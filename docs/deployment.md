# 安装与部署

支持 Python 3.12–3.13、单实例/单 Uvicorn Worker。本地默认 mock，无需云密钥。
系统 FFmpeg 必须具备 libx264、AAC、subtitles/libass；中文字幕需要 CJK 字体。
前端构建需 Node 22 与 npm，wheel/运行镜像已包含静态页面，无需 CDN 或运行时 Node。

## 锁定安装

安装 uv 0.9.18 或兼容版本后，从项目根目录执行：

```bash
bash bin/install.sh --extra dev --extra object-storage
bash bin/frontend.sh build
PYTHONPATH=. .venv/bin/python scripts/check_dependencies.py --extra object-storage
bash bin/run.sh
```

`uv.lock` 是唯一维护的 Python 解析结果，bin/install.sh 使用 frozen 安装。
`bash bin/lock.sh` 更新锁并导出 requirements.lock / requirements-extras.lock；
requirements-extras.lock 包含所有扩展，不应当成最小依赖文件。
前端使用 package-lock.json 和 npm ci。开发/发布安装不删除现有虚拟环境。
Python 范围内的锁定兼容性不等于每个平台都已运行验证。
Agent 核心版本组合、直接依赖声明与可选 SDK 的升级边界见 [依赖与版本兼容](dependencies.md)。

### PyCharm 启动与环境变量

将 `.env.example` 复制为项目根目录 `.env`，填写运行变量；文件权限建议 `chmod 600 .env`。
`bash bin/run.sh` 自动加载该文件；PyCharm 直接执行 run.py 时需要由运行配置注入环境变量，
或在支持的版本中设置 Paths to .env files 为该文件的绝对路径。
Python interpreter 选择项目 `.venv/bin/python`，Script path 选择根目录 run.py，
Working directory 选择项目根目录，避免 data/config 相对路径落到其他目录。

环境变量统一使用无项目前缀的名称，如 `MODE`、`DATA_DIR`、`CONFIG`、`API_TOKEN`、
`RDS_HOST/RDS_USERNAME/RDS_PASSWORD`、`REDIS_HOST/REDIS_USERNAME/REDIS_PASSWORD` 和 `OBJECT_ACCESS_KEY`，
完整运行变量见 `.env.example`。数据库和 Redis 沿用原工程字段，统一在 persistence.rds/redis 配置。
`.env` 只填连接地址和账号信息，驱动/连接池/超时保留在 YAML；Redis TLS 在 YAML 设置，
模型目录默认复用同一 RDS。连接规则见 [存储说明](storage.md)。
升级时同时更新 `.env`、PyCharm 运行配置及部署平台注入的变量名，重启服务后生效。
安装脚本用 `PYTHON` 选择解释器；Docker 构建用 `EXTRAS` 选择扩展，
Compose 用 `HTTP_PORT` 设置宿主机端口，`LOG_FILE` 可覆盖日志文件路径。

run.py 使用 asyncio.Runner 直接执行 Uvicorn serve，避免 PyCharm 调试器替换 asyncio.run 后
不接受 loop_factory 参数导致启动报错。普通运行和调试共用该入口，不需要降级 Uvicorn。
启动失败的 SystemExit 在协程内转为退出码，待事件循环回收后退出，避免调试器额外报告未处理任务异常。
`PYTHONPATH=. .venv/bin/python scripts/verify_startup.py` 验证普通启动及同签名补丁下的 readiness、
目录冲突退出码、SIGINT 优雅退出与资源回收；本机安装了默认路径的 PyCharm 时还会加载其真实
asyncio 补丁验证。该检查不代替 IDE 断点调试验收。

若提示数据目录已有 Worker，说明另一个实例持有该目录的进程锁，即使两边都用单 Worker
也会冲突。仅修改 `PORT` 无法解决；先在原服务终端按 Ctrl+C，或查询并停止锁持有进程：

```bash
lsof data/worker.lock
# 确认 PID 属于要停止的 ThinkReel 实例后执行：
kill -TERM <PID>
```

不要删除 `worker.lock`；锁随持有进程退出自动释放。若需要保留原服务并同时调试，
在 PyCharm 运行配置中设置 `DATA_DIR` 为独立目录，并选择不同端口，例如
`DATA_DIR=./data-debug`、`PORT=8001`。
终端启动的等效示例：

```bash
DATA_DIR="$PWD/data-debug" PORT=8001 .venv/bin/python run.py
```

独立目录使用独立的本地工作室数据；若另行配置了外部 SQL 等共享后端，也需隔离调试配置。

| 安装项 | 包/能力 | 默认镜像 |
| --- | --- | --- |
| 基础 | FastAPI、DeepAgents/LangChain/LangGraph、SQLite、SQLAlchemy/PyMySQL、Redis、OpenSearch、FFmpeg Python 适配 | 是 |
| `--extra object-storage` | oss2、cos-python-sdk-v5、tos | 是 |
| `--extra search` | Tavily 联网搜索，复用 HTTPX；真实检索需 `TAVILY_API_KEY`，mock 保持离线 | 需配置密钥，extra 兼容保留 |
| `--extra sandbox-daytona` | Daytona 0.233.x 原生 SDK | 否 |
| `--extra sandbox-e2b` | E2B 2.x | 否 |
| `--extra sandbox-volc` | agent-sandbox 0.0.x、火山 SDK 5.x、TOS | 否 |
| `--extra dev` | Ruff、build | 否 |

云沙箱是 AgentFactory 的可选扩展，默认聊天仍用受限文件系统。
Daytona 支持 daytona_base_url / DAYTONA_BASE_URL，E2B 使用 E2B_API_KEY；
Volc 需要 AK/SK、region、func_id、网关地址与网关 token，按部署账号注入。
不要仅因安装 extra 就认为默认聊天已开启云执行。
SDK 导入/文件/执行/释放使用已安装类型和替身验证，未创建真实沙箱或存储资源。
检查全部扩展可运行 `scripts/check_dependencies.py --all` 及 `scripts/verify_optional_sdks.py`。
联网搜索的环境变量、安装、调用链路和可运行示例见 [Tavily 联网搜索](web-search.md)。

旧 LanceDB 实现不符合当前 LangGraph 检查点协议，已从 selectable type 移除，
保留旧导入入口给出 NotImplementedError。需要其他检查点时使用 custom 并向 AgentFactory 注入
实现当前协议的 checkpointer；未提供分布式聊天恢复。

普通 MySQL 使用 mysql+pymysql URL，无需内部驱动。
`db_psm=` 特殊模式需由具备内部软件源权限的环境提供 bytedmysql：

```bash
uv pip install --python .venv/bin/python --index-url "$BYTED_PYPI_INDEX_URL" 'bytedmysql'
```

BYTED_PYPI_INDEX_URL 由内部平台提供，不在公开配置写入私有仓库/凭证。
内部驱动无法纳入公共 uv.lock，未在本次空环境验证；正式内部镜像应锁定经平台验证的具体版本。
缺包时启动明确提示，不自动切换其他 SQL 真源。

## Docker 和 Compose

```bash
cp .env.example .env
# 可先保持 MODE=mock；真实模式填写密钥并核实 studio.yaml 能力与价格。
docker compose build
docker compose up -d --wait
curl -fsS http://127.0.0.1:8080/health -H 'Content-Type: application/json' -d '{}'
```

打开 http://127.0.0.1:8080。默认端口仅绑定本机；HTTP_PORT 可覆盖 8080。
Compose 2.24+ 支持可选 env_file，无 .env 时仍可 mock 启动。
配置以只读方式挂载，.env 仅运行时注入，修改后 `docker compose up -d --force-recreate`。
不要写入宿主机的 DATA_DIR/CONFIG，Compose 显式覆盖为容器路径。

```mermaid
flowchart LR
    UI[浏览器 :8080] --> N[nginx SSE 无缓冲]
    N --> A[ThinkReel :8000 / 单 Worker]
    A --> V[thinkreel-data 卷 /data]
    V --> S[SQL / 检查点 / 媒体 / 工作区 / 日志]
    A --> C[云端必需 RDS / OpenSearch / 对象存储]
    A --> R[可选 Redis]
```

Dockerfile 使用 Node 构建前端、Python/uv frozen 安装选定扩展并构建 wheel，
运行层只有 Python、锁定包、FFmpeg/libass 和 Noto CJK 字体。Python/Node/uv 基础镜像按 digest 固定；
apt 系统安全包仍取当前仓库版本，更新镜像时需复验。
默认本地运行只依赖 SQLite/本地文件；选择 RDS 时必须同时配置 OpenSearch 和对象存储。
OpenSearch 正文需要单独备份，RDS 仅保存其引用，不能重建丢失正文。
运行 UID/GID 为 10001，命名卷首次由 Docker 保留 /data 所有权。
若改为宿主机目录挂载，需预先给 UID 10001 写权限。镜像不含 .env、宿主机 data/venv 或旧工程归档。

默认预装对象存储。需要其他扩展：

```bash
EXTRAS='object-storage sandbox-e2b' docker compose build thinkreel
```

POST /health 无需鉴权，成功队列巡检才就绪；容器探针与 Compose 依赖均使用该语义。
nginx.conf 关闭缓冲/缓存，读超时为一小时，支持 SSE 与播放器 Range；
生产公网部署应在受控网关配置 TLS、身份和访问权限。共享 Bearer 不是多用户权限系统。

## 停机、恢复与验收

SQL 升级清单位于 `sql/init.json`。本地启动自动初始化/升级；
RDS 部署在停机备份后执行 `bash bin/sql.sh status --backend rds` 和
`bash bin/sql.sh upgrade --backend rds`，然后以 `persistence.rds.create_schema: false` 启动。
模型配置目录默认使用同一 RDS；显式独立配置时可用 `--backend config`。安装包包含清单和 SQL，并提供 `thinkreel-sql` 命令。
MySQL DDL 不能保证事务回滚，失败先核对已执行语句；版本和备份规则见 [存储说明](storage.md#sql-初始化与版本升级)。

```bash
docker compose stop
docker compose up -d --wait
docker compose logs --tail=100 thinkreel
```

停机有 60 秒宽限期，Worker 回收 FFmpeg 并保留制作断点；超时强制终止仍依赖持久恢复。
消息中断保留部分文本和 MessageId，并追加 RUN_ERROR；不会盲目重跑可能产生副作用的工具。
视频任务按已保存 task_id 查询恢复，未知付费提交仍需核实。
切勿同时运行两个实例共享同一工作室数据，不可通过 scale/--workers 扩副本。
`docker compose down` 保留卷；备份停止服务后的整个卷与远端 SQL，不只备份 media。
升级追加事件日志前备份，回滚须恢复旧备份，详见 storage.md。

空环境验收顺序：frozen 安装和依赖预检 → build/check → 启动 readiness →
mock 人工确认与 MP4/SRT/字幕烧录 → 断流/刷新 MessageId 续接 → 重启后历史和制作队列恢复。
`scripts/verify_container.py` 对隔离 mock 容器和 nginx 执行以上 HTTP 验收，会重启指定容器：

```bash
MODE=mock API_TOKEN=container-test HTTP_PORT=18080 \
  docker compose -p thinkreel-validation up -d --wait
PYTHONPATH=. .venv/bin/python scripts/verify_container.py \
  --container thinkreel-validation-thinkreel-1 --origin http://127.0.0.1:18080
docker compose -p thinkreel-validation stop
```

该验收创建隔离命名卷，不能把 --container 指向真实制作服务。
本次本地 Linux arm64 构建与执行结果记录在 reviews/20261119-architecture/implementation.md；
未验证 amd64、真实 MySQL 集群、真实桶/沙箱和付费模型调用。多平台发布应在对应平台补验后再声明支持。
