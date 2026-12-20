"""Script + voice -> timed episode (segments with word timings) for the renderer and the mixer."""
from .tts import speak_all

LEAD_FIRST = 0.15
LEAD = 0.40          # silence after a cut while the transition clears
TAIL = 0.30
OUTRO_TAIL = 1.6


def english_words(en, hindi_words, dur):
    """Spread the English subtitle over the time the Hindi voice speaks (by word length)."""
    words = (en or "").split()
    if not words:
        return []
    t0 = hindi_words[0]["s"] if hindi_words else 0.05
    t1 = hindi_words[-1]["e"] if hindi_words else dur
    span = max(0.3, t1 - t0)
    wts = [len(w) + 3 for w in words]
    tot = sum(wts)
    out, t = [], t0
    for w, wt in zip(words, wts):
        d = span * wt / tot
        out.append({"w": w, "s": round(t, 3), "e": round(t + d, 3)})
        t += d
    return out


def segments_from_script(script):
    segs = [{"type": "hook", "data": dict(script["hook"]), "narration": script["hook"]["narration"],
             "en": script["hook"].get("en", ""), "bn": script["hook"].get("bn", "")}]
    fact_i = 0
    for sc in script["scenes"]:
        d = dict(sc)
        if sc["type"] == "fact":
            fact_i += 1
            d["index"] = fact_i
        segs.append({"type": sc["type"], "data": d, "narration": sc["narration"], "en": sc.get("en", ""),
                     "bn": sc.get("bn", "")})
    segs.append({"type": "outro", "data": dict(script["outro"]), "narration": script["outro"]["narration"],
                 "en": script["outro"].get("en", ""), "bn": script["outro"].get("bn", "")})
    return segs


def build(script, work, meta, mock=False, rate=None):
    segs = segments_from_script(script)
    t = 0.0
    parts = []
    voices = speak_all([s["narration"] for s in segs], work, mock=mock, rate=rate)
    for i, s in enumerate(segs):
        wav, dur, words = voices[i]
        lead = LEAD_FIRST if i == 0 else LEAD
        tail = OUTRO_TAIL if s["type"] == "outro" else TAIL
        s["start"] = round(t, 3)
        a0 = t + lead
        s["words"] = [{"w": w["w"], "s": round(a0 + w["s"], 3), "e": round(a0 + w["e"], 3)} for w in words]
        s["en_words"] = [{"w": w["w"], "s": round(a0 + w["s"], 3), "e": round(a0 + w["e"], 3)}
                         for w in english_words(s.get("en"), words, dur)]
        s["bn_words"] = [{"w": w["w"], "s": round(a0 + w["s"], 3), "e": round(a0 + w["e"], 3)}
                         for w in english_words(s.get("bn"), words, dur)]
        s["voice"] = dur
        t = a0 + dur + tail
        s["end"] = round(t, 3)
        parts.append((wav, a0))
    ep = dict(meta)
    ep["segments"] = segs
    ep["duration"] = round(t, 3)
    return ep, parts
