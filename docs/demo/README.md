# 演示素材

此目录提供现有 ThinkReel 全流程能力动画的可发布版本：120 秒、16:9、中文解说与内嵌字幕。它以虚构的“黄仁勋重回英伟达”故事演绎串联流程，不作为真实新闻陈述。画面为原创程序动画与几何插画，不是供应商生成作品或真实工作室录屏。

| 文件 | 用途 |
| --- | --- |
| `index.html`、`player.css`、`workflow.js` | 本地交互播放器 |
| `soundtrack.m4a` | 播放器使用的声音轨 |
| `workflow.mp4` | 含解说、音乐与字幕的演示视频 |
| `workflow.zh.srt` | 中文字幕文件 |
| `../assets/workflow-cover.png` | 全流程演示封面 |
| `../assets/workflow-preview.gif` | README 内直接播放的 12 秒分镜预览 |
| `../assets/reference-review.png`、`../assets/storyboard.png` | 动画关键帧：素材与分镜，不是工作室截图 |

```bash
python3 -m http.server 8090 --bind 127.0.0.1 --directory docs/demo
```

打开 <http://127.0.0.1:8090>。无需 API 密钥，不调用模型或制作接口。GitHub 展示源码，交互播放需本地 HTTP 服务。

体验实际工作室，先按 [中文 README](../../README.zh.md) 安装并构建前端，然后运行：

```bash
.venv/bin/python -m scripts.readme_demo
```

打开 <http://127.0.0.1:18099/?lang=zh>。示例项目在独立临时目录创建，默认停在分镜确认点；无需密钥，退出后删除临时项目。此命令不是正式部署入口。

动画覆盖十二个章节：开场、创意、剧本、素材、分镜、执行稿、声音、质检、视频生成、恢复、合成、交付。动画只解释能力，不承诺所有故障必然修复、预算估算等于账单或生成效果达到展示水平。

动画源码、原创图形与字幕随公开版本按根目录 [LICENSE](../../LICENSE) 提供。背景音乐由程序合成，解说由 macOS 已安装的 Tingting 语音生成；未捆绑系统语音模型，系统及语音服务的权利与使用条件不由项目许可证替代。人物和第三方名称不构成背书或商标许可。演示输出不包含真实 API 密钥、客户项目或订单资料。
