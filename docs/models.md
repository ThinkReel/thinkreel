# 模型能力配置

模型调用日志会输出到启动终端（包括 PyCharm 控制台）和 `DATA_DIR/logs/app.log`；
设置 `LOG_FILE` 时以该路径为准。修改代码后重启服务生效，日志级别为 INFO。
搜索“模型”即可查看聊天代理、子代理、摘要及文本/图片/视频/语音制作调用。

真实调用按同一个 `call_id` 记录“模型开始 → 模型请求发送 → 模型HTTP返回 → 模型返回”；
聊天由 LangChain 回调记录开始和返回，流式输出完成后打印返回日志。
日志包含供应商、模型标识、配置对应版本、耗时、token 用量（供应商提供时）、
文本字符数/工具调用数、图片地址是否返回或音频字节数。示例（字段节选）：

```text
模型开始 {"mode": "real", "operation": "text", "call_id": "…", "model": "…"}
模型HTTP返回 {"call_id": "…", "http_status": 200}
模型返回 {"call_id": "…", "elapsed_ms": 1530, "output_chars": 420, "usage": {"total_tokens": 860}}
```

HTTP 返回仅表示收到响应，“模型返回”表示结果解析完成；失败或取消记录异常类型和耗时，
HTTP/业务错误另有状态码。视频提交返回 `task_id` 和 `submitted`，轮询记录当前状态，
`succeeded` 后下载完成还会打印“模型素材就绪”。“模型模拟返回”及 `mode=mock`
表示模拟数据，“模型缓存命中”表示复用已有结果。日志不输出密钥、提示词正文、
模型回复正文、素材地址或供应商错误正文。

