# Studio screenshots / 工作室截图

`studio-references-{en,zh}.png`, `studio-storyboard-{en,zh}.png` and
`studio-delivery-{en,zh}.png` are screenshots of the running ThinkReel frontend,
captured with Chinese and English interface settings. Both sets show the same
Chinese real-model project “三日凌空（含旁白版）” (Three Suns, with narration).
The current frontend was served against an isolated snapshot of existing project
data, without starting a production Worker or submitting model jobs. Captures use
a 1100 × 1100 viewport (1100 × 1400 for storyboards), cropped to the 900-pixel-wide
production area to omit the conversation sidebar. They show the separate reference section, storyboard
workspace and full-width episode delivery.

The project has 13 approved reference assets, six completed shots and one composed
60-second portrait episode. Reference images and video frames are actual saved
model outputs; English UI screenshots preserve the original Chinese story text.
Images were captured after loading, and the delivery video was decoded and paused
during playback. The `workflow-preview*.gif`, `reference-review*.png` and
`storyboard*.png` assets are separate frames from the illustrative capability
animation described in [the demo notes](../demo/README.en.md).

To explore a separate offline sample without model credentials after installing
dependencies and building the frontend, run from the repository root:

```bash
.venv/bin/python -m scripts.readme_demo --language en
```

Open <http://127.0.0.1:18099/?lang=en>, select **The Last Light · Offline demo**,
approve episode 1's storyboard and continue, then approve episode 2's storyboard
and continue again. Exit with `Ctrl+C` to remove the temporary project. Use
`--language zh` and `?lang=zh` for the Chinese sample, or `--port` to change ports.

中文与英文截图均来自当前真实项目「三日凌空（含旁白版）」，展示 13 项已确认
参考素材、6 个镜头及一集 60 秒竖屏成片。截图保留真实界面与已有模型产物。
上述离线示例是另一项目：参考图只生成记录，视频为测试画面，旁白为静音。
运行 `--language zh`，访问 `?lang=zh` 并选择「最后一盏灯 · 离线演示」即可
体验；退出后自动删除临时项目。

## Community QR codes / 学习与交流二维码

`wechat-official-account.jpg` and `knowledge-planet-invitation.png` are the
original WeChat official account QR image and Knowledge Planet invitation card
provided for the project README. `knowledge-planet-qr.png` crops the complete QR
code and surrounding margin from the invitation card for equal-width display.
The QR patterns and center logos are preserved; the full invitation card remains
available in this directory.
