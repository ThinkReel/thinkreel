# Studio screenshots / 工作室截图

`studio-references-{en,zh}.png`, `studio-storyboard-{en,zh}.png` and
`studio-delivery-{en,zh}.png` are screenshots of the running ThinkReel frontend,
captured with the matching interface and project language. Reference and storyboard
pages use a 1180 × 1000 viewport; delivery uses 860 × 1180 to show both episodes
side by side.
They show reference review, storyboard approval and two-episode delivery.

These are actual application pages using `MODE=mock`: references are offline
records, videos are FFmpeg test patterns and narration is silent. No paid model
output is shown. The `workflow-preview*.gif`, `reference-review*.png` and
`storyboard*.png` assets are separate frames from the illustrative capability
animation described in [the demo notes](../demo/README.en.md).

To explore the screenshot project after installing dependencies and building the
frontend, run from the repository root:

```bash
.venv/bin/python -m scripts.readme_demo --language en
```

Open <http://127.0.0.1:18099/?lang=en>, select **The Last Light · Offline demo**,
approve episode 1's storyboard and continue, then approve episode 2's storyboard
and continue again. Exit with `Ctrl+C` to remove the temporary project. Use
`--language zh` and `?lang=zh` for the Chinese sample, or `--port` to change ports.

中文截图使用同一程序的中文示例，展示真实工作室中的素材审阅、分镜确认和两集
离线成片交付。参考图只生成记录，视频为测试画面，旁白为静音，不能用于评价
真实模型的生成质量。运行 `--language zh`，访问 `?lang=zh` 并选择「最后一盏灯 ·
离线演示」即可体验；退出后自动删除临时项目。

## Community QR codes / 学习与交流二维码

`wechat-official-account.jpg` and `knowledge-planet-invitation.png` are the
original WeChat official account QR image and Knowledge Planet invitation card
provided for the project README. `knowledge-planet-qr.png` crops the complete QR
code and surrounding margin from the invitation card for equal-width display.
The QR patterns and center logos are preserved; the full invitation card remains
available in this directory.
