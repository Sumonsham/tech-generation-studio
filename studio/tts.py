"""Hindi voice with word timings (edge-tts). Fallback: gTTS with estimated timings. Mock: silence."""
import asyncio
import subprocess
from pathlib import Path

from .util import cfg, log

SR = 48000


def probe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def to_wav(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", str(SR), str(dst)], check=True)
    return dst


def estimate_words(text, dur, lead=0.05):
    words = text.split()
    weights = [max(1, len(w)) + 2 for w in words]
    tot = sum(weights)
    t = lead
    out = []
    span = max(0.1, dur - lead - 0.1)
    for w, wt in zip(words, weights):
        d = span * wt / tot
        out.append({"w": w, "s": round(t, 3), "e": round(t + d * 0.92, 3)})
        t += d
    return out


async def _edge(text, mp3, voice, rate, pitch):
    import edge_tts
    try:
        com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:                                    # older edge-tts
        com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    words = []
    with open(mp3, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                words.append({"w": ch["text"], "s": round(s, 3), "e": round(s + ch["duration"] / 1e7, 3)})
    return words


def _align_to_text(text, words):
    """Edge sometimes reports words without the punctuation; captions should show the script's own words."""
    toks = text.split()
    if len(toks) == len(words):
        for w, t in zip(words, toks):
            w["w"] = t
    return words


def speak(text, out_dir, name, mock=False, rate=None):
    """-> (wav_path, duration, words[{w,s,e}])"""
    out_dir = Path(out_dir)
    wav = out_dir / f"{name}.wav"
    v = cfg()["voice"]
    rate = rate or v["rate"]
    if mock:
        dur = max(1.5, len(text) / 15.5)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=mono",
                        "-t", f"{dur:.2f}", str(wav)], check=True)
        return wav, dur, estimate_words(text, dur)
    mp3 = out_dir / f"{name}.mp3"
    words = None
    for attempt in range(3):
        try:
            words = asyncio.run(_edge(text, mp3, v["name"], rate, v.get("pitch", "+0Hz")))
            if mp3.exists() and mp3.stat().st_size > 2000:
                break
        except Exception as e:
            log(f"  edge-tts attempt {attempt + 1} failed: {str(e)[:150]}")
            words = None
    if words is not None and mp3.exists() and mp3.stat().st_size > 2000:
        to_wav(mp3, wav)
        dur = probe_duration(wav)
        if not words:
            words = estimate_words(text, dur)
        return wav, dur, _align_to_text(text, words)
    log("  edge-tts unavailable -> gTTS fallback (estimated caption timing)")
    from gtts import gTTS
    gTTS(text, lang="hi").save(str(mp3))
    tmp = out_dir / f"{name}_raw.wav"
    to_wav(mp3, tmp)
    # gTTS is slow: speed it up a little so it matches edge's pace
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-filter:a", "atempo=1.15", str(wav)], check=True)
    dur = probe_duration(wav)
    return wav, dur, estimate_words(text, dur)
