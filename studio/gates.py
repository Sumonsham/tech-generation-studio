"""Automatic quality gates on the FINISHED video. Any failure = the video is not posted."""
import json
import re
import subprocess

import numpy as np

from . import safety
from .util import GateFail, cfg, devanagari_ratio


def ffprobe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def mean_volume(path):
    r = subprocess.run(["ffmpeg", "-i", str(path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else -99.0


def grab(path, t, w=108, h=192):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                          "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(h, w).astype(np.float32)


def run(video, ep, script, mock=False):
    c = cfg()
    report = {}
    fails = []
    info = ffprobe(video)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = [s for s in info["streams"] if s["codec_type"] == "audio"]
    dur = float(info["format"]["duration"])
    report["duration"] = round(dur, 2)
    lo, hi = c["script"]["min_seconds"], c["script"]["max_seconds"] + 3   # +3: outro logo tail
    if not lo <= dur <= hi:
        fails.append(f"duration {dur:.1f}s outside {lo}-{hi}s")
    report["resolution"] = f"{v['width']}x{v['height']}"
    if (v["width"], v["height"]) != (c["video"]["width"], c["video"]["height"]):
        fails.append(f"resolution {report['resolution']} is not 9:16 1080x1920")
    if not a:
        fails.append("no audio track")
    if not mock:
        mv = mean_volume(video)
        report["mean_volume_db"] = mv
        if mv < -32:
            fails.append(f"voice too quiet / missing ({mv} dB)")
    # frames: not black, not frozen
    times = [0.2, dur * 0.2, dur * 0.4, dur * 0.6, dur * 0.8, max(0.1, dur - 0.5)]
    frames = [grab(video, t) for t in times]
    bright = [float(f.mean()) for f in frames]
    report["brightness"] = [round(b, 1) for b in bright]
    if min(bright) < 6:
        fails.append("a black frame")
    diffs = [float(np.abs(frames[i] - frames[i + 1]).mean()) for i in range(len(frames) - 1)]
    report["frame_change"] = [round(d, 1) for d in diffs]
    if sum(d > 2.0 for d in diffs) < 3:
        fails.append("the video looks static")
    # language
    narr = " ".join(s["narration"] for s in ep["segments"])
    ratio = devanagari_ratio(narr)
    report["devanagari_ratio"] = round(ratio, 2)
    if ratio < 0.75:
        fails.append(f"only {ratio:.0%} Devanagari")
    # words / policy once more on the final caption
    bad = safety.text_problems(script.get("title", "") + " " + script.get("description", ""))
    if bad:
        fails.append(f"policy words in title/description: {bad}")
    report["passed"] = not fails
    report["fails"] = fails
    if fails:
        raise GateFail("; ".join(fails))
    return report
