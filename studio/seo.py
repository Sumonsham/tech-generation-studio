"""SEO for Facebook search & recommendations: keyword-first caption line, search terms people actually type
(Hindi + English + Hinglish), and a balanced hashtag set. Uses today's trending searches as context."""
from . import llm, safety
from .util import cfg, log

PROMPT = """You are the SEO editor of "{page}", a Hindi facts page on Facebook (Reels).
Make the post easy to FIND in Facebook search and easy to RECOMMEND, without clickbait.
Topic (Wikipedia): {topic}
Video title (Hindi): {title}
What the video says: {summary}
People in India are searching these right now (use only if truly related): {trends}

Rules: honest (only what the video says), no "शॉकिंग", no "100% सच", never ask for likes/comments/shares/tags.
Answer only JSON:
{{"first_line": "Hindi line (max 90 characters) that starts with the main keyword and makes people want to watch",
  "search_terms": ["6 short phrases people type, mix Hindi / English / Hinglish, e.g. 'transistor kya hai', 'transistor facts in hindi'"],
  "hashtags": ["#exactly5: 1 topic tag, 1 Hindi tag, 2 niche tags, 1 broad tag like #Facts or #Science (no spaces)"]}}"""


def optimise(script, article, trends=None):
    page = cfg()["page_name"]
    summary = " ".join([script["hook"]["narration"]] + [s["narration"] for s in script["scenes"]])[:1200]
    try:
        js = llm.ask_json(PROMPT.format(page=page, topic=article["title"], title=script["title"], summary=summary,
                                        trends=", ".join((trends or [])[:15]) or "-"), temperature=0.4)
    except Exception as e:
        log(f"  SEO skipped: {e}")
        return script
    first = (js.get("first_line") or "").strip()
    terms = [t.strip() for t in js.get("search_terms", []) if isinstance(t, str) and t.strip()][:6]
    tags = []
    for t in js.get("hashtags", []):
        t = "#" + str(t).lstrip("#").replace(" ", "")
        if len(t) > 2 and t.lower() not in {x.lower() for x in tags}:
            tags.append(t)
    if "#techgeneration" not in {t.lower() for t in tags}:
        tags.append("#TechGeneration")
    blob = " ".join([first, *terms, *tags])
    bad = safety.text_problems(blob)
    if bad:
        log(f"  SEO words rejected {bad}: keeping the plain caption")
        return script
    script["seo"] = {"first_line": first, "search_terms": terms}
    script["hashtags"] = tags[: cfg()["publish"]["hashtags_max"] + 1]
    log(f"  SEO: {first} | {terms[:3]} | {script['hashtags']}")
    return script
