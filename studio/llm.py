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


def _gemini(prompt, key, model, temperature):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": temperature}}
    r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=180)
    if r.status_code != 200:
        raise LLMError(f"gemini {model} {r.status_code}: {r.text[:200]}")
    js = r.json()
    parts = js["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def _groq(prompt, key, model, temperature):
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": model, "temperature": temperature,
                            "response_format": {"type": "json_object"},
                            "messages": [{"role": "user", "content": prompt}]}, timeout=180)
    if r.status_code != 200:
        raise LLMError(f"groq {model} {r.status_code}: {r.text[:200]}")
    return r.json()["choices"][0]["message"]["content"]


def ask_json(prompt, temperature=0.8):
    c = cfg()["script"]
    gkeys = [k for k in (env("GEMINI_API_KEY"), env("GEMINI_API_KEY_2"), env("GEMINI_API_KEY_3")) if k]
    tries = [(_gemini, k, m) for m in c["models_gemini"] for k in gkeys]
    if env("GROQ_API_KEY"):
        tries += [(_groq, env("GROQ_API_KEY"), m) for m in c["models_groq"]]
    if not tries:
        raise LLMError("no GEMINI_API_KEY / GROQ_API_KEY set")
    last = None
    for fn, key, model in tries:
        for attempt in range(2):
            try:
                return _extract_json(fn(prompt, key, model, temperature))
            except Exception as e:
                last = e
                msg = str(e)
                log(f"  LLM {model} failed: {msg[:160]}")
                if "429" in msg or "503" in msg:
                    time.sleep(8)
                    continue
                break
    raise LLMError(f"all LLMs failed: {last}")
