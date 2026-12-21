"""Final monetisation review (the last gate before anything is posted).

Checks the finished cover image, a few video frames and every word that will be posted against Meta's Content
Monetization Policies, Partner Monetization Policies and originality guidelines. If the reviewer finds a real
problem, NOTHING is posted (the run tries the next topic). If no AI reviewer is reachable, the earlier code
checks (safety words, fact-checks, quality gates) still apply."""
import base64
import json
import subprocess

import requests

from .llm import DEAD_KEYS
from .util import env, log

ASK = """You are Meta's monetisation reviewer for a Facebook Page that posts Hindi science & technology facts.
Review the cover image, the video frames and the post texts below against Meta's Content Monetization Policies,
Partner Monetization Policies, Community Standards and originality guidelines. Report ONLY real problems:
- misleading / clickbait cover or title that the video does not deliver, sensational or fear-based framing
- engagement bait (asking for likes, comments, shares, tags, votes), excessive hashtags or ALL-CAPS spam
- violence, gore, sexual content, drugs, weapons, tragedy, religion, politics, hate, health or money advice
- a real person shown or named in a negative way, copyrighted characters, logos used as the main visual
- unoriginal content: looks like a slideshow of still images, a re-upload or a template with no real value
- AI content presented in a misleading way
Animated infographics, icons, numbers, original narration, subtitles, source links, the channel name / logo and
a neutral sign-off at the end are FINE. Factual,
neutral mentions of films, cricket, players or actors and their records are FINE.
Answer only JSON: {{"ok": true/false, "problems": ["..."]}}

POST TEXTS:
{texts}"""


def _frames(video, times):
    out = []
    for t in times:
        jpg = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                              "-vf", "scale=360:-2", "-f", "image2", "-c:v", "mjpeg", "-"],
                             capture_output=True).stdout
        if jpg:
            out.append(jpg)
    return out


def review(video, cover, duration, texts):
    keys = [k for k in (env("GEMINI_API_KEY"), env("GEMINI_API_KEY_2"), env("GEMINI_API_KEY_3")) if k and k not in DEAD_KEYS]
    if not keys:
        log("  policy review skipped (no AI reviewer)")
        return True, []
    images = [open(cover, "rb").read()] + _frames(video, [1.0, duration * 0.35, duration * 0.65, duration - 2])
    parts = [{"text": ASK.format(texts=json.dumps(texts, ensure_ascii=False, indent=1)[:6000])}]
    parts += [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}} for b in images]
    body = {"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}}
    for key in keys:
        for model in ("gemini-flash-latest", "gemini-flash-lite-latest"):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": key}, json=body, timeout=180)
                if r.status_code != 200:
                    continue
                txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
                js = json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
                probs = [str(p) for p in js.get("problems", []) if p]
                ok = bool(js.get("ok", True)) and not probs
                log(f"  policy review: {'OK' if ok else probs}")
                return ok, probs
            except Exception as e:
                log(f"  policy review {model}: {str(e)[:120]}")
    log("  policy review unavailable (AI busy) - code checks already passed")
    return True, []
