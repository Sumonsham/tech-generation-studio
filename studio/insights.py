"""The bot watches its own results and adjusts itself.

1. collect(): reads each published Reel's Facebook Insights (plays, reach, average watch time, follows, likes /
   comments / shares) and stores them in data/episodes.json.
2. learn(): scores every video (plays x how much of it people watched + follows + interactions) and finds what
   works on THIS page: which series, colours, background, transition, morning vs evening, trending vs evergreen,
   short vs long, and which hooks. Saved to data/learning.json.
3. The next videos use it automatically (runner / style / script): better series get more slots, looks that hold
   viewers are chosen more often, the length moves toward what people finish, and the writer sees the best hooks.
Always keeps some exploration, so the bot keeps finding new winners instead of repeating one formula."""
import datetime as dt
import math
import os
import random
import statistics

import requests

from .util import DATA, cfg, env, load_json, log, save_json
from . import dedupe

LEARN = DATA / "learning.json"
METRICS = ["blue_reels_play_count", "fb_reels_total_plays", "post_impressions_unique", "post_video_avg_time_watched",
           "post_video_followers", "post_video_social_actions", "fb_reels_replay_count"]
MIN_N = 2           # a value needs this many videos before it may change anything


def graph():
    return f"https://graph.facebook.com/{cfg()['publish']['graph_api_version']}"


def _value(v):
    if isinstance(v, dict):
        return sum(x for x in v.values() if isinstance(x, (int, float)))
    return v if isinstance(v, (int, float)) else 0


def fetch(video_id):
    token = env("FB_PAGE_TOKEN")
    out = {}

    def ask(metrics):
        r = requests.get(f"{graph()}/{video_id}/video_insights", params={"metric": ",".join(metrics),
                                                                          "access_token": token}, timeout=30).json()
        if "error" in r:
            raise RuntimeError(r["error"].get("message", ""))
        for d in r.get("data", []):
            vals = d.get("values") or [{}]
            out[d["name"]] = _value(vals[-1].get("value", 0))

    try:
        ask(METRICS)
    except Exception:
        for m in METRICS:                     # some metrics are not offered for every video: ask one by one
            try:
                ask([m])
            except Exception:
                pass
    try:
        st = requests.get(f"{graph()}/{video_id}", params={"fields": "status,length", "access_token": token},
                          timeout=30).json()
        out["video_status"] = (st.get("status") or {}).get("video_status")
        if st.get("length"):
            out["length"] = float(st["length"])
    except Exception:
        pass
    return out


def collect(max_age_days=30):
    if not env("FB_PAGE_TOKEN"):
        log("insights: no FB_PAGE_TOKEN")
        return 0
    hist = dedupe.history()
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    n = 0
    for e in hist:
        vid = e.get("facebook_id")
        if not vid or e.get("mode") != "auto":
            continue
        try:
            age = now - dt.datetime.fromisoformat(e["date"])
        except Exception:
            continue
        if age < dt.timedelta(hours=20) or age > dt.timedelta(days=max_age_days):
            continue
        st = fetch(vid)
        if st:
            e["stats"] = st
            e["stats_at"] = now.isoformat(timespec="minutes")
            n += 1
            if st.get("video_status") == "error":
                log(f"  ⚠ reel {vid} ({e['topic']}) failed on Facebook's side")
    save_json(dedupe.HISTORY, hist)
    log(f"insights: updated {n} videos")
    return n


def score(e):
    s = e.get("stats") or {}
    plays = s.get("blue_reels_play_count") or s.get("fb_reels_total_plays") or s.get("post_impressions_unique") or 0
    dur = float(e.get("duration") or s.get("length") or 45)
    avg = float(s.get("post_video_avg_time_watched") or 0)
    if avg > 1000:                        # Facebook gives milliseconds
        avg /= 1000
    watch = min(1.0, avg / dur) if dur else 0
    return math.log1p(plays) * (0.5 + watch) + 3 * math.log1p(s.get("post_video_followers") or 0) \
        + 0.8 * math.log1p(s.get("post_video_social_actions") or 0), watch


def _dims(e):
    look = (e.get("look") or "//").split("/")
    hour = int(e["date"][11:13]) if len(e.get("date", "")) > 12 else 9
    dur = float(e.get("duration") or 45)
    return {"series": e.get("series"), "palette": look[0], "motif": look[1] if len(look) > 1 else "",
            "transition": look[2] if len(look) > 2 else "", "slot": "morning" if hour < 14 else "evening",
            "trending": "yes" if e.get("trending") else "no",
            "length": "short" if dur < 40 else ("medium" if dur < 50 else "long")}


