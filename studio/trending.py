"""What people are searching for RIGHT NOW: Google Trends (India) + Wikipedia's most-viewed articles.

Only topics that are safe for monetisation and fit a facts page survive: no living people, no news tragedies,
no politics / religion / films / celebrities. An AI editor picks the ones a "Tech Generation" viewer would love,
and the rest of the run treats them like any other article (fact-checked from Wikipedia)."""
import datetime as dt
import re
import xml.etree.ElementTree as ET

import requests

from . import llm
from .topics import UA, api
from .util import cfg, log

SKIP = re.compile(r"^(Main Page|Special:|Wikipedia:|Portal:|File:|Help:|Template:|Category:|Talk:|User:|List of|Lists of|"
                  r"Deaths in|\d{4}( in |$)|.*\(TV series\)|.*\(song\)|.*\(album\)|.*season\b|.*election)", re.I)


def wiki_top(lang="en", days_back=1, limit=250):
    d = dt.datetime.utcnow().date() - dt.timedelta(days=days_back)
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{lang}.wikipedia/all-access/"
           f"{d.year}/{d.month:02d}/{d.day:02d}")
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    arts = r.json()["items"][0]["articles"]
    out = []
    for a in arts:
        t = a["article"].replace("_", " ")
        if SKIP.match(t) or a["article"] in ("-",):
            continue
        out.append((t, int(a["views"])))
        if len(out) >= limit:
            break
    return out


def google_trends(geo="IN"):
    r = requests.get(f"https://trends.google.com/trending/rss?geo={geo}", headers=UA, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        traffic = 0
        for ch in it:
            if ch.tag.endswith("approx_traffic"):
                traffic = int(re.sub(r"\D", "", ch.text or "0") or 0)
        if title:
            out.append((title, traffic))
    return out


def article_views(title, lang="en", days=30):
    end = dt.datetime.utcnow().date() - dt.timedelta(days=1)
    start = end - dt.timedelta(days=days)
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/all-access/user/"
           f"{requests.utils.quote(title.replace(' ', '_'), safe='')}/daily/{start:%Y%m%d}00/{end:%Y%m%d}00")
    try:
        r = requests.get(url, headers=UA, timeout=20)
        if r.status_code != 200:
            return 0
        return sum(i["views"] for i in r.json().get("items", []))
    except Exception:
        return 0


def wiki_search(term, lang="en"):
    js = api({"action": "query", "list": "search", "srsearch": term, "srlimit": "1", "srnamespace": "0"}, lang)
    hits = js.get("query", {}).get("search", [])
    return hits[0]["title"] if hits else None


EDITOR = """You are the editor of "{page}", a Hindi Facebook page of amazing FACTS about technology, science, space,
inventions, engineering and nature. Below are the topics people are searching for the most right now
(Google Trends India + Wikipedia most-viewed, with search/view counts).

Pick up to 8 topics that would make a great, SAFE fact video: things, places, discoveries, technologies, missions,
animals, natural phenomena, historic inventions, big structures, events in science/space/tech; CRICKET (tournaments,
grounds, rules, records, a great player's career records) as series "cricket"; FILMS (a film, its making,
box office, visual effects, awards, a famous actor's film records) as series "cinema"; HISTORY (ancient
civilisations, monuments, old science, heritage sites) as "history"; GEOGRAPHY (rivers, mountains, oceans, islands,
deserts, weather records, places) as "geography"; a country's currency or economy (value vs dollar, growth story, sectors) as "money";
any other safe general-knowledge topic as "gk".
NEVER pick: wars, battles, invasions, partition, freedom-struggle politics, disputed borders, gossip or a celebrity's private life, a controversy / scandal / court case / match-fixing, a TV show or
song, a politician/party/election, religion, a crime, war, accident, disaster, death or any tragedy, a disease or
medicine, betting/fantasy-sports/crypto/stock tips, adult content, piracy / torrent / shadow-library / hacking sites, government ID or
schemes, a company or app as a brand (Google, YouTube, Hotstar...) unless it is a technology itself, or anything
illegal. When in doubt, leave it out - an empty list is fine.
Give each pick the matching series key: {series_keys}.
Answer only JSON: {{"picks": [{{"title": "exact title from the list", "series": "key", "why": "few words"}}]}}

TOPICS:
{topics}"""


LAST_TERMS = []          # today's searches, reused by the SEO step


def trending_picks(used):
    """-> [(wikipedia_title, series_key, score)] best first. Empty list if anything fails."""
    tcfg = cfg().get("trending", {})
    if not tcfg.get("enabled", True):
        return []
    lines, score = [], {}
    try:
        try:
            top = wiki_top("en", 1, tcfg.get("wiki_top_n", 200))
        except Exception:
            top = wiki_top("en", 2, tcfg.get("wiki_top_n", 200))     # yesterday's list is published a few hours late
        for t, v in top:
            if t.lower() not in used:
                lines.append(f"[wikipedia {v} views] {t}")
                score[t] = v
    except Exception as e:
        log(f"  wikipedia top: {e}")
    gmap = {}
    try:
        for term, traffic in google_trends(tcfg.get("geo", "IN"))[:30]:
            lines.append(f"[google india {traffic}+ searches] {term}")
            gmap[term] = traffic
    except Exception as e:
        log(f"  google trends: {e}")
    if not lines:
        return []
    keys = ", ".join(cfg()["series"].keys())
    try:
        js = llm.ask_json(EDITOR.format(page=cfg()["page_name"], series_keys=keys, topics="\n".join(lines)), 0.3)
    except Exception as e:
        log(f"  trending editor failed: {e}")
        return []
    out = []
    for p in js.get("picks", []):
        t, s = (p.get("title") or "").strip(), p.get("series")
        if s not in cfg()["series"] or not t:
            continue
        if t in gmap:                                  # a Google search term -> its Wikipedia article
            try:
                wt = wiki_search(t)
            except Exception:
                wt = None
            if not wt:
                continue
            out.append((wt, s, gmap[t] * 10))
        else:
            out.append((t, s, score.get(t, 0)))
    LAST_TERMS[:] = [l.split("] ", 1)[-1] for l in lines[:40]]
    out = [o for o in out if o[0].lower() not in used]
    out.sort(key=lambda o: -o[2])
    log(f"  trending picks: {[(o[0], o[1]) for o in out]}")
    return out
