"""Trending incidents (science / tech / space): used only when TWO different outlets report the same event.
Wikipedia background is added so every line of the script can be proven from the text."""
import datetime as dt
import email.utils
import html
import re
import xml.etree.ElementTree as ET

import requests

from . import safety
from .topics import UA, fetch
from .util import cfg, log

# no death / crime / war stories: they risk limited monetisation
SKIP = re.compile(r"\b(dead|dies|died|death|kill\w*|murder\w*|war|attack\w*|rape\w*|suicide|crash\w*|shoot\w*|arrest\w*|"
                  r"court|lawsuit|election\w*)\b", re.I)
STOP = set("the a an of to in on for and or with from how why what is are was new says after its his her as at by".split())


def words(t):
    return {w for w in re.findall(r"[a-z0-9]{3,}", t.lower()) if w not in STOP}


def read_feed(name, url, max_age_h):
    r = requests.get(url, headers=UA, timeout=20)
    r.raise_for_status()
    now = dt.datetime.now(dt.timezone.utc)
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        title = html.unescape(it.findtext("title") or "").strip()
        summary = re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))
        summary = re.sub(r"\s+", " ", summary).strip()
        try:
            when = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=dt.timezone.utc)
        except (TypeError, ValueError):
            continue
        if title and len(summary) > 60 and (now - when).total_seconds() < max_age_h * 3600:
            out.append({"source": name, "title": title, "summary": summary, "url": it.findtext("link") or "",
                        "date": f"{when:%d %b %Y}"})
    return out


def clusters(items):
    """Same event in 2+ different outlets, biggest first."""
    out, seen = [], set()
    for i, a in enumerate(items):
        if i in seen:
            continue
        group = [a]
        for j in range(i + 1, len(items)):
            b = items[j]
            common = words(a["title"]) & words(b["title"])
            if j not in seen and len(common) >= 3 and b["source"] not in {g["source"] for g in group}:
                group.append(b)
                seen.add(j)
        if len(group) >= 2:
            out.append(group)
    return sorted(out, key=len, reverse=True)


def background(title):
    """A Wikipedia article whose name really appears in the headline."""
    js = requests.get("https://en.wikipedia.org/w/api.php", headers=UA, timeout=20, params={
        "action": "query", "list": "search", "srsearch": title, "srlimit": "5", "format": "json"}).json()
    for hit in js.get("query", {}).get("search", []):
        name = re.sub(r" \(.*\)$", "", hit["title"])
        if len(name) > 3 and name.lower() in title.lower():
            return fetch(hit["title"])
    return None


def pick(used):
    n = cfg().get("news", {})
    if not n.get("enabled"):
        return
    items = []
    for name, url in n.get("feeds", {}).items():
        try:
            items += read_feed(name, url, n.get("max_age_hours", 48))
        except Exception as e:
            log(f"  news feed {name}: {e}")
    old = [words(t) for t in used]
    for g in clusters(items)[:5]:
        head = g[0]["title"]
        if SKIP.search(" ".join(x["title"] + " " + x["summary"] for x in g)):
            continue
        if any(len(words(head) & o) >= 3 for o in old) or not safety.topic_ok(head, [], g[0]["summary"])[0]:
            continue
        try:
            bg = background(head)
        except Exception as e:
            log(f"  news background: {e}")
            continue
        if not bg:
            continue
        report = "\n".join(f"News report, {x['date']}, {x['source']}: {x['title']}. {x['summary']}" for x in g)
        log(f"  NEWS topic ({len(g)} outlets): {head}")
        yield {"title": head, "url": g[0]["url"], "series": "news", "trending": True, "news": True,
               "sources": [(x["source"], x["url"]) for x in g], "categories": bg["categories"],
               "text": report + "\n\nBACKGROUND (Wikipedia):\n" + bg["text"][:9000],
               "background_url": bg["url"], "sensitive": safety.is_sensitive(head, [], g[0]["summary"])}
