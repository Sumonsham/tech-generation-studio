"""Our own background music + sound effects, synthesised from scratch (no copyright, different every episode),
mixed under the voice with ducking and loudness-normalised for Facebook (-14 LUFS)."""
import random
import subprocess
import wave

import numpy as np

SR = 48000


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _env(n, a, r):
    e = np.ones(n, dtype=np.float32)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _saw(f, n, harm=7, detune=0.0):
    t = np.arange(n) / SR
    out = np.zeros(n, dtype=np.float32)
    for k in range(1, harm + 1):
        out += np.sin(2 * np.pi * f * (1 + detune) * k * t).astype(np.float32) / k
    return out


PROGRESSIONS = [[0, -4, 3, -2], [0, 3, -4, -2], [0, -2, -4, -5], [0, 5, 3, -4], [0, -4, -2, 3]]


def make_music(dur, seed):
    r = random.Random(seed)
    bpm = r.choice([96, 100, 104, 110, 116])
    beat = 60 / bpm
    bar = beat * 4
    root = r.choice([45, 46, 47, 48, 50, 52])
    prog = r.choice(PROGRESSIONS)
    arp_pattern = r.choice([[0, 1, 2, 1], [0, 2, 1, 2], [0, 1, 2, 3], [2, 1, 0, 1]])
    n = int(dur * SR) + SR
    mix = np.zeros(n, dtype=np.float32)
    nbar = int(dur / bar) + 2
    for b in range(nbar):
        deg = prog[b % len(prog)]
        chord = [root + deg + 12, root + deg + 12 + 3, root + deg + 12 + 7]       # minor colour
        if deg in (3, 5, -4):
            chord[1] += 1                                                         # major on III / VI / IV
        s0 = int(b * bar * SR)
        L = int(bar * SR)
        if s0 >= n:
            break
        L = min(L, n - s0)
        pad = sum(_saw(midi_hz(m), L, 5, d) for m in chord for d in (-0.003, 0.003)) * 0.035
        mix[s0:s0 + L] += pad * _env(L, 0.35, 0.3)
        # bass on beats 1 and 3
        for k in (0, 2):
            bs = s0 + int(k * beat * SR)
            bl = min(int(beat * 1.6 * SR), n - bs)
            if bl > 0:
                t = np.arange(bl) / SR
                mix[bs:bs + bl] += (np.sin(2 * np.pi * midi_hz(root + deg) * t) * np.exp(-t * 3.2) * 0.22).astype(np.float32)
        # arpeggio: 8th notes
        for k in range(8):
            as_ = s0 + int(k * beat / 2 * SR)
            al = min(int(0.35 * SR), n - as_)
            if al <= 0:
                continue
            m = chord[arp_pattern[k % 4] % 3] + 12 * (1 if arp_pattern[k % 4] == 3 else 0) + 12
            t = np.arange(al) / SR
            f = midi_hz(m)
            tone = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
            mix[as_:as_ + al] += (tone * np.exp(-t * 11) * 0.07).astype(np.float32)
        # soft kick + hat
        for k in range(4):
            ks = s0 + int(k * beat * SR)
            kl = min(int(0.25 * SR), n - ks)
            if kl > 0:
                t = np.arange(kl) / SR
                ph = 2 * np.pi * np.cumsum(45 + 80 * np.exp(-t * 30)) / SR
                mix[ks:ks + kl] += (np.sin(ph) * np.exp(-t * 14) * 0.28).astype(np.float32)
            hs = s0 + int((k + 0.5) * beat * SR)
            hl = min(int(0.05 * SR), n - hs)
            if hl > 0:
                nz = np.diff(np.random.default_rng(seed + b * 4 + k).standard_normal(hl + 1)).astype(np.float32)
                mix[hs:hs + hl] += nz * np.exp(-np.arange(hl) / SR * 80) * 0.025
    mix = mix[: int(dur * SR)]
    fade = min(len(mix), int(1.5 * SR))
    mix[-fade:] *= np.linspace(1, 0, fade)
    fin = min(len(mix), int(0.4 * SR))
    mix[:fin] *= np.linspace(0, 1, fin)
    return mix / (np.abs(mix).max() + 1e-9)


def whoosh(seed):
    L = int(0.7 * SR)
    rng = np.random.default_rng(seed)
    nz = rng.standard_normal(L).astype(np.float32)
    t = np.linspace(0, 1, L)
    # sweeping one-pole lowpass
    out = np.zeros(L, dtype=np.float32)
    y = 0.0
    cut = 0.02 + 0.25 * np.sin(np.pi * t) ** 2
    for i in range(L):
        y += cut[i] * (nz[i] - y)
        out[i] = y
    return out * np.sin(np.pi * t) ** 1.5 / (np.abs(out).max() + 1e-9)


def pop():
    L = int(0.09 * SR)
    t = np.arange(L) / SR
    ph = 2 * np.pi * np.cumsum(1100 - 5000 * t) / SR
    return (np.sin(ph) * np.exp(-t * 45)).astype(np.float32)


def read_wav(path):
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        if w.getnchannels() == 2:
            a = a.reshape(-1, 2).mean(1)
    return a


def write_wav(path, a):
    a = np.clip(a, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())


def mix(ep, voice_parts, out_wav, music_volume=0.16, seed=1):
    """voice_parts: [(wav_path, start_seconds)]"""
    dur = ep["duration"]
    n = int(dur * SR)
    voice = np.zeros(n, dtype=np.float32)
    for path, st in voice_parts:
        a = read_wav(path)
        s = int(st * SR)
        e = min(n, s + len(a))
        voice[s:e] += a[: e - s]
    music = make_music(dur, seed)[:n]
    music = np.pad(music, (0, n - len(music)))
    # ducking: music dips while the voice speaks
    env = np.abs(voice)
    k = int(0.08 * SR)
    env = np.convolve(env, np.ones(k, dtype=np.float32) / k, mode="same")
    duck = 1 - 0.55 * np.clip(env / 0.03, 0, 1)
    sfx = np.zeros(n, dtype=np.float32)
    w = whoosh(seed)
    for sgm in ep["segments"][1:]:
        s = int((sgm["start"] - 0.35) * SR)
        if 0 <= s < n:
            e = min(n, s + len(w))
            sfx[s:e] += w[: e - s] * 0.35
    p = pop()
    for sgm in ep["segments"]:
        s = int((sgm["start"] + 0.2) * SR)
        if 0 <= s < n:
            e = min(n, s + len(p))
            sfx[s:e] += p[: e - s] * 0.18
    out = voice + music * music_volume * duck + sfx
    raw = str(out_wav) + ".raw.wav"
    write_wav(raw, out / (np.abs(out).max() + 1e-9) * 0.9)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", str(SR), str(out_wav)], check=True)
    import os
    os.remove(raw)
    return out_wav
