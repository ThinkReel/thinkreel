# Installation and deployment

[English](deployment.en.md) · [中文](deployment.md)

ThinkReel supports Python 3.12–3.13 and a single instance with one Uvicorn worker. Local installations default to offline mock mode and need no cloud credentials. FFmpeg must provide libx264, AAC and subtitles/libass; CJK fonts are required for Chinese subtitles. Building the frontend requires Node.js 22 and npm. The wheel and runtime image include static frontend files, so neither a CDN nor Node is needed at runtime.

## Locked installation

Install uv 0.9.18 or a compatible version, then run from the project root:

```bash
bash bin/install.sh --extra dev --extra object-storage
bash bin/frontend.sh build
PYTHONPATH=. .venv/bin/python scripts/check_dependencies.py --extra object-storage
bash bin/run.sh
```

`uv.lock` is the maintained Python resolution; `bin/install.sh` installs it in frozen mode. `bash bin/lock.sh` updates the lock and exports `requirements.lock` and `requirements-extras.lock`. The latter includes every extension and is not a minimal dependency list. The frontend uses `package-lock.json` and `npm ci`. Development and release installs preserve the existing virtual environment. A lock that resolves for the supported Python range does not establish that every platform has been tested. See [dependency compatibility](dependencies.en.md) for framework versions and optional SDK upgrade boundaries.

### PyCharm and environment variables

Copy `.env.example` to `.env` in the project root and fill in runtime variables; `chmod 600 .env` restricts file access. `bash bin/run.sh` loads it automatically. When PyCharm runs `run.py` directly, inject variables through the run configuration or set **Paths to .env files** to its absolute path if your IDE version supports that option. Select `.venv/bin/python` as the interpreter, root `run.py` as the script, and the project root as the working directory so relative data/config paths resolve correctly.

Variables have no project prefix: examples include `MODE`, `DATA_DIR`, `CONFIG`, `API_TOKEN`, `RDS_HOST/RDS_USERNAME/RDS_PASSWORD`, `REDIS_HOST/REDIS_USERNAME/REDIS_PASSWORD` and `OBJECT_ACCESS_KEY`. `.env.example` lists the complete runtime set. Database and Redis connection settings live under `persistence.rds` and `redis`. Put addresses and account details in `.env`; leave drivers, pools and timeouts in YAML. Redis TLS is configured in YAML, and the model catalog defaults to the same RDS. See [storage](storage.en.md). When upgrading, update `.env`, IDE settings and deployment-injected variable names together, then restart.

`PYTHON` chooses the installation interpreter; Docker build `EXTRAS` chooses extensions; Compose `HTTP_PORT` chooses the host port; `LOG_FILE` overrides the log path.

`run.py` executes Uvicorn's `serve` through `asyncio.Runner`. This avoids startup errors when PyCharm replaces `asyncio.run` with a version that rejects `loop_factory`. Normal runs and debugging share the entrypoint and do not require a Uvicorn downgrade. Coroutine `SystemExit` becomes an exit code after event-loop cleanup, avoiding an extra unhandled-task report from the debugger.

The maintainer-local command `PYTHONPATH=. .venv/bin/python scripts/verify_startup.py` checks readiness with normal startup and a matching debugger patch signature, data-directory conflict exit codes, graceful SIGINT and resource cleanup. If PyCharm exists at the default local path, it also loads the actual asyncio patch. This does not replace testing breakpoints in the IDE. Some verification scripts are local-only; see [scripts](../scripts/README.en.md).

If the data directory already has a worker, another process holds its lock. Two instances conflict even if each uses one worker; changing only `PORT` is insufficient. Press Ctrl+C in the original terminal, or inspect and stop the lock holder:

```bash
lsof data/worker.lock
# Set THINKREEL_PID to the confirmed ThinkReel process ID first.
kill -TERM "${THINKREEL_PID:?Set THINKREEL_PID to the confirmed process ID}"
```

Do not delete `worker.lock`; the lock releases when its process exits. To keep the original service running while debugging, use a separate `DATA_DIR` and port in PyCharm, for example `DATA_DIR=./data-debug`, `PORT=8001`. The terminal equivalent is:

```bash
DATA_DIR="$PWD/data-debug" PORT=8001 .venv/bin/python run.py
```

Separate directories isolate local studio data. If you explicitly configure shared external SQL or other backends, isolate those settings too.

| Installation | Packages/capabilities | Default image |
| --- | --- | --- |
| Base | FastAPI, DeepAgents/LangChain/LangGraph, SQLite, SQLAlchemy/PyMySQL, Redis, OpenSearch, Python FFmpeg adapter | Yes |
| `--extra object-storage` | oss2, cos-python-sdk-v5, tos | Yes |
| `--extra search` | Tavily over HTTPX; real search requires `TAVILY_API_KEY`, mock stays offline | Credentials required; extra retained for compatibility |
| `--extra sandbox-daytona` | Native Daytona 0.233.x SDK | No |
| `--extra sandbox-e2b` | E2B 2.x | No |
| `--extra sandbox-volc` | agent-sandbox 0.0.x, Volcengine SDK 5.x, TOS | No |
| `--extra dev` | Ruff, build | No |

Cloud sandboxes are optional AgentFactory extensions; default chat still uses a restricted filesystem. Daytona supports `daytona_base_url` / `DAYTONA_BASE_URL`; E2B uses `E2B_API_KEY`. Volc requires AK/SK, region, func_id, gateway address and gateway token from your deployment account. Installing an extra does not automatically enable cloud execution in chat.

