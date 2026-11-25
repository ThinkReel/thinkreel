<div align="center">

# ThinkReel

**从一个念头，到一部作品。**

将故事、长文和创意，变成可审核、可恢复的短视频制作流程。

[中文](README.md) · [English](README.en.md)

[快速开始](#快速开始) · [演示](#演示) · [模型配置](#接入真实模型) · [文档](#文档) · [商业授权](docs/licensing.md)

</div>

ThinkReel 是一个可自行部署的 AI 视频制作工作室。你决定故事方向、人物素材与分镜，Agent 负责衔接剧本、参考图、配音、视频生成和后期合成。它面向短剧、故事解说、微电影与分集内容创作，也为开发者提供制作 API 和 CLI。

公开版本采用 **[AGPL-3.0-only](LICENSE)**，另提供须单独约定的 **[商业授权](docs/licensing.md)**。第三方代码保留原许可证。

## 演示

[![ThinkReel 制作流程动画：分镜环节预览，点击查看完整演示](docs/assets/workflow-preview.gif)](docs/demo/workflow.mp4)

**[下载 120 秒演示视频](docs/demo/workflow.mp4)** · **[交互播放器源码](docs/demo/index.html)** · **[中文字幕](docs/demo/workflow.zh.srt)**

演示串联创意输入、候选剧本、素材确认、分镜、配音、自动质检、逐镜生成、任务恢复与分集交付。它是基于现有能力制作的动画演绎，使用虚构叙事案例；界面与进度是示意，不是一次真实模型调用的录屏，也不代表实际生成质量。GitHub 不直接运行 HTML，交互播放请执行：

```bash
python3 -m http.server 8090 --bind 127.0.0.1 --directory docs/demo
```

打开 <http://127.0.0.1:8090>，可播放、暂停、跳转章节、拖动进度和切换声音。播放器不调用模型或制作 API。素材来源与使用说明见 [演示说明](docs/demo/README.md)。

### 关键制作环节

![参考素材确认与变体制作，能力动画关键帧](docs/assets/reference-review.png)

先确认人物与场景参考，再审阅分镜中的镜头安排、旁白与制作状态。以下为能力动画关键帧，展示制作环节的设计，不是实际工作室截图。

![分镜审核，能力动画关键帧](docs/assets/storyboard.png)

当前工作室主要使用中文界面；本仓库提供中英文入门文档。
安装依赖并构建前端后，可运行 `.venv/bin/python -m scripts.readme_demo`，
打开 <http://127.0.0.1:18099> 体验实际工作室。它创建独立的离线示例，停在分镜确认点，退出后清理临时项目。

工作室顶部可切换 **中文 / English**，立即生效并记住浏览器偏好；新消息的回答使用所选界面语言。制作设置中的**创作语言**独立控制新项目的剧本、旁白和分镜，字幕语言也可单独选择。切换界面不会改写已有故事。英文示例见 [examples/brief.en.json](examples/brief.en.json)，运行 `.venv/bin/python -m scripts.readme_demo --language en` 后访问 <http://127.0.0.1:18099/?lang=en>；英文解说、画面和字幕演示见 [English demo](docs/demo/README.en.md)。

## 为什么使用 ThinkReel

| 能力 | 对创作的帮助 |
| --- | --- |
| 故事到分集剧本 | 整理长文、生成三个候选方向，独立审稿并进行有限轮次的自动优化，保留人工选择。 |
| 人物与场景参考 | 提取角色、场景与视觉意象，确认参考图后制作变体，为跨镜头一致性提供依据。 |
| 可审核分镜 | 将剧情拆为动作、运镜、旁白、声音与参考素材安排，确认后再进入视频制作。 |
| 逐镜生成与恢复 | 持久化远程任务编号、已完成素材和进度；中断后查询原任务并复用结果。 |
| 预算与模型选择 | 在可用模型和配置报价中选择，按制作预算预留费用，支持手动指定模型。 |
| 声音、字幕与成片 | 配音实测与时间轴安排，本地 FFmpeg 合成分集 MP4、SRT，支持字幕烧录、响度归一和背景音乐混音。 |
| 自行部署与扩展 | 默认 SQLite 和本地媒体；可配置 MySQL/RDS、OpenSearch 及 OSS/COS/TOS，提供 API、CLI 和技能扩展。 |

## 制作流程

```mermaid
flowchart LR
    A["故事 / 长文 / 创意"] --> B["候选剧本与审稿"]
    B --> C{"选择剧本"}
    C --> D["人物与场景参考"]
    D --> E{"确认素材"}
    E --> F["分镜与声音计划"]
    F --> G{"确认分镜"}
    G --> H["提示词与制作前检查"]
    H --> I["配音与逐镜视频任务"]
    I --> J["FFmpeg 合成"]
    J --> K["分集 MP4 + SRT"]
```

选择剧本、确认素材、确认分镜是三个主要创作确认点。自动制作推进到需要确认的位置后等待；审稿建议、预算限制和技术冲突会保留为可查看的记录。失败恢复先核实已有任务，未知提交需要人工核实或明确允许再次付费。

## 快速开始

### 使用 Docker

需要 Docker Engine 与支持 `up --wait` 的 Docker Compose v2。镜像在本地从源码构建，包含前端、Python 依赖、FFmpeg 和 CJK 字体。

```bash
git clone https://github.com/ThinkReel/thinkreel.git
cd thinkreel
docker compose build
docker compose up -d --wait
```

打开 **<http://127.0.0.1:8080>**。默认是无需密钥的离线预演模式，运行数据保存在命名卷中。首次构建需要下载依赖。部署与恢复说明见 [部署指南](docs/deployment.md)。

### 从源码运行

需要 **Python 3.12–3.13、Node.js 22、npm、uv**，以及具备 `libx264`、AAC、`subtitles/libass` 的 FFmpeg；中文字幕需 CJK 字体。安装 uv 见 [官方安装说明](https://docs.astral.sh/uv/getting-started/installation/)。

```bash
git clone https://github.com/ThinkReel/thinkreel.git
cd thinkreel
cp .env.example .env
bash bin/install.sh
bash bin/frontend.sh build
bash bin/run.sh
```

打开 **<http://127.0.0.1:8000>**，API 文档位于 <http://127.0.0.1:8000/docs>。Python 依赖由 `uv.lock` 锁定，前端使用 `npm ci`。Python 3.13 用户可执行 `PYTHON=python3.13 bash bin/install.sh`。

### 制作第一个项目

在创作对话中发送：

> 请制作一个两集短片，每集 10 秒，每个镜头 5 秒。小镇钟表匠在暴风雨夜修好门口的灯，等待在海上工作的女儿回家。写实电影风格，暖金色灯光与蓝灰色雨夜，保留旁白，预算 50 元。

1. 等待剧本候选生成，选择故事方向。
2. 在制作项目中审阅并确认参考素材。
3. 查看分镜、旁白和镜头安排，确认所选集分镜。
4. 点击“继续制作所选集”，完成后预览、下载视频和字幕。

仓库附有同类故事的结构化请求 [examples/brief.json](examples/brief.json)。默认 `MODE=mock` 实际运行 Agent 和制作流程，但使用确定性离线模型：参考图片只生成流程记录，视频是测试画面，配音是静音。它适合体验流程，不展示真实模型的推理或创作质量。

## 接入真实模型

在 `.env` 中设置 `MODE=real`，填写所选供应商密钥；在 `config/studio.yaml` 中确认可用模型 ID、能力和**正数单价**，重启后创建新项目。不能在同一项目中混用 mock 与真实素材。

```bash
# 已创建 .env 的用户直接编辑；首次配置可复制模板。
cp -n .env.example .env
# 编辑 .env 和 config/studio.yaml 后重启：
bash bin/run.sh
```

| 类型 | 已有适配 | 密钥变量示例 |
| --- | --- | --- |
| 文本 | DeepSeek、GLM、Kimi、MiniMax、OpenAI 兼容接口 | `ARK_API_KEY` / `DEEPSEEK_API_KEY` / `ZHIPU_API_KEY` / `KIMI_API_KEY` / `MINIMAX_API_KEY` |
| 图片 | Seedream、GLM-Image、MiniMax Image | `ARK_API_KEY` / `ZHIPU_API_KEY` / `MINIMAX_API_KEY` |
| 视频 | Seedance、MiniMax H3、万相 | `ARK_API_KEY` / `MINIMAX_API_KEY` / `DASHSCOPE_API_KEY` |
| 语音 | MiniMax Speech、Qwen3-TTS、CosyVoice | `MINIMAX_API_KEY` / `DASHSCOPE_API_KEY` |
| 联网检索 | Tavily | `TAVILY_API_KEY` |

模型可用性、规格与价格以你的供应商账号为准。配置报价为 `0` 表示未报价，真实模式拒绝调用；自动选择比较配置单价，不代表实时价格或质量排名。项目预算是费用预留估值，实际费用以供应商账单为准；聊天文本费用独立记录，不受制作预算上限约束。

真实适配不等于所有模型组合均已完成付费验证。支持范围、配置示例与能力限制见 [模型说明](docs/models.md) 和 [联网搜索](docs/web-search.md)。

## API 与 CLI 示例

服务运行后，用仓库示例创建项目：

```bash
curl --fail-with-body -sS http://127.0.0.1:8000/api/projects \
  -H 'Content-Type: application/json' \
  --data-binary @examples/brief.json
```

复制响应中的项目 `id`，在 CLI 中提交剧本任务并查看状态：

```bash
.venv/bin/thinkreel-video submit PROJECT_ID --stage script --key script-v1
.venv/bin/thinkreel-video status PROJECT_ID
```

也可直接使用 `.venv/bin/thinkreel-video create --brief examples/brief.json` 创建项目。业务接口使用 **POST**，请求字段采用 `Title`、`Stage`、`EpisodeNumbers` 等大驼峰；提交任务需 `Idempotency-Key`。

启用 `API_TOKEN` 后，curl 增加 `Authorization: Bearer ...` 请求头，CLI 在子命令前增加 `--token ...`；工作室通过连接设置输入凭证。完整确认、制作、恢复和下载接口见 [API 文档](docs/api.md)。

## 架构与运行边界

```mermaid
flowchart TD
    UI["React 工作室 / CLI"] --> API["FastAPI · API / SSE"]
    API --> AG["DeepAgents · LangChain / LangGraph"]
    API --> SVC["制作 Service · 单 Worker"]
    AG --> SVC
    SVC --> P["文本 / 图片 / 视频 / 语音供应商"]
    SVC --> FF["FFmpeg"]
    SVC --> DB["项目、任务、费用与媒体清单"]
    AG --> MEM["会话、记忆与图检查点"]
    DB --> LOCAL["SQLite + 本地媒体（默认）"]
    DB --> CLOUD["MySQL/RDS + OpenSearch + 对象存储（可选）"]
```

当前面向**单实例、单 Uvicorn Worker** 的制作工作室，不是多租户托管平台。默认数据目录是 `data/`，云端部署也须备份数据库、正文、图检查点、工作区与媒体。恢复机制减少重复提交，但无法保证供应商在所有网络故障下绝对只计费一次。

更细的职责、调用链与云存储约束见 [架构说明](docs/architecture.md) 和 [存储说明](docs/storage.md)。

## 文档

以下深入文档目前主要为中文；英文入门见 [English README](README.en.md)。

| 文档 | 内容 |
| --- | --- |
| [安装与部署](docs/deployment.md) | 环境、Docker、wheel、启动与恢复 |
| [模型配置](docs/models.md) | 模型目录、规格、报价与语音方案 |
| [制作 API](docs/api.md) | 项目、确认、任务、恢复、媒体和 SSE |
| [制作架构](docs/architecture.md) | Agent、Service、Worker 与制作链路 |
| [创作质量](docs/creative-quality.md) / [交付质量](docs/quality-delivery.md) | 审稿、修订、技术检查与修复 |
| [存储](docs/storage.md) / [数据库字段](docs/database-fields.md) | 本地与云端持久化、备份边界 |
| [脚本](scripts/README.md) / [依赖](docs/dependencies.md) | 开发入口与版本管理 |
| [贡献指南](CONTRIBUTING.md) | 开发检查、贡献许可与 CLA |
| [许可说明](docs/licensing.md) | AGPL、商业授权与第三方边界 |
| [作者声明与侵权线索](docs/ip-protection.md) | SPDX 文件声明、交付追溯与技术检测边界 |
| [作者](AUTHORS.md) | 项目作者署名、联系方式与第三方作者说明 |

## 开源与商业授权

自有代码公开版本按 **AGPL-3.0-only** 提供。你可以学习、修改、商业使用和收费分发；分发受覆盖的作品须履行对应源码及同许可义务，运行修改版网络服务须按第 13 条向交互用户提供对应源码获取机会。

需要闭源集成或不履行适用 AGPL 义务的部署、分发方案，可通过 [GitHub Issue](https://github.com/ThinkReel/thinkreel/issues) 联系维护者商议独立商业授权，具体范围以有效订单为准。普通生成视频不自动继承代码许可证，仍须遵守模型、素材和第三方内容的权利要求。

AGPL 允许商业使用、合法 fork 与转售；它保护源码开放义务，**不全面禁止竞争或转售**。已合规授予的公开许可不能被之后的商业条款追溯撤销。项目名称和标识不因代码许可自动授予商标权。

完整条款见 [LICENSE](LICENSE)、[独立商业 EULA](LICENSE.commercial.md)、[第三方声明](THIRD_PARTY_NOTICES.md) 和 [许可说明](docs/licensing.md)。欢迎通过 Issue 和 PR 参与；代码与文档贡献合并前需明确接受 [CLA](CLA.md)，贡献者保留版权。