def learn():
    eps = [e for e in dedupe.history() if e.get("stats")]
    res = {"updated": dt.datetime.utcnow().isoformat(timespec="minutes") + "Z", "videos": len(eps), "dims": {}}
    if len(eps) < 3:
        res["note"] = "need at least 3 published reels with insights"
        save_json(LEARN, res)
        return res
    scored = [(score(e)[0], score(e)[1], e) for e in eps]
    allm = statistics.mean(s for s, _, _ in scored) or 1e-9
    groups = {}
    for s, w, e in scored:
        for k, v in _dims(e).items():
            groups.setdefault(k, {}).setdefault(v, []).append(s)
    for k, vals in groups.items():
        res["dims"][k] = {}
        for v, ss in vals.items():
            prior = 2                                  # shrink small samples toward the page average
            mean = (sum(ss) + prior * allm) / (len(ss) + prior)
            res["dims"][k][v] = {"n": len(ss), "mean": round(mean, 3),
                                 "mult": round(max(0.5, min(1.8, mean / allm)), 3)}
    best = sorted(scored, key=lambda x: -x[0])
    res["top_hooks"] = [b[2].get("hook", "") for b in best[:3] if b[2].get("hook")]
    res["weak_hooks"] = [b[2].get("hook", "") for b in best[-3:] if b[2].get("hook")]
    res["avg_watch"] = round(statistics.mean(w for _, w, _ in scored), 3)
    res["top"] = [{"topic": b[2]["topic"], "score": round(b[0], 2), "watch": round(b[1], 2)} for b in best[:5]]
    res["bottom"] = [{"topic": b[2]["topic"], "score": round(b[0], 2), "watch": round(b[1], 2)} for b in best[-5:]]
    save_json(LEARN, res)
    log(f"learned from {len(eps)} videos; avg watch {res['avg_watch']:.0%}")
    return res


# ------------------------------------------------------------------ used by the rest of the bot
def learning():
    return load_json(LEARN, {})


def mult(dim, value):
    d = learning().get("dims", {}).get(dim, {}).get(value)
    if not d or d["n"] < MIN_N:
        return 1.0
    return d["mult"]


def weighted_choice(rng, dim, options):
    w = [mult(dim, o) for o in options]
    return rng.choices(options, weights=w, k=1)[0]


def adjust_series(planned, rng=None):
    rng = rng or random.Random()
    d = learning().get("dims", {}).get("series", {})
    ok = {k: v for k, v in d.items() if v["n"] >= 3 and cfg()["series"].get(k, {}).get("seeds")}
    if planned in ok and ok[planned]["mult"] < 0.75 and rng.random() < 0.6:
        best = max(ok, key=lambda k: ok[k]["mult"])
        if best != planned:
            log(f"  insights: '{planned}' is weak on this page ({ok[planned]['mult']}x) -> '{best}' ({ok[best]['mult']}x)")
            return best
    return planned


def prefer_trending(rng=None):
    rng = rng or random.Random()
    d = learning().get("dims", {}).get("trending", {})
    y, n = d.get("yes"), d.get("no")
    if y and n and y["n"] >= 3 and n["n"] >= 3 and n["mult"] > y["mult"] * 1.3:
        return rng.random() < 0.5
    return True


LAST_STYLE = [None]


def writer_notes():
    L = learning()
    notes = []
    from .script import HOOK_STYLES
    used = [e.get("hook_style") for e in dedupe.history()[-3:]]
    style = random.choice([h for h in HOOK_STYLES if h not in used] or HOOK_STYLES)
    LAST_STYLE[0] = style
    notes.append(f"Hook style for THIS video: {style} (true to the article).")
    recent = [e.get("types") for e in dedupe.history()[-5:] if e.get("types")]
    if recent:                         # never the same template twice in a row (Meta: no mass-produced look)
        notes.append("Use a scene order DIFFERENT from these recent videos: "
                     + " | ".join(" > ".join(t) for t in recent))
    if L.get("top_hooks"):
        notes.append("Hooks that worked best on this page (learn the STYLE, never copy): "
                     + " || ".join(L["top_hooks"]))
    if L.get("weak_hooks"):
        notes.append("Hooks that did badly (avoid this style): " + " || ".join(L["weak_hooks"]))
    ln = L.get("dims", {}).get("length", {})
    if ln.get("short", {}).get("n", 0) >= MIN_N and ln["short"]["mult"] > max(ln.get("long", {}).get("mult", 1), 1.15):
        notes.append("Short videos are watched more here: keep hook + scenes to 75-95 words.")
    return "\n".join(notes)


def report_md():
    L = learning()
    if not L.get("dims"):
        return f"**Insights:** {L.get('note', 'no data yet')}"
    lines = [f"### 📈 Insights ({L['videos']} reels, avg watched {L.get('avg_watch', 0):.0%})"]
    for k, vals in L["dims"].items():
        lines.append(f"- **{k}**: " + ", ".join(f"{v} {d['mult']}x (n={d['n']})" for v, d in
                                                  sorted(vals.items(), key=lambda x: -x[1]['mult'])))
    lines.append("- **best**: " + ", ".join(f"{t['topic']} ({t['watch']:.0%})" for t in L.get("top", [])))
    lines.append("- **weakest**: " + ", ".join(f"{t['topic']} ({t['watch']:.0%})" for t in L.get("bottom", [])))
    return "\n".join(lines)


def run():
    collect()
    learn()
    md = report_md()
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(md + "\n")
    print(md)
