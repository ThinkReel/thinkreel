# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Measure the episode mix and patch unintended silence before delivery."""

import asyncio
import logging
import re

logger = logging.getLogger(__name__)
MIN_GAP = 4.0
SILENCE_EVENT = re.compile(r"\bsilence_(start|end):\s*(-?[\d.]+(?:e[+-]?\d+)?)", re.I)


async def silence_ranges(media, path, seconds, intentional):
    report = await media.run("-i", path, "-map", "0:a:0", "-af",
                             f"asetpts=PTS-STARTPTS,silencedetect=noise=-55dB:d={MIN_GAP}",
                             "-f", "null", "-", capture=True)
    start = None
    for kind, value in [*SILENCE_EVENT.findall(report), ("end", str(seconds))]:
        time = min(seconds, max(0, float(value)))
        if kind == "start":
            start = time
        elif start is not None:
            cursor = start
            for left, right in intentional:
                if left >= time:
                    break
                if right <= cursor:
                    continue
                if left - cursor >= MIN_GAP:
                    yield cursor, left
                cursor = min(time, right)
            if time - cursor >= MIN_GAP:
                yield cursor, time
            start = None


async def fill_silence(media, source, seconds, intentional):
    """Keep the original mix if the patch cannot be rendered and verified."""
    audible_windows = zip((0, *(end for _, end in intentional)),
                          (*(start for start, _ in intentional), seconds), strict=True)
    if not any(end - start >= MIN_GAP for start, end in audible_windows):
        return source, {}
    output = None
    gaps = []
    try:
        gaps = [{"start": round(start, 3), "end": round(end, 3)}
                async for start, end in silence_ranges(media, source, seconds, intentional)]
        if not gaps:
            return source, {}
        output = media.new(".mp4")
        # Keep a frame inside each boundary so gain changes cannot spill into authored silence.
        gain = "+".join(f"clip(min(t-{gap['start'] + 0.015:.3f},{gap['end'] - 0.015:.3f}-t)/0.2,0,1)"
                        for gap in gaps)
        graph = (
            "[0:a:0]asetpts=PTS-STARTPTS[base];"
            "[1:a:0]highpass=f=100,lowpass=f=1300,aformat=channel_layouts=stereo,"
            f"volume='{gain}':eval=frame[bed];"
            "[base][bed]amix=inputs=2:duration=first:normalize=0[mix]")
        await media.run("-i", source, "-f", "lavfi", "-i",
                        "anoisesrc=color=pink:amplitude=0.16:r=48000:n=480:seed=42",
                        "-filter_complex", graph, "-map", "0:v:0", "-map", "[mix]",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-t", seconds, "-movflags", "+faststart", output)
        remaining = [(start, end) async for start, end in silence_ranges(media, output, seconds, intentional)]
        if remaining or abs(await media.duration(output) - seconds) > 0.1:
            raise ValueError("Repaired mix did not pass silence and duration checks")
    except (OSError, ValueError, TimeoutError):
        logger.warning("Episode ambience check or repair failed", exc_info=True)
        if output is not None:
            output.unlink(missing_ok=True)
        return source, {"status": "review", "ranges": gaps}
    except asyncio.CancelledError:
        if output is not None:
            output.unlink(missing_ok=True)
        raise
    source.unlink(missing_ok=True)
    return output, {"status": "filled", "ranges": gaps}