`config/studio.yaml` 是模型目录真源，也可由 SQL 配置源提供。Settings 只读取和装配；
`app/model/spec.py` 校验规格，`catalog.py` 选择模型，`providers/` 转换协议。
`POST /api/models` 向页面提供同一目录的可选项，修改目录后重启生效。
模型下拉框展示具体版本，例如 `deepseek-v4.1-flash-1017`、`MiniMax-H3`；
日期版本标识完整保留。官方 DeepSeek API 的 `deepseek-flash` 版本映射按
[官方模型表](https://api-docs.deepseek.com/quick_start/pricing) 于 2026-11-21 核对，
实际请求仍使用 `deepseek-flash`；别名升级后需同步维护映射。
公开目录的 `version` 为显示版本，`model` 为实际调用标识，两者分别保留。
使用方舟 `ep-*` 时，可在 YAML 中通过 `display_version` 指定接入点绑定的版本，
选项和鼠标提示展示该版本；未填写时显示配置名（例如 `seedream-5-flash`）。
实际 API 请求仍发送接入点 ID；更换接入点绑定时需同步维护显示版本。
`seedance-fast` 显示 `doubao-seedance-2-0-fast-260128`，
`seedance-pro` 显示 `doubao-seedance-2-0-260128`；默认目录已移除未使用的 Seedance Mini。
鼠标提示提供完整显示名称及密钥/报价状态。
运行模式单独展示，选择模型不会切换运行模式。
调用模型、API 地址、密钥变量名、能力、请求参数和价格完全相同的目录项，在下拉框合并为一项，
优先保留推荐项；公开目录通过 `aliases` 记录合并的配置 ID，已有会话的选择映射到保留项。
不同渠道、凭证或规格不会仅因显示版本相同而被合并。
增加供应商模型可复用已有 provider；新协议需新增适配器，单纯填写 YAML 不会实现新协议。

文本模型可选 `supports_vision: true`，仅用于已经核实支持 Chat Completions
`image_url` 内容块的接入点，默认 false。系统不根据名称推断视觉能力，也不自动换用另一模型。
启用并选中该模型后，制作链路可审阅真实参考图和成片抽帧，费用记入现有文本账本。
未配置、离线模式或审阅结果不确定时保持 `visual_review=pending`；
抽帧审阅不能替代完整视频观看，具体范围见 [质检与交付](quality-delivery.md)。

已接入阿里万相（2026-11-23 核对北京地域原价），视频模型下拉框提供：

| 目录 ID | 图片参考 | 时长 | 720p 元/秒 | 1080p 元/秒 |
| --- | --- | --- | --- | --- |
| `wan-2.6-i2v-flash` | 单首帧 | 2–15 秒 | 无声 0.15 / 有声 0.30 | 无声 0.25 / 有声 0.50 |
| `wan-2.6-r2v-flash` | 最多 5 张 | 2–10 秒 | 无声 0.15 / 有声 0.30 | 无声 0.25 / 有声 0.50 |
| `wan-2.7-r2v` | 最多 5 张 | 2–15 秒 | 0.60 | 1.00 |

两个 Flash 模型在项目选择原生声音时设置 `parameters.audio=true`；
后期配音或静音时显式设置 false，视频费用按无声档预留，后期配音另计。
例如 720p、10 秒镜头的 Flash 视频预留分别为 3 元和 1.5 元。
2.7 API 没有 audio 开关，也没有无声折扣，始终按完整价格预留；
后期配音可混入原音轨。2.7 即使未选择原生声音，当前导出仍保留生成视频的原音轨；
若要求完全静音，优先选择支持 audio=false 的两个 Flash 模型。
默认视频继续使用 MiniMax H3。

将北京百炼密钥填入 `.env` 的 `DASHSCOPE_API_KEY`，重启后端、刷新页面，
选择上述模型及其支持的 720p / 1080p 制作规格即可。
`WAN_BASE_URL` 留空使用 `https://dashscope.aliyuncs.com/api/v1`；
也可填写 `https://业务空间ID.cn-beijing.maas.aliyuncs.com/api/v1`。
其他地域需同步调整密钥和价格。SQL 配置源需重新导入 YAML 后重启。

```python
from app.config.settings import Settings
from app.domain import Brief
from app.model.providers.factory import create_provider

settings = Settings(mode="mock")
spec = settings.models["wan-2.6-r2v-flash"]
brief = Brief(title="雨夜", source="两位朋友重逢", ratio="16:9",
              resolution="720p", shot_seconds=10, voiceover=False, native_audio=True)
body = create_provider(spec).build_video(
    "character1向character2挥手，两人在雨棚下重逢，固定镜头。",
    ["https://example.com/person1.png", "https://example.com/person2.png"], brief, 10)
assert body["parameters"]["size"] == "1280*720"
assert spec.price_for_resolution("720p", native_audio=False) == 0.15
```

此示例仅构造请求，不发起付费调用。制作链路为：
已确认素材 → 人物主参考优先排序 → 2.6 `characterN` / 2.7 `图N` 与素材名称绑定 →
费用预留及 submitting 存档 → 异步 POST → 保存 task_id → GET 查询 → 下载归档。
首帧模型的输出比例随首帧图，参考模型按项目画幅传尺寸或 ratio。
UNKNOWN（包括超过 24 小时查询期）保留待核实状态，不自动重新付费；
失败与取消可沿用原有核实、显式重试流程。

本次接入图片参考及原生声音生成；参考视频、上传音频、音色克隆和 2.7
首帧联合参考尚未接入。R2V 每张人物参考应只含一个人物；实际一致性仍需审阅。

参考容量在分镜规划、保存、确认及提示词准备时共用同一约束。单首帧仅容纳一个人物参考；
明确选择视频模型时，所有新视频请求都使用该模型，不会因参考容量不足自动换用其他模型。
仅在未指定视频模型的默认选择路径中，多人镜头允许自动适配同供应商、同地址与凭证来源、单价不增加且支持项目画幅、时长、
分辨率和声音方案的模型，例如 10 秒 720p 的万相 2.6 I2V 可适配同价 R2V。
项目模型偏好保持不变，实际模型保存在镜头请求中，适配原因写入进度记录。
无兼容模型时先自动调整为单人反打、动作或道具镜头，最多两轮；不允许只删除参考却保留
原多人画面。旧项目续做和「优化并继续」也会先修复拍法并重建提示词，再调用配音和视频。
已提交视频不自动换模型，失败保留原稿，原生台词及说话人物不得删改。
离线验证：`.venv/bin/python -m scripts.verify_reference_capabilities`，不调用付费供应商。
当前没有输入视频费用；后续增加视频参考时必须预留输入视频时长费用。
2.6 I2V 与 2.7 关闭供应商提示词扩写，2.6 R2V 指定单镜头，遵循已确认分镜。
官方依据：[I2V 协议](https://help.aliyun.com/zh/model-studio/image-to-video-api-reference)、
[2.6 R2V 协议](https://help.aliyun.com/zh/model-studio/legacy-wan-reference-to-video-api-reference)、
[2.7 R2V 协议](https://help.aliyun.com/zh/model-studio/wan-video-to-video-api-reference)、
[I2V Flash 价格](https://help.aliyun.com/zh/model-studio/wan2-6-i2v-flash)、
[R2V Flash 价格](https://help.aliyun.com/zh/model-studio/wan2-6-r2v-flash)、
[2.7 R2V 价格](https://help.aliyun.com/zh/model-studio/wan2-7-r2v)。

默认选择已按 2026-11-19 的官方目录与价格核对：

| 能力 | 默认目录 ID | 实际调用模型 | 选择理由与预算 |
| --- | --- | --- | --- |
| 文本 | `deepseek` | `deepseek-v4-1-flash-261017` | 方舟最新日期版 V4.1 Flash；输入/输出统一按高峰输出价 8 元/百万 token 保守预留 |
| 图片 | `seedream-5-flash` | `doubao-seedream-5-0-flash-260915` | 支持多参考图与精准编辑，2K，0.12 元/张，兼顾效果、速度和成本 |
| 视频 | `minimax-h3` | `MiniMax-H3` | 默认 768P，4–15 秒，支持首帧参考与原生声音；768P 按 0.50 元/秒、2K 按 0.80 元/秒预留 |

默认文本、图片使用 `ARK_API_KEY`，默认视频 MiniMax H3 使用 `MINIMAX_API_KEY`。
新建项目默认采用 H3 支持的 `768P`、10 秒镜头；前端按所选视频模型的能力初始化分辨率。
已有会话保留其制作规格。已有 Seedance Mini 的 720p 项目如需切换到 H3 768P，请新建会话。
仅有 `DEEPSEEK_API_KEY` 时，文本自动回退到
`deepseek-direct`，或显式选择它；官方直连要求模型名为 `deepseek-flash`，
当前对应 DeepSeek-V4.1-Flash-1017，不能将方舟日期版 ID 直接传给 DeepSeek。
普通聊天默认关闭思考模式，以兼容当前工具消息链路。后台剧本生成（含全剧规划）和实质修订
单独使用 `script_thinking` / `script_max_tokens`。
默认 `deepseek` 与 `deepseek-direct` 启用深度推理，输出上限 393,216 token（384K）；
额度由思考内容与最终正文共用，原 16,384 token 在自动修订时容易耗尽。
模型配置允许最高 393,216 token，实际设置应符合所接模型和网关的输出能力。
普通聊天仍为非思考模式、8,192 token。长文整理、素材挖掘、分镜、分镜审稿、
视频提示词和旁白修订继续使用原有文本设置，不自动开启推理。
剧本独立审稿使用普通模式：首审基础额度 12,288 token，修改后复审 8,192 token，
已收到无效或截断响应的格式恢复 16,384 token。待复核方向较多时按
`max(基础额度, 4096 + 方向数 × 320)` 扩展，实际不超过该模型配置的剧本或普通输出上限。
仅已显式配置 thinking 协议的模型发送 disabled；其他模型不新增不支持的请求字段。
复审保留完整剧本，逐项核对修改、已解决问题的回归和全稿严重问题，不反复生成三维审美总评。
推理调用等待上限为 600 秒，普通制作调用仍为 180 秒；超时不自动重复提交。
其他文本模型未配置剧本参数时沿用自身设置；只有确认模型支持 `thinking.type` 协议后才设置 enabled。
后期配音默认选择 MiniMax `speech-2.8-hd`（目录 ID `minimax-speech-hd`），
默认声线为「沉稳高管」`Chinese (Mandarin)_Reliable_Executive`，使用已有 `MINIMAX_API_KEY`。
2026-11-27 核对官方按量报价为 3.5 元/万计费字符，其中 1 个汉字计 2 个字符；
配置 `unit_price: 0.7` 元/千文本字符作为保守预算，1,000 个汉字约预留 0.7 元，
150 个汉字约预留 0.105 元。实际费用以供应商账单为准。
HD 作为偏重成片质量的默认方案；音色喜好仍需试听，配置及目录查询不代表已做音质盲测。
原 `minimax-speech` 保留 Turbo 作为速度与成本优先的选项；`MINIMAX_SPEECH_MODEL`
只覆盖这一目录项，不覆盖新的 HD 默认项，后者可通过 `MINIMAX_SPEECH_HD_MODEL` 显式覆盖。
重启后新对话选中 HD；已有项目或会话显式指定的模型、音色不会自动改写或触发收费重生成。

可切换的配音配置如下；尚未执行付费试听对比：

| 目录 ID | 协议 / 音色 | 预算元/千文本字符 | 启用条件 |
| --- | --- | --- | --- |
| `minimax-speech-hd`（默认） | MiniMax T2A / 沉稳高管 | 0.7 | 复用 MINIMAX_API_KEY |
| `minimax-speech` | MiniMax T2A / 青涩青年 | 0.4 | 复用 MINIMAX_API_KEY；速度与成本优先 |
| `qwen3-tts-flash` | 百炼非流式 HTTP / Cherry | 0.08 | 北京 DASHSCOPE_API_KEY；单段 ≤600 字符 |
| `cosyvoice-v3-flash` | 百炼 SpeechSynthesizer HTTP / longanyang | 0.2（保守） | 北京密钥及 DASHSCOPE_COSYVOICE_BASE_URL 业务空间根地址 |

MiniMax HD 官方为 3.5 元/万计费字符，汉字双计；
[Qwen3-TTS Flash](https://help.aliyun.com/en/model-studio/qwen3-tts-flash) 为 0.8 元/万字符，
[CosyVoice v3 Flash](https://help.aliyun.com/zh/model-studio/cosyvoice-v3-flash) 为 1 元/万计费字符。
协议参考：[Qwen HTTP](https://help.aliyun.com/zh/model-studio/qwen-tts-api)、
[CosyVoice HTTP](https://help.aliyun.com/zh/model-studio/cosyvoice-tts-http-api)。
Qwen 固定 24kHz 单声道 WAV，speed/vol/pitch 仅接受默认值；`speech_language` 默认 Auto，
中文项目可配置 Chinese。CosyVoice 将 speed/vol/pitch 转为 rate/volume/音调倍率，支持 `speech_instructions`。
显式设置 `voice_id` 必须属于所选模型，不能把 MiniMax 音色传给 Qwen 或 CosyVoice。

MiniMax 两个目录项共用中文及英文音色列表：从 2026-11-27 官方 `POST /v1/get_voice`
（`voice_type: all`）返回的 327 种系统音色中，保留 64 种中文及 16 种英文音色。
中文包含普通话、粤语及旧版声线，英文包含角色声线；其他语言不进入可选列表。
现有六项排列在列表开头，默认音色保持不变；音色名称使用官方返回的 `voice_name`。
`voice_names` 仅用于显示和选择说明，实际请求仍发送原始 `voice_id`，含空格的编号需完整保留。
原来的青涩青年音色保留，已有项目仍能复用已生成的音频。

已有成片可直接说：

> 把当前项目配音切换为 MiniMax HD 的沉稳高管男声，保留画面、台词、背景音乐和字幕，重新配音并合成。

Agent 查询音色目录后调用 `configure_narration_voice`，再提交 `edit`；
该操作会产生新的配音费用，但不会重做视频或创建项目。只改变默认配置不会自动执行这一步。
新建后期配音项目可显式设置 `model_overrides: {"speech":"minimax-speech-hd"}`，
或改为上述 Qwen/CosyVoice 目录 ID，并将 `voice_id` 留空以使用对应默认音色。
音频设置、语言和指令都计入输入指纹，不能复用另一套配置的旧配音。
百炼 URL 结果在供应商返回后先存档，再通过媒体下载器做 GET；下载失败续跑仅恢复音频，
不会再次提交 TTS，签名 URL 过期后需显式处理。

只读检查当前机器模型凭证是否齐全及同一组台词预算（不输出密钥，不发付费请求）：

```bash
.venv/bin/python -m scripts.inspect_audio_models
```

质量比较需对同一台词、语言、说话窗口分别试听，核对漏词、专名数字读法、情绪和停顿。
上述预算和配置检查不能证明音质优劣；原生视频对白问题还需检查视频模型，TTS 更换不会替换其原音轨。

```mermaid
flowchart LR
  A[项目 speech 模型选择] --> B[预算与输入指纹]
  B --> C[MiniMax / Qwen / CosyVoice HTTP]
  C --> D[保存音频或远程结果]
  D --> E[本地实测 / 最多15%调速]
  E --> F[同源字幕 / 按集合成]
  E --> G[本镜待优化 / 其他集继续]
```

来源：[DeepSeek 价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)、
[方舟发布公告](https://ark.volcengine.com/region:cn-beijing/docs/model-release-announcement)、
[方舟价格](https://ark.volcengine.com/region:cn-beijing/docs/model-pricing)、
[Seedream 5.0 Flash](https://ark.volcengine.com/region:cn-beijing/model/detail?Id=doubao-seedream-5-0-flash)、
[Seedance 2.0 Mini](https://ark.volcengine.com/region:cn-beijing/model/detail?Id=doubao-seedance-2-0-mini)、
[MiniMax API 价格](https://platform.minimaxi.com/docs/guides/pricing-paygo)。
单价用于本地预算，实际账单取决于账号和请求规格；未执行付费效果对比。

默认偏好集中维护，聊天与制作共用，模型选项通过“推荐”标记默认项：

```yaml
default_models:
  text: deepseek
  image: seedream-5-flash
  video: minimax-h3
  speech: minimax-speech-hd
```

新建对话会直接选中可用的默认模型；未配置默认偏好的类别按后端相同的单价排序选择。
制作参数只展示所选模型的能力。切换模型时立即同步会话和当前项目的模型选择；
原分辨率不受新模型支持时优先使用 720p，否则使用该模型的首个可用分辨率。
未提交的视频请求在生成前按新模型、镜头实际时长及当前规格重新构建；已完成视频继续复用，
已提交任务按原模型查询，确认失败且获准重新生成后使用当前选择。
模型选择框固定标注文本、图片、视频、音频，不提供“自动”选项。
已有会话的显式选择保持不变；历史自动选择按当前规格解析为具体模型，发送时提交其模型 ID。
已有项目的剧情、画幅、镜头时长和声音方案不会因模型切换而改变；不兼容时需调整方案，
不会自动换成其他模型。保存失败时制作入口会停止提交，避免继续使用旧模型。
真实模式下未配置密钥或报价的模型不会自动选中。

数据库配置源也保存 `default_models`，导入脚本会一并更新；旧数据库目录未设置该字段时
保持最低价规则。推荐 ID 必须存在且与能力类型一致，错误配置在启动时拒绝。

| 字段 | 用途与约束 |
| --- | --- |
| `base_url` | 模型直接使用的 HTTPS API 根地址；可用完整环境变量占位符 |
| `key_env` | API 密钥所在的环境变量名，例如 ARK_API_KEY；不是密钥值，可用占位符选择变量名 |
| `model` / `model_env` | 供应商模型名；model_env 有值时优先，支持账号 ep-* 接入点 |
| `display_version` | 可选，接入点绑定的模型版本，仅在 model 为 ep-* 时用于版本显示和日志；不改变调用标识 |
| `kind` / `provider` | text/openai、image/glm或seedream或minimax-image、video/seedance或minimax-video、speech/minimax或qwen-tts或cosyvoice |
| `required_env` | 除密钥以外的必填接入环境变量；未填不会标记为已配置 |
| `unit_price` | 配置预算单价，0 为未报价，real 模式拒绝调用 |
| `billing` | 可选实际用量单价；绑定 host 与 model_version，提交时保存快照，换供应商或版本后不沿用旧报价 |
| `unit_prices_by_resolution` | 可选视频分辨率 → 元/秒单价；预算优先采用当前分辨率价格，未配置时使用 unit_price |
| `silent_unit_prices_by_resolution` | 可选无声视频分辨率 → 元/秒单价；仅未启用原生声音时采用，后期配音另外预留 |
| `aspect_ratios` | 可选 9:16、16:9、1:1，图片和视频共同过滤 |
| `durations` / `resolutions` | 视频实际支持的秒数与分辨率字符串；目录可扩展，非固定 15 秒上限 |
| `image_size` | 默认固定尺寸或默认 size_profiles 档位名 |
| `sizes_by_ratio` | 无固定尺寸时按画幅映射；GLM 同时配置 image_size 时固定尺寸优先 |
| `size_profiles` | 档位名 → 画幅 → 供应商尺寸，请求 ImageSize 显式选择 |
| `max_reference_images` | 参考图上限；GLM 为 0，MiniMax 人物协议最多 1，实际供应商限制不可放宽 |
| `reference_mode` | 视频 first_frame / reference_images |
| `native_audio` | 视频是否支持原生声音；项目 NativeAudio 与 Voiceover 不能同时 true |
| `voice_id` / `voice_ids` | 默认音色及可选列表；默认值须包含在非空列表中 |
| `voice_setting` | speed、vol、pitch，采用当前 MiniMax 协议 |
| `audio_setting` | sample_rate、bitrate、format（mp3/wav/flac）、channel（1/2） |
| `max_speech_chars` | 单次配音字符上限 |
| `max_tokens` / `max_prompt_chars` / `temperature` | 文本/提示词请求限制与采样参数 |
| `thinking` | 可选 enabled/disabled；文本请求传入 thinking.type，不配置时保留供应商默认 |
| `script_thinking` | 可选 enabled/disabled，仅后台剧本生成及实质修订覆盖 thinking；独立审稿/复审使用普通模式 |
| `script_max_tokens` | 可选 1024–393216，剧本生成/修订输出额度；未配置沿用 max_tokens，默认 DeepSeek 为 393216；审稿独立有界额度不超过该配置上限 |
| `storyboard_max_tokens` | 可选 1024–393216，分镜创作及结构修复输出额度；未配置沿用 max_tokens，默认 DeepSeek 为 32768；批次按额度限制且至多 8 镜 |

制作预算采用“先预留、收到用量后结算”。界面显示“已核算”与“待核算预估”，
分别代表按返回用量计算的金额和仍保留的估值；两者之和为当前预计占用。
结算记录只追加，不改写原预留；轮询、缓存复用和下载重试不会重复收费。
制作预估不是花费上限，实际用量超过预估时账本仍记录完整核算金额，不因此拦截继续制作。
“按当前模型重做片段/本集”创建视频新版本，仅新增片段使用所选模型与分辨率；
原项目的作品和费用保持不变。新版本复用有效配音，单独记录重做新增费用。

当前用量核算配置（人民币，2026-11-27 核对）：

| 模型 | 用量字段与单价 |
| --- | --- |
| 方舟 DeepSeek V4.1 Flash | `prompt_tokens` 输入 2 元/百万、缓存命中 0.04 元/百万；`completion_tokens` 输出 8 元/百万，非高峰乘 0.5 |
| Seedance 2.0 Fast | `usage.completion_tokens`，480p/720p 为 37 元/百万 |
| Seedance 2.0 标准版 | `usage.completion_tokens`，480p/720p 为 46、1080p 为 51、4k 为 26 元/百万 |
| MiniMax Turbo / HD | `extra_info.usage_characters`，0.2 / 0.35 元/千计费字符；不使用 `word_count` |
| Qwen3 TTS / CosyVoice v3 Flash | `usage.characters`，0.08 / 0.1 元/千计费字符 |

Seedance 当前只输入参考图片，上述为无输入视频单价；官方明确不收费的失败任务释放预留。
POST 超时、缺失用量、没有提交时价格快照的历史请求保留原预留，不推断为免费。
图片按每张配置价预留；没有用量报价的其他模型继续显示估值。
DeepSeek 直连的官方文档以美元报价，未配置人民币换算费率时仅按实际 token 和 `unit_price` 估算，
不会套用方舟报价。`billing.host/model_version` 必须与实际配置匹配，`ep-*` 通过
`display_version` 指明绑定版本；变更接入点绑定版本时须同步更新这两个版本字段。

方舟非高峰以请求提交时间判断：工作日 UTC 01–04、06–10 为高峰，其他时段为非高峰；
节假日未自动识别，跨时段请求及账号折扣可能与账单不同。最终费用以供应商账单为准。
价格来源：[方舟](https://docs.volcengine.com/docs/ark/model-pricing?lang=zh)、
[MiniMax](https://platform.minimaxi.com/docs/api-reference/speech-t2a-http.md)、
[DeepSeek 直连](https://api-docs.deepseek.com/quick_start/pricing)。

```mermaid
flowchart LR
  A[检查预算] --> B[保存预留与价格快照]
  B --> C[供应商生成]
  C --> D[保存返回用量]
  D --> E[追加结算与释放差额]
  E --> F[下载与制作]
  C --> G[结果未知：保留预留]
```

离线验证（伪供应商 + 真实 SQL，不产生费用）：

```bash
.venv/bin/python -m scripts.verify_budget_settlement
```

剧本任务采用局部模型副本，不修改共享目录或聊天模型。输出额度计入预算预留，为推理与正文留余量，
输出按 token 上限预留，不再把已经是 token 数的额度乘以字符估算系数。
收到供应商用量后会追加结算记录，释放未使用的输出额度；推理 token 已包含在 completion_tokens，
不重复加算。任务日志记录 `text_task/thinking/max_tokens`，不记录思考正文。
例如默认 DeepSeek 条目中的任务设置：

```yaml
thinking: disabled
max_tokens: 8192
script_thinking: enabled
script_max_tokens: 393216
```

剧本缓存区分实际推理模式、输出额度和模型参数，切换模式不会把普通生成结果当成深度推理结果；
同模式复用原缓存。若同一输入有结果未确认的旧 POST，会先阻止新请求；格式错误仍保留原响应供本地恢复。
剧本阶段续跑时，若只有输出额度发生变化，会复用相同输入、模型和推理设置的完整首稿。
已有可用稿件时，审稿、修订或复审的截断响应保存为待处理记录，继续使用最近的完整稿件；
首次创作截断仍失败，不能把不完整响应当成有效剧本。未知 POST、预算或其他调用错误仍正常报错。
SQL 配置源沿用相同字段，使用数据库目录时需重新导入更新后的 YAML 再重启。
离线验证：`.venv/bin/python -m scripts.verify_script_reasoning`，覆盖请求参数、审稿修订、
普通任务与并行项目隔离、预算、缓存及未知 POST 保护；不调用真实付费模型。

审稿 `CreativeReview.issues[].category` 支持 `editorial/timing/identity/execution/continuity`；
`continuity` 表示跨镜头动作、空间或道具连续性冲突。例如上一镜将琵琶放在殿内，
下一镜换到殿外却直接拿在手上，应提出转移动作的修订，而不是因分类不在枚举中拒绝整份审稿。
已知分类去除首尾空白并统一小写，未知分类、无效严重度及缺少修订建议仍严格校验。
枚举错误提示会显示具体字段及短枚举值，不输出剧本正文。
扩展分类后的提示词兼容此前相同审阅内容的缓存身份：已保存的格式失败响应先本地重解析，
完整审稿直接复用；旧的未知 POST 即使改变输出额度也不会隐式重发。重启后在原项目继续制作，
无需为这份已保存的审稿结果再次请求模型，后续尚未完成的创作或修订仍按原流程执行。
离线验证：`.venv/bin/python -m scripts.verify_speech_plan_regression --only verify_creative_review_recovery --only verify_production_preflight`。

选择顺序为显式 `ModelOverrides` → 满足画幅/尺寸/时长/音频/音色 → real 密钥与正数报价
→ 可用的 `default_models` 推荐项 → 最低配置单价（同价按目录 ID 排序）。
显式选择不可用时会报错；仅自动模式会在推荐项缺密钥、缺报价或不支持制作规格时回退。
未配置默认偏好的目录沿用最低价规则。推荐基于官方能力定位，不是实时价格或自动效果评分。
图片尺寸依次为请求 ImageSize 指定档位、默认 image_size 指向档位、固定 image_size、
sizes_by_ratio；缺少该画幅映射会在调用供应商前拒绝。
旧 Seedream `image_size: 2K` 可自动获得兼容映射，新目录应显式填写映射。

每个模型直接包含 API 地址、密钥变量名和供应商模型标识，无需 `connection` 或接入点别名。
单个模型配置即可看清请求发往哪里、使用哪份凭证，多个模型仍可共享同一个密钥环境变量。
模型名可以从 `.env` 或 PyCharm 环境变量覆盖，未设置或留空时使用 YAML 默认值；
YAML 和数据库配置源遵循同一规则。例如：

```yaml
models:
  seedance-fast:
    kind: video
    provider: seedance
    base_url: https://ark.cn-beijing.volces.com/api/v3
    key_env: ARK_API_KEY
    model: "${SEEDANCE_FAST_MODEL:-doubao-seedance-1-0-lite-i2v-250428}"
    unit_price: 0  # 未报价；真实调用前按账号实际报价填写
```

方舟真实的 `ep-*` 推理接入点 ID 直接填入模型覆盖变量，原样进入 API 请求的 `model` 字段：

```bash
SEEDANCE_FAST_MODEL=ep-your-endpoint-id
```

调用链为：YAML / SQL 中的单个模型配置 → Settings 解析环境变量 →
ModelSpec 校验 → Provider 向 `base_url` 发出请求，使用 `key_env` 指定的密钥，
请求体中的 `model` 为解析后的模型名或 `ep-*` ID。

DeepSeek 官方直连可直接选择目录中的 `deepseek-direct`。保留 `deepseek` 目录 ID
切换直连时，其 `base_url`、`key_env` 已预留占位符，可配套设置：

```bash
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_KEY_ENV=DEEPSEEK_API_KEY
DEEPSEEK_MODEL=deepseek-flash
# 同时配置 DEEPSEEK_API_KEY
```

其他模型也可以直接修改各自的 `base_url`、`key_env`，或为这两个字段配置
`${NAME:-默认值}` 占位符；更换地址时需确认目标供应商支持相应协议和模型。
`key_env` 占位符的结果必须是密钥变量名，例如 `DEEPSEEK_API_KEY`，而不是密钥本身。

所有模型覆盖变量列在 `.env.example`，默认命名为
`<目录ID大写，下划线替代符号>_MODEL`，例如 `MINIMAX_H3_MODEL`。
`model` 使用占位符时，以占位符指定的变量及默认值为准；
使用普通字符串时，非空的 `model_env` 指定变量（未指定则使用默认命名）覆盖该字符串。
修改后重启服务生效；相同目录 ID 在前端继续有效，模型名显示覆盖后的实际值。

旧配置迁移：将 `endpoints` 中对应的 `base_url`、`key_env` 移入每个模型，
删除 `endpoint_id`、`endpoint_id_env` 和 `.env` / PyCharm 中的 `*_ENDPOINT_ID`。
误填在旧环境变量中的 `ep-*` ID 应移到对应的 `*_MODEL`。
数据库配置源需重新运行导入脚本；SQL 原有 `endpoints` 列保留，新导入写入空对象，
应用不再读取该列，无需修改数据库表结构。

下面片段可替换默认目录中的 seedream-4 项，尺寸值应按账号实际支持能力填写：

```yaml
models:
  seedream-4:
    base_url: https://ark.cn-beijing.volces.com/api/v3
    key_env: ARK_API_KEY
    kind: image
    provider: seedream
    model: doubao-seedream-4-0-250828
    unit_price: 0
    aspect_ratios: ["9:16", "16:9", "1:1"]
    image_size: 2K
    max_reference_images: 4
    size_profiles:
      2K:
        "9:16": "1536x2732"
        "16:9": "2732x1536"
        "1:1": "2048x2048"
```

在默认 mock 模式运行：

```bash
curl -sS http://127.0.0.1:8000/api/models -H 'Content-Type: application/json' -d '{}'
curl -sS http://127.0.0.1:8000/api/projects \
  -H 'Content-Type: application/json' \
  -d '{"Title":"画幅示例","Source":"雨夜，一位钟表匠点灯等女儿回家。","Episodes":1,"EpisodeSeconds":20,"ShotSeconds":5,"Ratio":"16:9","Resolution":"720p","ImageSize":"2K","Voiceover":false,"ModelOverrides":{"image":"seedream-4","video":"seedance-fast"}}'
```

若启用 API_TOKEN，两个请求都加 Bearer 头。项目创建前验证所有所需模型；
已有项目规格不可变，切换模型也须满足既有规格且无正在执行的任务。
尚无项目时可以仅配置文本模型聊天，其他模型在创建制作项目时检查实际可用性。
配置的音频格式用于供应商请求和落盘扩展名，静音项目不提交语音模型。

`scripts/verify_capabilities_events.py` 验证自定义图片档位、参考上限、20 秒视频规格和配音参数。
配置通过不代表供应商接受该尺寸/时长，真实账号权限与协议仍需部署时核实。

Seedance 的真人信息检查与图片是否“像动画”不是同一件事。写实项目的参考图优化保持
摄影风格，不强制改为插画。根据[火山官方人像指南](https://console.volcengine.com/ark/region:cn-beijing/docs/seedance-portrait-asset-guide)，
Seedream 5.0 Flash 在模型目录中的配置名为 `seedream-5-flash`，环境变量为
`SEEDREAM_5_FLASH_MODEL`，密钥使用 `ARK_API_KEY`。可填写官方模型 ID，
或已开通且绑定同一版本的 `ep-*` 接入点。目录已配置
`display_version: doubao-seedream-5-0-flash-260915`，供界面展示底层版本与人像来源校验使用；
它不验证账号是否开通模型，也不改变实际请求中的接入点。若接入点绑定其他版本，
必须同步修改该声明与模型能力配置。修改后重启后端并刷新页面。

Seedance 2.0 可使用同账号近 30 天的 Seedream 5.0 pro/flash **原始文生图**产物，
或平台预置／已授权人像资产。图生图、跨账号、过期或二次编辑产物不自动视为可信输入。

系统生成图片时保存真实版本、来源时间、文生图标记、原始地址与内容校验值；
满足同账号、期限和原始文件条件时直接传递原始产物地址。账号凭证摘要不向界面公开。
原始 TOS 签名即将过期时，校验本地原始文件与归档后使用新的归档访问地址，不重编码图片。
旧记录没有来源证据时不补造可信标记。可在镜头面板重新优化，或填入当前视频账号可用的
`asset://asset-…`。输入来源符合要求也不代表输出审核必然通过，真实供应商审核需实际调用验证。