SDK imports, file operations, execution and release were checked against installed types and substitutes without creating real sandbox or storage resources. Maintainers can run `scripts/check_dependencies.py --all` and `scripts/verify_optional_sdks.py`. See [Tavily search](web-search.en.md) for configuration, the call chain and runnable examples.

The old LanceDB implementation does not implement the current LangGraph checkpoint protocol and is no longer a selectable type; its legacy import raises `NotImplementedError`. For another checkpoint backend, use `custom` and inject a current-protocol checkpointer into AgentFactory. Distributed chat recovery is not provided.

Ordinary MySQL uses a `mysql+pymysql` URL and needs no internal driver. The special `db_psm=` mode requires `bytedmysql` from an environment with access to the internal package source:

```bash
uv pip install --python .venv/bin/python --index-url "$BYTED_PYPI_INDEX_URL" 'bytedmysql'
```

The internal platform supplies `BYTED_PYPI_INDEX_URL`; do not publish private repository addresses or credentials. This driver cannot enter the public `uv.lock` and was not tested in the clean public environment. Internal production images should pin a platform-validated version. Missing packages produce an explicit startup error rather than switching the SQL source of truth.

## Docker and Compose

```bash
cp .env.example .env
# Keep MODE=mock initially, or configure credentials and verify studio.yaml capabilities/prices.
docker compose build
docker compose up -d --wait
curl -fsS http://127.0.0.1:8080/health -H 'Content-Type: application/json' -d '{}'
```

Open <http://127.0.0.1:8080/?lang=en>. The port binds to localhost by default; `HTTP_PORT` overrides 8080. Compose 2.24+ supports the optional env file and can start mock mode without `.env`. Configuration mounts read-only; `.env` is injected only at runtime. After changes, use `docker compose up -d --force-recreate`. Do not inject host `DATA_DIR`/`CONFIG` paths: Compose explicitly supplies container paths.

```mermaid
flowchart LR
    UI["Browser :8080"] --> N["nginx / unbuffered SSE"]
    N --> A["ThinkReel :8000 / single worker"]
    A --> V["thinkreel-data volume /data"]
    V --> S["SQL / checkpoints / media / workspace / logs"]
    A --> C["Cloud: RDS + OpenSearch + object storage"]
    A --> R["Optional Redis"]
```

The Dockerfile builds the frontend with Node, performs a frozen Python/uv install of selected extras and builds a wheel. The runtime layer contains Python, locked packages, FFmpeg/libass and Noto CJK fonts. Python/Node/uv base images are pinned by digest; apt security packages still come from the current repository and require revalidation when rebuilding.

Local operation requires only SQLite and local files. RDS requires OpenSearch and object storage together. Back up OpenSearch content separately: RDS stores references and cannot reconstruct lost bodies. The runtime UID/GID is 10001; Docker preserves `/data` ownership when first creating the named volume. For a host bind mount, grant UID 10001 write access in advance. The image excludes `.env`, host data/virtual environments and legacy project archives.

Object storage is preinstalled. To build with other extensions:

```bash
EXTRAS='object-storage sandbox-e2b' docker compose build thinkreel
```

`POST /health` requires no authentication and becomes ready only after a successful queue inspection. Container probes and Compose dependencies use this meaning. `nginx.conf` disables buffering/cache, uses a one-hour read timeout and supports SSE and player Range requests. Public production deployments need TLS, identity and access control at a controlled gateway. A shared bearer token is not a multi-user permissions system.

## Shutdown, recovery and acceptance

`sql/init.json` lists SQL upgrades. Local startup initializes/upgrades automatically. For RDS, stop and back up first, run `bash bin/sql.sh status --backend rds` and `bash bin/sql.sh upgrade --backend rds`, then start with `persistence.rds.create_schema: false`. The model catalog defaults to the same RDS; use `--backend config` for an explicitly separate catalog. The package includes the manifest/SQL and the `thinkreel-sql` command. MySQL DDL cannot guarantee transactional rollback: inspect executed statements after a failure. See [SQL initialization and upgrades](storage.en.md#sql-initialization-and-upgrades).

```bash
docker compose stop
docker compose up -d --wait
docker compose logs --tail=100 thinkreel
```

Shutdown grants 60 seconds. The worker reclaims FFmpeg and preserves production checkpoints; forced termination after the timeout still depends on persisted recovery. Interrupted chat retains partial text and MessageId and appends RUN_ERROR; potentially side-effecting tools are not blindly replayed. Video recovery queries persisted task IDs; unknown paid submissions still require verification.

Never share studio data between simultaneous instances or scale with replicas/`--workers`. `docker compose down` retains the volume. Back up the entire stopped volume plus remote SQL, not just media. Back up before upgrading append-only event logs; rollback requires restoring the old backup. See [storage](storage.en.md).

Clean-environment acceptance order: frozen install/dependency checks → build/check → readiness → mock confirmations and MP4/SRT/subtitle burning → disconnect/refresh and MessageId continuation → history/queue recovery after restart.

The maintainer-local `scripts/verify_container.py` performs these HTTP checks against an isolated mock container and nginx, and restarts the specified container:

```bash
MODE=mock API_TOKEN=container-test HTTP_PORT=18080 \
  docker compose -p thinkreel-validation up -d --wait
PYTHONPATH=. .venv/bin/python scripts/verify_container.py \
  --container thinkreel-validation-thinkreel-1 --origin http://127.0.0.1:18080
docker compose -p thinkreel-validation stop
```

This creates an isolated named volume. Never point `--container` at a real production service. The original local Linux arm64 evidence was recorded in maintainer-local `reviews/20261119-architecture/implementation.md`. amd64, real MySQL clusters, real buckets/sandboxes and paid model calls were not tested in that run. Validate each release platform before claiming support.
