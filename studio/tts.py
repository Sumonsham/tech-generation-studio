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


def speak(text, out_dir, name, mock=False, rate=None, gtts_only=False):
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
    for attempt in range(0 if gtts_only else 3):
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
    from gtts import gTTS
    gTTS(text, lang="hi").save(str(mp3))
    tmp = out_dir / f"{name}_raw.wav"
    to_wav(mp3, tmp)
    # gTTS is slow: speed it up a little so it matches edge's pace
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-filter:a", "atempo=1.15", str(wav)], check=True)
    dur = probe_duration(wav)
    return wav, dur, estimate_words(text, dur)


# ---------------------------------------------------------------------------- Gemini TTS (Indian male narrator)
GEMINI_STYLE = ("Read aloud in Hindi, in the voice of a warm, confident Indian male documentary narrator (natural "
                "Indian Hindi pronunciation, numbers spoken in Hindi, steady lively pace, a one-second pause between "
                "paragraphs):\n\n")
GEMINI_STYLE_MIN = "Say in Hindi, as a warm Indian male narrator:\n\n"


class VoiceError(Exception):
    pass


def _gemini_keys():
    from .util import env
    keys = [env("GEMINI_TTS_KEY"), env("GEMINI_TTS_KEY_2"), env("GEMINI_API_KEY"), env("GEMINI_API_KEY_2"),
            env("GEMINI_API_KEY_3")]
    return [k for i, k in enumerate(keys) if k and k not in keys[:i]]


def _gemini_tts(text, out_wav):
    import base64
    import time

    import requests
    v = cfg()["voice"]
    last = None
    from .llm import DEAD_KEYS
    for key in [k for k in _gemini_keys() if k not in DEAD_KEYS]:
        for model in v.get("gemini_models", ["gemini-2.5-flash-preview-tts"]):
            for attempt in range(4):
                style = GEMINI_STYLE if attempt == 0 else GEMINI_STYLE_MIN
                body = {"contents": [{"parts": [{"text": style + text}]}],
                        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": v.get("gemini_voice", "Charon")}}}}}
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": key}, json=body, timeout=300)
                if r.status_code == 200:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    pcm = b"".join(base64.b64decode(p["inlineData"]["data"]) for p in parts if "inlineData" in p)
                    if len(pcm) < 48000:
                        last = "empty audio"
                        break
                    raw = str(out_wav) + ".pcm"
                    with open(raw, "wb") as f:
                        f.write(pcm)
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
                                    "-i", raw, "-ar", str(SR), str(out_wav)], check=True)
                    Path(raw).unlink()
                    return out_wav
                last = f"{model} {r.status_code}: {' '.join(r.text.split())[:240]}"
                if r.status_code == 400 and "generate text" in r.text:
                    continue                                     # retry with the shorter TTS instruction
                if r.status_code == 403:
                    DEAD_KEYS.add(key)
                    break
                if r.status_code in (429, 500, 503):      # busy / per-minute limit: wait, then try again
                    time.sleep(30 * (attempt + 1))
                    continue
                break
            log(f"  Gemini TTS {last}")
            if key in DEAD_KEYS:
                break
    raise RuntimeError(f"Gemini TTS failed: {last}")


def _silences(wav, noise="-34dB", d=0.32):
    r = subprocess.run(["ffmpeg", "-i", str(wav), "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-"],
                       capture_output=True, text=True)
    import re
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(st, en))


def _atempo(src, dst, rate):
    """'+18%' -> 1.18x faster (pitch kept)."""
    try:
        f = 1 + float(str(rate).strip().rstrip("%")) / 100
    except ValueError:
        f = 1.0
    if abs(f - 1) < 0.02:
        Path(src).replace(dst)
        return
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter:a", f"atempo={f:.3f}", str(dst)],
                   check=True)


