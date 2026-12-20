"""Shared helpers: config, paths, logging, env."""
import json
import os
import re
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "studio.yml"
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
OUT = ROOT / "out"

_CFG = None


def cfg():
    global _CFG
    if _CFG is None:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            _CFG = yaml.safe_load(f)
    return _CFG


def env(name, default=""):
    return (os.environ.get(name) or default).strip()


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


class GateFail(Exception):
    """A quality / policy gate said no: the video must not be posted."""


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


DEVA = re.compile(r"[\u0900-\u097F]")
LATIN = re.compile(r"[A-Za-z]")


def devanagari_ratio(text):
    d = len(DEVA.findall(text))
    l = len(LATIN.findall(text))
    return d / max(1, d + l)


def slug(s, n=40):
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s[:n] or "episode"


def die(msg, code=1):
    log("ERROR:", msg)
    sys.exit(code)
