"""Never repeat a topic, never reuse a hook that sounds like an old one."""
from difflib import SequenceMatcher

from .util import DATA, load_json, save_json

HISTORY = DATA / "episodes.json"


def history():
    return load_json(HISTORY, [])


def used_titles():
    return [e["topic"] for e in history()]


def hook_problem(hook_text, threshold=0.72):
    for e in history()[-200:]:
        old = e.get("hook", "")
        if old and SequenceMatcher(None, old, hook_text).ratio() >= threshold:
            return f"hook too similar to an old video ({e.get('date')}: {old[:50]})"
    return ""


def add(entry):
    h = history()
    h.append(entry)
    save_json(HISTORY, h)
