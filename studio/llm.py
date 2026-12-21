"""JSON from an LLM: Gemini first (free tier, several keys), Groq as backup."""
import json
import re
import time

import requests

from .util import cfg, env, log


class LLMError(Exception):
    pass


def _extract_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


NO_THINKING_CFG = set()     # models that refuse the thinking setting


def _gemini(prompt, key, model, temperature):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    gen = {"responseMimeType": "application/json", "temperature": temperature}
    if model not in NO_THINKING_CFG:
        gen["thinkingConfig"] = {"thinkingBudget": 1024}        # short thinking: fast answers, no 3-minute timeouts
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gen}
    r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=240)
    if r.status_code == 400 and "thinking" in r.text.lower():
        NO_THINKING_CFG.add(model)
        gen.pop("thinkingConfig", None)
        r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=240)
    if r.status_code != 200:
        raise LLMError(f"gemini {model} {r.status_code}: {r.text[:600]}")
    js = r.json()
    parts = js["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


_GROQ_MODELS = None


def groq_models(key):
    """Groq retires models often: use the preferred ones that this key can really see."""
    global _GROQ_MODELS
    if _GROQ_MODELS is None:
        pref = cfg()["script"]["models_groq"]
        try:
            r = requests.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {key}"},
                             timeout=30).json()
            have = [m["id"] for m in r.get("data", [])]
            _GROQ_MODELS = [m for m in pref if m in have] or [m for m in have if "gpt-oss" in m or "llama" in m][:3]
        except Exception:
            _GROQ_MODELS = pref
    return _GROQ_MODELS


def _groq(prompt, key, model, temperature):
    # Groq's free tier allows ~8000 tokens per minute per model: keep the prompt small (article text is cut)
    if len(prompt) > 14000:
        i = prompt.find("ARTICLE:")
        prompt = prompt[: max(i, 0) + 9000] if i > 0 else prompt[:14000]
    msgs = [{"role": "system", "content": "Reply with one valid JSON object only."},
            {"role": "user", "content": prompt}]
    body = {"model": model, "temperature": temperature, "messages": msgs, "response_format": {"type": "json_object"},
            "max_completion_tokens": 3500}
    if "gpt-oss" in model:
        body["reasoning_effort"] = "low"          # fewer hidden tokens -> fits the free per-minute limit
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                      headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
    if r.status_code == 400 and "validate JSON" in r.text:          # strict JSON mode failed: ask without it
        body.pop("response_format")
        r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                          headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
    if r.status_code != 200:
        raise LLMError(f"groq {model} {r.status_code}: {r.text[:300]}")
    out = r.json()["choices"][0]["message"].get("content") or ""
    if not out.strip():
        raise LLMError(f"groq {model}: empty answer")
    return out


DEAD_KEYS = set()
EXHAUSTED = set()          # (key, model) whose quota is used up for this run          # keys found broken in this run (wrong project / no permission / no free tier)


def ask_json(prompt, temperature=0.8):
    c = cfg()["script"]
    gkeys = [k for k in (env("GEMINI_API_KEY"), env("GEMINI_API_KEY_2"), env("GEMINI_API_KEY_3")) if k]
    tries = [(_gemini, k, m) for m in c["models_gemini"] for k in gkeys]
    if env("GROQ_API_KEY"):
        tries += [(_groq, env("GROQ_API_KEY"), m) for m in groq_models(env("GROQ_API_KEY"))]
    if not tries:
        raise LLMError("no GEMINI_API_KEY / GROQ_API_KEY set")
    last = None
    dead = DEAD_KEYS
    for fn, key, model in tries:
        if key in dead or (key, model) in EXHAUSTED:
            continue
        for attempt in range(3):
            try:
                return _extract_json(fn(prompt, key, model, temperature))
            except Exception as e:
                last = e
                msg = str(e)
                short = re.sub(r"\s+", " ", msg)
                rs = re.search(r'"reason": "([A-Z_]+)"', msg)
                short = short[:200] + (f" [reason {rs.group(1)}]" if rs else "")
                log(f"  LLM {model} failed: {short}")
                if any(x in msg for x in ("free tier is not available", "API key not valid", "API_KEY_INVALID",
                                          "PERMISSION_DENIED", "Permission denied", "SERVICE_DISABLED",
                                          "API_KEY_SERVICE_BLOCKED", "has been suspended")):
                    dead.add(key)                         # this key cannot work at all: never try it again this run
                    log(f"  -> key ...{key[-4:]} is not usable, switching to the next key")
                    break
                if "429" in msg or "503" in msg:
                    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", msg)
                    rd = re.search(r'"retryDelay": "(\d+)s"', msg)
                    if m:
                        wait = int(m.group(1) or 0) * 60 + float(m.group(2)) + 2
                    elif rd:
                        wait = int(rd.group(1)) + 2
                    else:
                        wait = 30 if "groq" in msg else 15
                    if "PerDay" in msg or "per day" in msg.lower() or wait > 90 or ("429" in msg and attempt == 1):
                        EXHAUSTED.add((key, model))        # quota used up: go straight to the next model / key
                        log(f"  -> {model} quota used up, next model")
                        break
                    time.sleep(wait)
                    continue
                break
    raise LLMError(f"all LLMs failed: {last}")