def gemini_all(texts, out_dir, rate=None):
    """ONE Gemini call for the whole narration (same voice & mood everywhere, fewer requests), split back into
    the segments at the longest pauses."""
    out_dir = Path(out_dir)
    full = out_dir / "gemini_full.wav"
    _gemini_tts("\n\n".join(texts), full)
    total = probe_duration(full)
    sil = [x for x in _silences(full) if x[0] > 0.3 and x[1] < total - 0.25]     # pauses inside the speech only
    need = len(texts) - 1
    chars = [len(t) for t in texts]
    # expected cut times from the text lengths, then the best pause near each one (in order, longer pauses win)
    cum, acc = [], 0
    for c in chars[:-1]:
        acc += c
        cum.append(total * acc / sum(chars))
    # best ordered set of pauses: close to the expected cut times, longer pauses preferred (dynamic programming)
    P = len(sil)
    if P < need:
        raise RuntimeError(f"could not split the narration ({P} pauses for {need} cuts)")
    mids = [(x[0] + x[1]) / 2 for x in sil]

    def cost(p, k):
        return ((mids[p] - cum[k]) / max(1.0, total * 0.08)) ** 2 - 0.8 * min(1.0, sil[p][1] - sil[p][0])

    INF = float("inf")
    best = [[INF] * P for _ in range(need)]
    back = [[-1] * P for _ in range(need)]
    for p in range(P):
        best[0][p] = cost(p, 0)
    for k in range(1, need):
        run, arg = INF, -1
        for p in range(P):
            if p - 1 >= 0 and best[k - 1][p - 1] < run:
                run, arg = best[k - 1][p - 1], p - 1
            if arg >= 0:
                best[k][p] = run + cost(p, k)
                back[k][p] = arg
    end = min(range(P), key=lambda p: best[need - 1][p])
    if best[need - 1][end] == INF:
        raise RuntimeError("could not split the narration (no ordered pauses)")
    idx = [end]
    for k in range(need - 1, 0, -1):
        idx.append(back[k][idx[-1]])
    cuts = [sil[p] for p in reversed(idx)]
    bounds = [0.0] + [(a + b) / 2 for a, b in cuts] + [total]
    for i in range(len(texts)):
        share = (bounds[i + 1] - bounds[i]) / total
        exp = chars[i] / sum(chars)
        if not (0.3 * exp <= share <= 3.0 * exp):
            raise RuntimeError("pauses do not match the paragraphs")
    res = []
    for i, t in enumerate(texts):
        tmp = out_dir / f"seg{i:02d}_g.wav"
        wav = out_dir / f"seg{i:02d}.wav"
        a, b = bounds[i], bounds[i + 1]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(full), "-ss", f"{a:.3f}", "-to", f"{b:.3f}",
                        "-af", "silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.05,"
                               "areverse,silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.12,areverse",
                        str(tmp)], check=True)
        try:
            d0 = probe_duration(tmp)
        except ValueError:
            d0 = 0
        if d0 < 0.4:
            raise RuntimeError("pauses do not match the paragraphs (empty part)")
        _atempo(tmp, wav, rate or "+0%")
        dur = probe_duration(wav)
        res.append((wav, dur, estimate_words(t, dur)))
    return res


def speak_all(texts, out_dir, mock=False, rate=None):
    """All segments with ONE engine (never a mix of voices): Gemini male narrator -> edge-tts Madhur -> gTTS."""
    if mock:
        return [speak(t, out_dir, f"seg{i:02d}", mock=True) for i, t in enumerate(texts)]
    engines = cfg()["voice"].get("engines", ["gemini", "edge"])
    for eng in engines:
        try:
            if eng == "gemini" and _gemini_keys():
                try:
                    res = gemini_all(texts, out_dir, rate)
                except RuntimeError as e:
                    if "split" not in str(e) and "pauses" not in str(e):
                        raise
                    log(f"  one-call voice could not be split ({e}) -> one Gemini call per part (same voice)")
                    res = []
                    import time as _t
                    for i, t in enumerate(texts):
                        if i:
                            _t.sleep(21)                         # free tier: about 3 voice requests per minute
                        raw = Path(out_dir) / f"seg{i:02d}_raw.wav"
                        wav = Path(out_dir) / f"seg{i:02d}.wav"
                        _gemini_tts(t, raw)
                        _atempo(raw, wav, rate or "+0%")
                        d = probe_duration(wav)
                        res.append((wav, d, estimate_words(t, d)))
                log(f"  voice: Gemini ({cfg()['voice'].get('gemini_voice', 'Charon')})")
                return res
            if eng == "edge":
                res = [_edge_only(t, out_dir, f"seg{i:02d}", rate) for i, t in enumerate(texts)]
                log(f"  voice: edge-tts ({cfg()['voice']['name']})")
                return res
        except Exception as e:
            log(f"  voice engine {eng} failed: {str(e)[:200]}")
    if "gtts" in engines:
        log("  voice: gTTS fallback for the whole video")
        return [speak(t, out_dir, f"seg{i:02d}", rate=rate, gtts_only=True) for i, t in enumerate(texts)]
    raise VoiceError("the Gemini Indian male voice is not available right now - no video this run")


def _edge_only(text, out_dir, name, rate):
    import time
    v = cfg()["voice"]
    mp3 = Path(out_dir) / f"{name}.mp3"
    wav = Path(out_dir) / f"{name}.wav"
    for attempt in range(5):
        try:
            words = asyncio.run(_edge(text, mp3, v["name"], rate or v["rate"], v.get("pitch", "+0Hz")))
            if mp3.exists() and mp3.stat().st_size > 2000:
                to_wav(mp3, wav)
                dur = probe_duration(wav)
                return wav, dur, _align_to_text(text, words) if words else estimate_words(text, dur)
        except Exception as e:
            log(f"  edge-tts attempt {attempt + 1}: {str(e)[:100]}")
        time.sleep(5 * (attempt + 1))
    raise RuntimeError("edge-tts unavailable")
