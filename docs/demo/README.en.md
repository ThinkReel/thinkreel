# English workflow demo

The 120-second English capability animation follows **The Last Light**, a fictional story about a clockmaker repairing a lamp for his daughter at sea. All visible labels, narration and captions are English. Original geometric illustrations and animated screens explain the production workflow; they do not represent provider output, a paid model run or live studio screenshots.

| File | Purpose |
| --- | --- |
| `index.en.html`, `workflow.en.js`, `player.css` | English interactive player and deterministic timeline |
| `workflow.en.mp4` | 1920 × 1080 English demo with narration, music and captions |
| `soundtrack.en.m4a` | English narration and synthesized music for the player |
| `workflow.en.srt` | English chapter narration with timestamps |
| `../assets/workflow-preview-en.gif` | Inline animated preview for the English README |
| `../assets/reference-review-en.png`, `../assets/storyboard-en.png` | English animation frames |

```bash
python3 -m http.server 8090 --bind 127.0.0.1 --directory docs/demo
```

Open <http://127.0.0.1:8090/index.en.html>. The player supports play, pause, seeking, twelve chapter jumps, mute and fullscreen. Space toggles playback; arrow keys seek five seconds. It makes no model or production API requests. The header also links to the Chinese demo.

To use the actual studio with an English sample, first install dependencies and build the frontend using the [English README](../../README.en.md), then run:

```bash
.venv/bin/python -m scripts.readme_demo --language en
```

Open <http://127.0.0.1:18099/?lang=en> and select **The Last Light · Offline demo**. The isolated sample stops at storyboard approval and is removed on exit.

To reproduce the English animation export on macOS, install the project's `e2e` optional dependencies and Playwright Chromium. The exporter requires an installed English system voice and FFmpeg, and writes full encoding logs under `data/tmp/demo-en/`.

```bash
uv sync --extra e2e
.venv/bin/python -m playwright install chromium
.venv/bin/python -m scripts.render_demo --samples-only
.venv/bin/python -m scripts.render_demo --voice Samantha --fps 12
```

The exporter and player use the same `workflow.en.js` timeline. The twelve chapters cover introduction, ideas, scripts, references, storyboards, prompts, audio, review, generation, recovery, composition and delivery.

Source, original graphics and captions are provided under the root [LICENSE](../../LICENSE). Music is synthesized programmatically. Narration uses the installed macOS Samantha voice; no voice model is bundled, and the project license does not replace system or voice-service terms. The demo includes no real API credentials, customer projects or order details.
