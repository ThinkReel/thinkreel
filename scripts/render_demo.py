# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""使用 macOS 本地配音与 FFmpeg 导出英文工作流动画。

Export the English workflow animation with local macOS narration and FFmpeg.
"""
import argparse
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import threading

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "docs/demo"
FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def ffmpeg(args, log):
    with log.open("w") as stream:
        subprocess.run([FFMPEG, "-y", "-hide_banner", *map(str, args)],
                       stdout=stream, stderr=stream, check=True)


def audio_duration(path):
    result = subprocess.run([FFMPEG, "-i", str(path), "-f", "null", "-"],
                            capture_output=True, text=True, check=True)
    match = re.search(r"Duration: (\d+):(\d+):([\d.]+)", result.stderr)
    if not match:
        raise RuntimeError(f"No audio duration for {path}")
    h, m, s = map(float, match.groups())
    return h * 3600 + m * 60 + s


def soundtrack(scenes, work, voice):
    files = []
    for scene in scenes:
        script = work / f"voice-{scene['id']}.txt"
        script.write_text(scene["voice"], encoding="utf-8")
        aiff, wav = script.with_suffix(".aiff"), script.with_suffix(".wav")
        with (work / f"say-{scene['id']}.log").open("w") as stream:
            subprocess.run(["say", "-v", voice, "-r", "165", "-f", str(script), "-o", str(aiff)],
                           stdout=stream, stderr=stream, check=True)
        speed = max(1, audio_duration(aiff) / (scene["seconds"] - 0.65))
        filters = []
        while speed > 2:
            filters.append("atempo=2")
            speed /= 2
        filters.extend([f"atempo={speed:.8f}", "adelay=280:all=1",
                        f"apad=whole_dur={scene['seconds']}", f"atrim=duration={scene['seconds']}"])
        ffmpeg(["-i", aiff, "-af", ",".join(filters), "-ar", 48000, "-ac", 2, wav],
               work / f"voice-{scene['id']}.log")
        files.append(wav)
    manifest = work / "audio.txt"
    manifest.write_text("".join(f"file '{p.name}'\n" for p in files))
    ffmpeg(["-f", "concat", "-safe", 0, "-i", manifest, "-c:a", "pcm_s16le", work / "narration.wav"],
           work / "narration.log")
    # 原创合成背景音乐，未使用第三方录音。
    # An original synthesized music bed, with no third-party recording.
    music = ".012*sin(2*PI*110*t)+.008*sin(2*PI*164.8138*t)+.005*sin(2*PI*220*t)"
    ffmpeg(["-i", work / "narration.wav", "-f", "lavfi", "-i", f"aevalsrc='{music}':s=48000:d=120",
            "-filter_complex", "[1:a]afade=t=in:d=3,afade=t=out:st=116:d=4[m];"
            "[0:a][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9:level=false[a]",
            "-map", "[a]", "-c:a", "aac", "-b:a", "160k", DEMO / "soundtrack.en.m4a"],
           work / "soundtrack.log")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples-only", action="store_true")
    parser.add_argument("--fps", type=int, default=12)
    parser.add_argument("--voice", default="Samantha", help="Installed macOS English voice")
    args = parser.parse_args()
    if not 12 <= args.fps <= 60:
        parser.error("--fps must be between 12 and 60")
    work = ROOT / "data/tmp/demo-en"
    work.mkdir(parents=True, exist_ok=True)
    handler = partial(SimpleHTTPRequestHandler, directory=str(DEMO))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as runtime:
            browser = runtime.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1920, "height": 1080})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{server.server_port}/index.en.html?render=1")
            page.wait_for_function("Boolean(window.ThinkReelFilm)")
            scenes = page.evaluate("window.ThinkReelFilm.scenes")
            (work / "chapters.json").write_text(json.dumps(scenes, indent=2))
            assets = ROOT / "docs/assets"
            assets.mkdir(exist_ok=True)
            for scene in scenes:
                encoded = page.evaluate("t => {window.renderFrame(t);return document.querySelector('canvas').toDataURL().split(',')[1]}", scene["start"] + 5)
                frame = work / f"{scene['id']}.png"
                frame.write_bytes(base64.b64decode(encoded))
                if scene["id"] in {"intro", "assets", "storyboard"}:
                    target = {"intro": "workflow-cover-en", "assets": "reference-review-en", "storyboard": "storyboard-en"}[scene["id"]]
                    shutil.copyfile(frame, assets / f"{target}.png")
            if errors:
                raise RuntimeError("; ".join(errors))
            if args.samples_only:
                browser.close()
                return
            soundtrack(scenes, work, args.voice)
            silent = work / "silent.mp4"
            with (work / "encode.log").open("w") as log:
                encoder = subprocess.Popen([FFMPEG, "-y", "-f", "image2pipe", "-vcodec", "png",
                    "-framerate", str(args.fps), "-i", "pipe:0", "-an", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", silent],
                    stdin=subprocess.PIPE, stdout=log, stderr=log)
                try:
                    for number in range(math.ceil(120 * args.fps)):
                        encoded = page.evaluate("t => {window.renderFrame(t);return document.querySelector('canvas').toDataURL().split(',')[1]}", number / args.fps)
                        encoder.stdin.write(base64.b64decode(encoded))
                        if number % (args.fps * 10) == 0:
                            print(f"Video {number / args.fps:.0f}/120s", flush=True)
                    encoder.stdin.close()
                    if encoder.wait() != 0:
                        raise RuntimeError(f"Video encoding failed: {work / 'encode.log'}")
                except BaseException:
                    encoder.kill()
                    encoder.wait()
                    raise
            ffmpeg(["-i", silent, "-i", DEMO / "soundtrack.en.m4a", "-c", "copy", "-movflags", "+faststart",
                    DEMO / "workflow.en.mp4"], work / "mux.log")
            ffmpeg(["-ss", "40", "-t", "12", "-i", DEMO / "workflow.en.mp4",
                    "-filter_complex", "fps=8,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse",
                    assets / "workflow-preview-en.gif"], work / "gif.log")
            subtitles = []
            for scene in scenes:
                def stamp(seconds):
                    return f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02},000"
                subtitles.append(f"{scene['index'] + 1}\n{stamp(scene['start'])} --> {stamp(scene['start'] + 10)}\n{scene['voice']}\n")
            (DEMO / "workflow.en.srt").write_text("\n".join(subtitles), encoding="utf-8")
            browser.close()
            print(f"Exported {DEMO / 'workflow.en.mp4'}", flush=True)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


if __name__ == "__main__":
    main()
