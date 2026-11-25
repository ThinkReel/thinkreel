# 演示素材 / Demo assets

英文版本使用独立的英文画面、英文解说和字幕，见 [English demo notes](README.en.md)；本地播放器入口为 `index.en.html`。实际工作室支持中英文切换，英文离线示例可运行 `.venv/bin/python -m scripts.readme_demo --language en` 后访问 <http://127.0.0.1:18099/?lang=en>。

此目录提供现有 ThinkReel 全流程能力动画的可发布版本：120 秒、16:9、中文解说与内嵌字幕。它以虚构的“黄仁勋重回英伟达”故事演绎串联流程，不作为真实新闻陈述。画面为原创程序动画与几何插画，不是供应商生成作品或真实工作室录屏。

This directory contains the publishable version of the existing 120-second, 16:9 workflow animation, with Chinese narration and embedded captions. The fictional “Jensen Huang returns to NVIDIA” story is a narrative illustration, not a news claim. Visuals are original programmatic animation and geometric illustrations, not provider-generated work or a live studio recording.

| 文件 / File | 用途 / Purpose |
| --- | --- |
| `index.html`、`player.css`、`workflow.js` | 本地交互播放器 / Local interactive player |
| `soundtrack.m4a` | 播放器使用的声音轨 / Player soundtrack |
| `workflow.mp4` | 含解说、音乐与字幕的演示视频 / Narrated demo with music and captions |
| `workflow.zh.srt` | 中文字幕文件 / Chinese subtitle file |
| `../assets/workflow-cover.png` | 全流程演示封面 / Workflow demo cover |
| `../assets/workflow-preview.gif` | README 内直接播放的 12 秒分镜预览 / 12-second inline storyboard preview |
| `../assets/reference-review.png`、`../assets/storyboard.png` | 动画关键帧：素材与分镜，不是工作室截图 / Animation frames showing references and storyboards, not studio screenshots |

```bash
python3 -m http.server 8090 --bind 127.0.0.1 --directory docs/demo
```

打开 / Open <http://127.0.0.1:8090>。无需 API 密钥，不调用模型或制作接口。GitHub 展示源码，交互播放需本地 HTTP 服务。

No API keys, model calls or production API calls are needed. GitHub displays the source; use a local HTTP server for interactive playback.

体验实际工作室，先按主 README 安装并构建前端，然后运行：

To explore the actual studio, install dependencies and build the frontend as described in the main README, then run:

```bash
.venv/bin/python -m scripts.readme_demo
```

打开 / Open <http://127.0.0.1:18099>。示例项目在独立临时目录创建，默认停在分镜确认点；无需密钥，退出后删除临时项目。此命令不是正式部署入口。

The sample uses a separate temporary directory and stops at storyboard approval. No keys are required; the sample data is removed on exit. This command is not a deployment entry point.

动画覆盖十二个章节：开场、创意、剧本、素材、分镜、执行稿、声音、质检、视频生成、恢复、合成、交付。动画只解释能力，不承诺所有故障必然修复、预算估算等于账单或生成效果达到展示水平。

The twelve chapters cover introduction, ideas, scripts, assets, storyboard, prompts, audio, review, generation, recovery, composition and delivery. The animation illustrates capabilities, without guaranteeing automatic recovery for every failure, exact billing estimates or generated visual quality.

动画源码、原创图形与字幕随公开版本按根目录 [LICENSE](../../LICENSE) 提供。背景音乐由程序合成，解说由 macOS 已安装的 Tingting 语音生成；未捆绑系统语音模型，系统及语音服务的权利与使用条件不由项目许可证替代。人物和第三方名称不构成背书或商标许可。演示输出不包含真实 API 密钥、客户项目或订单资料。

Animation source, original graphics and captions accompany the public version under [LICENSE](../../LICENSE). Music is synthesized programmatically; narration was generated with the installed macOS Tingting voice. No system voice model is bundled, and the project license does not replace system or voice-service terms. Depicted people and third-party names do not imply endorsement or trademark permission. These assets contain no real API credentials, customer projects or order details.
