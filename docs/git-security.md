# Git 提交与敏感信息保护

`.gitignore` 排除环境文件、私钥、本地凭据、测试和验证文件、预览、缓存与临时产物，
保留空的 `.env.example` 及运行、构建和维护所需文件。密钥仅写入本地 `.env`，
配置使用环境变量名或 `${...}` 占位符。

每次提交执行 `.githooks/pre-commit`：先检查暂存区是否含被忽略的文件，再用
Gitleaks 检查暂存内容。即使工作树已修改，也以实际准备提交的版本为准。
缺少扫描工具或检查失败时阻止提交；输出中的密钥值全部隐藏。
检出时输出规则、文件与行号，修复后重新 `git add` 再提交。

## 本地安装与检查

从项目根目录执行：

```bash
# 安装固定版本 Gitleaks，并启用此仓库的提交钩子
bash bin/security.sh install-hooks

# 检查可提交的工作树文件，包含尚未跟踪的源码；不读取被忽略的本地 .env
bash bin/security.sh files

# 检查已经暂存的内容
bash bin/security.sh staged

# 检查已跟踪文件是否违反忽略规则
bash bin/security.sh policy

# 检查所有本地可达提交历史
bash bin/security.sh history
```

工具固定为 Gitleaks 8.30.1，从官方 GitHub Release 下载，并核对写入安装脚本的
SHA256。支持 macOS/Linux 的 ARM64 与 x64，安装在被忽略的 `data/tools/gitleaks/`，
不修改系统环境。提交时不自动联网安装；新克隆的仓库需先运行安装命令。
已有其他 `core.hooksPath` 时安装会停止，需将检查整合到现有钩子。

被强制加入暂存区的环境文件、测试文件或临时产物会被拒绝；将它们移出暂存区并
保留本地副本即可。新增忽略规则不会自动移除之前已跟踪的文件。

## CI 与规则

`.github/workflows/secret-scan.yml` 在 GitHub 的 push、pull request 和手动触发时，
检查已跟踪文件是否违反忽略规则，并拉取完整可达历史运行同版本 Gitleaks。
只授予代码读取权限，不保存 checkout 凭据。
工作流文件提交到远端后才会生效；如需强制执行，在分支保护中将 `Secret scan / gitleaks`
设为必需检查。通过 `--no-verify` 可以跳过本地钩子，因此 CI 必须独立执行。

`.gitleaks.toml` 继承官方默认规则，额外检查 AK/SK、API Key、临时凭据的字符串赋值、
环境/YAML 中的裸值，以及私钥头部。显式环境变量名和文档占位符只在自定义规则中
放行；不整体跳过 Python、YAML、JSON 或文档。扫描忽略 `gitleaks:allow` 注释。

`app/utils/diagnostics.py` 另外处理运行日志：隐藏已知敏感环境变量值，以及
AK/SK、API Key、access/secret key、session token、密码等赋值，包括带引号和
JSON 格式。保留任务标识、数值参数等定位信息。

规则扫描不能证明未知格式、拆分或编码密钥一定不存在，也不识别图片、音视频中的
敏感内容。发现真实凭据已进入历史时，需要撤销或轮换凭据，再处理历史内容。

本地离线验证可运行 `python3 scripts/verify_git_security.py`，使用隔离 Git 暂存区，
覆盖正常内容、部分暂存、密钥与私钥阻断、强制暂存 `.env` 及缺少扫描工具；
不创建提交，不改变当前仓库的暂存区。验证脚本仅保留本地。
