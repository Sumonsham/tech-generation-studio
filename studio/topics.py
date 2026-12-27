"""Pick a Wikipedia article for the series that has never been used before and is safe to monetise."""
import random

import requests

from . import safety
from .util import cfg, log

UA = {"User-Agent": "TechGenerationStudio/1.0 (https://github.com/Sumonsham/tech-generation-studio; facts reels bot)"}


def api(params, lang="en"):
    params = {"format": "json", "formatversion": "2", **params}
    r = requests.get(f"https://{lang}.wikipedia.org/w/api.php", params=params, headers=UA, timeout=40)
    r.raise_for_status()
    return r.json()


def category_members(cat, lang="en", limit=200):
    js = api({"action": "query", "list": "categorymembers", "cmtitle": f"Category:{cat}", "cmtype": "page",
              "cmnamespace": "0", "cmlimit": str(limit)}, lang)
    return [m["title"] for m in js.get("query", {}).get("categorymembers", [])]


def fetch(title, lang="en"):
    js = api({"action": "query", "prop": "extracts|categories|pageprops|info", "titles": title, "redirects": "1",
              "explaintext": "1", "exsectionformat": "plain", "cllimit": "100", "clshow": "!hidden",
              "inprop": "url"}, lang)
    pages = js.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        return None
    p = pages[0]
    if "disambiguation" in (p.get("pageprops") or {}):
        return None
    text = p.get("extract", "")
    # drop the reference-ish tail sections
    for cut in ("\nSee also\n", "\nReferences\n", "\nFurther reading\n", "\nExternal links\n", "\nNotes\n"):
        i = text.find(cut)
        if i > 0:
            text = text[:i]
    return {"title": p["title"], "url": p.get("fullurl", f"https://{lang}.wikipedia.org/wiki/{p['title'].replace(' ', '_')}"),
            "text": text, "categories": [c["title"].replace("Category:", "") for c in p.get("categories", [])]}


def candidates(series_key, used, rng):
    s = cfg()["series"][series_key]
    lang = cfg()["topics"]["wiki_lang"]
    seeds = [t for t in s.get("seeds", []) if t.lower() not in used]
    rng.shuffle(seeds)
    cats = list(s.get("categories", []))
    rng.shuffle(cats)
    pool = []
    for c in cats[:3]:
        try:
            pool += [t for t in category_members(c, lang) if t.lower() not in used]
        except Exception as e:
            log(f"  category {c}: {e}")
    rng.shuffle(pool)
    out = []
    # curated seeds first (best quality), mixed with discoveries so the page never runs dry
    while seeds or pool:
        if seeds and (rng.random() < 0.65 or not pool):
            out.append(seeds.pop())
        elif pool:
            out.append(pool.pop())
    return out


def _check(title, lang, used, min_chars, series_key=None):
    try:
        a = fetch(title, lang)
    except Exception as e:
        log(f"  fetch {title}: {e}")
        return None
    if not a or a["title"].lower() in used:
        return None
    if len(a["text"]) < min_chars:
        log(f"  skip {title}: too short ({len(a['text'])} chars)")
        return None
    ok, why = safety.topic_ok(a["title"], a["categories"], intro=a["text"][:300])
    a["sensitive"] = safety.is_sensitive(a["title"], a["categories"], a["text"][:300])
    if not ok:
        log(f"  skip {title}: {why}")
        return None
    return a


def pick(series_key, used_titles, seed=None, max_tries=12):
    """Yields articles best-first: (1) what is trending on Google / Wikipedia today, (2) the day's series,
    most-searched (Wikipedia views of the last 30 days) first."""
    from . import trending
    rng = random.Random(seed)
    used = {t.lower() for t in used_titles}
    lang = cfg()["topics"]["wiki_lang"]
    min_chars = cfg()["topics"]["min_article_chars"]
    from . import news
    from .insights import prefer_trending
    from .runner import next_slot
    if next_slot()[1] in cfg().get("news", {}).get("slots", []):
        for a in news.pick(used_titles):
            yield a
    picks = trending.trending_picks(used)[:6] if prefer_trending() else []
    for title, s_key, sc in picks:
        a = _check(title, lang, used, min_chars, s_key)
        if a and cfg()["series"].get(s_key, {}).get("live_rates"):
            from .money import add_live_rate
            a = add_live_rate(a)
        if a:
            a["series"], a["trending"] = s_key, True
            log(f"  TRENDING topic: {a['title']} ({s_key}, score {sc})")
            yield a
            used.add(a["title"].lower())
    cands = candidates(series_key, used, rng)[:max_tries]
    ranked = sorted(cands, key=lambda t: -trending.article_views(t, lang))
    for title in ranked:
        a = _check(title, lang, used, min_chars, series_key)
        if a and cfg()["series"].get(series_key, {}).get("live_rates"):
            from .money import add_live_rate
            a = add_live_rate(a)
        if a:
            a["series"], a["trending"] = series_key, False
            log(f"  topic: {a['title']} ({len(a['text'])} chars)")
            yield a
