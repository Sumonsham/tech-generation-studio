"""Hindi script from a Wikipedia article, with two fact-checks (code + a second AI pass)."""
import copy
import random
import re
import unicodedata

from . import llm, safety
from .motion.assets import icon_names
from .util import cfg, devanagari_ratio, log

TYPES = ["stat", "fact", "compare", "timeline", "list", "reveal", "myth", "map"]
HOOK_STYLES = ["a surprising number", "a curious question", "an 'imagine...' picture", "a link to something in the viewer's pocket or home", "a then-vs-now contrast", "a little-known detail"]

# Sign-offs: the channel name, never an ask (no "follow / like / share") - nothing a reviewer can call bait.
CTAS = [
    ("यह था आज का तथ्य, {page} पर।", "{page} • रोज़ नया तथ्य", "That was today's fact, on {page}."),
    ("मिलते हैं अगले तथ्य के साथ, {page} पर।", "अगला तथ्य जल्द", "See you with the next fact, on {page}."),
    ("विज्ञान और दुनिया की ऐसी ही बातें, {page} पर।", "{page}", "More such stories of science and the world, on {page}."),
]

PROMPT = """You are the head writer of "{page}", a Hindi Facebook page of science & technology facts.
Write ONE original vertical Reel (about 22-32 seconds of narration) about the Wikipedia article below.
Series: {series_label}.

HARD RULES
1. Use ONLY facts that are written in the article. Nothing from memory. No guesses, no exaggeration.
   Every scene must carry "source_quotes": 1-3 phrases COPIED EXACTLY (character for character, in English)
   from the article, 6-40 words each, that prove everything said in that scene. Never shorten a quote with
   "..." and never change a word. Every number or year you write must appear in that scene's quotes.
   Never use superlatives ("सबसे", "दुनिया का/में", "पहला", "इकलौता") unless a quote says exactly that.
2. Language: simple, warm, spoken Hindi (like a friendly teacher). The narration is read aloud ONLY in Hindi,
   so write EVERY narration word in Devanagari - also English names and tech words (ट्रांजिस्टर, इंटरनेट,
   एप्पल एम1, नासा). No Latin letters in any "narration". Write ALL numbers and years as digits (1947, 2300, 16).
3. The hook must create real curiosity about something TRUE in the article. No clickbait, no "शॉकिंग",
   no "यकीन नहीं होगा", no "100% सच", no fear, no false promise.
4. Never ask people to comment / like / share / tag (Meta treats it as engagement bait).
5. No religion, politics, violence, medical or money advice, no living person in a bad light.
   Sports / films: only records, history, numbers and making-of facts; write records "as of" the year the article
   gives; never a person's private life, rumours or controversies; no spoilers; never quote film dialogues or song
   lyrics; no betting or fantasy-team tips.
   History / geography: culture, science, architecture, nature and records only - never wars, battles, invasions,
   religion-vs-religion, caste, partition, colonial atrocities or disputed borders; describe places neutrally.
   Currency / economy: facts and history only (value, how it changed, which sectors grew, as the article says);
   if there is a "Live exchange rate" sentence, copy its numbers exactly and say the date ("21 Dec 2026 के रेट से");
   explain ups and downs ONLY with the reasons the article gives, neutrally - no blame on any government or party,
   no prediction, never advise buying, selling, trading or investing.
6. Every hook/scene also has "en": a natural English subtitle and "bn": a natural Bengali (বাংলা) subtitle, both
   with exactly the same meaning as its narration (shown at the bottom of the video). Use 0-9 digits everywhere.
7. Narration word counts: hook 8-12 words (the single most surprising true fact, first); each scene 11-16 words; total of hook + scenes 50-70 words.
8. {n_scenes} scenes, at least 3 DIFFERENT types, chosen from: stat, fact, compare, timeline, list, reveal, myth, map.
   Use "stat" only for a striking number, "compare" only when the article gives TWO numbers of the same kind,
   "timeline" only for 3-4 dated events, "list" for 3 short points, "reveal" for a "guess first" moment: a short
   question on screen, then the answer is revealed (both proven by the quotes), "myth" only when the article
   itself says a common belief is wrong.
   Use a "map" scene whenever the article names a real place that matters to the story ("place_en" = its exact
   English Wikipedia title, and that name must appear in the scene's source_quotes).
   Be creative like a top science YouTuber: vivid comparisons, a curiosity loop that pays off, a twist at the end.
9. On-screen text is SHORT (it is read in 2 seconds) and must match the narration.
10. "image_post" is a SEPARATE Facebook photo post (an infographic) about the same article but from another
   angle than the reel: 3 facts that are NOT simply the reel's lines (use other facts from the article when it has
   them), each fact also backed by the article; its caption must not repeat the reel's description.
11. "thumb_text": 2 very short Hindi lines for the cover image (max 12 characters each, the 2nd is the
   punchline), creating curiosity about a TRUE fact of the video, like a top YouTube thumbnail.
   "thumb_text_en": the same idea as one short English line for the cover (max 26 characters).
12. "icon" must be one name from this list: {icons}

OUTPUT: only JSON, exactly this shape:
{{
 "title": "Hindi title, max 60 characters",
 "hook": {{"narration": "...", "en": "English subtitle", "bn": "বাংলা সাবটাইটেল", "lines": ["2 or 3 short headline lines, max 18 characters each"], "icon": "...",
          "kicker": "very short tag, e.g. क्या आप जानते हैं?"}},
 "scenes": [
   {{"type": "stat", "narration": "...", "en": "...", "bn": "...", "value": "digits only, e.g. 1947", "prefix": "", "suffix": "short Hindi words under the number",
     "label": "one short line", "icon": "...", "source_quotes": ["..."]}},
   {{"type": "fact", "narration": "...", "en": "...", "bn": "...", "text": "the fact in max 90 characters", "icon": "...", "source_quotes": ["..."]}},
   {{"type": "compare", "narration": "...", "en": "...", "bn": "...", "title": "short", "unit": "",
     "a": {{"label": "short", "value": "digits", "display": "optional short Hindi form like 16 अरब"}},
     "b": {{"label": "short", "value": "digits", "display": ""}}, "source_quotes": ["..."]}},
   {{"type": "timeline", "narration": "...", "en": "...", "bn": "...", "title": "short", "points": [{{"year": "1947", "label": "max 30 characters"}}], "source_quotes": ["..."]}},
   {{"type": "list", "narration": "...", "en": "...", "bn": "...", "title": "short", "items": ["max 40 characters", "...", "..."], "source_quotes": ["..."]}},
   {{"type": "reveal", "narration": "...", "en": "...", "bn": "...", "question": "Hindi, max 50 characters", "answer": "Hindi, max 40 characters", "icon": "...", "source_quotes": ["..."]}}
,
   {{"type": "myth", "narration": "...", "en": "...", "bn": "...", "myth": "the wrong belief, Hindi, max 50 characters", "fact": "the truth, Hindi, max 60 characters", "icon": "...", "source_quotes": ["..."]}}
,
   {{"type": "map", "narration": "...", "en": "...", "bn": "...", "place_en": "English Wikipedia title", "place": "Hindi place name", "label": "Hindi, max 40 characters", "source_quotes": ["..."]}}
 ],
 "outro": {{"question": "one genuine, thoughtful question about this topic (max 70 characters) - not 'comment karo'",
            "question_en": "the same question in English", "question_bn": "the same question in Bengali"}},
 "image_post": {{"headline": "Hindi, max 40 characters", "headline_en": "English", "headline_bn": "Bengali", "icon": "...",
                "points": [{{"icon": "...", "text": "Hindi fact, max 60 characters", "en": "same in English, max 60", "bn": "same in Bengali, max 60"}},
                           {{"icon": "...", "text": "...", "en": "...", "bn": "..."}}, {{"icon": "...", "text": "...", "en": "...", "bn": "..."}}],
                "source_quotes": ["exact English phrases from the article that prove the 3 points"],
                "caption": "2-3 Hindi sentences for this photo post, different from the reel description",
                "caption_en": "the same in English", "caption_bn": "the same in Bengali"}},
 "thumb_text": ["line 1", "line 2"],
 "thumb_text_en": "short English line",
 "description": "2 short Hindi sentences for the Facebook caption (no hashtags here)",
 "description_en": "the same 2 sentences in English", "description_bn": "the same 2 sentences in Bengali",
 "hashtags": ["5 hashtags: 1 topic, 1 Hindi, 2 niche, 1 broad like #Facts"],
 "seo": {{"first_line": "Hindi caption first line (max 90 characters) starting with the main keyword, honest",
         "search_terms": ["6 short phrases people type to find this, Hindi / English / Hinglish"]}}
}}
{extra}
ARTICLE: {title}
{text}
"""

CHECK_PROMPT = """You are a strict fact-checker for a Hindi science video. For each PART below, compare the Hindi
narration and on-screen text with the English SOURCE quotes. Flag anything that is not supported by the quotes:
an invented fact, a wrong number or year, an exaggeration ("सबसे", "पहला", "दुनिया का" without support), or a
misleading hook, or an ENGLISH or BENGALI SUBTITLE whose meaning differs from the Hindi.
Translation and simplification are fine; a changed meaning is not.
The HOOK may only use facts found in any of the quotes.
Answer only JSON: {{"ok": true/false, "problems": [{{"part": "...", "why": "..."}}]}}

{parts}"""


# ----------------------------------------------------------------------------- helpers
DEV_DIGITS = str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯", "01234567890123456789")
BN_CTA = "আবার দেখা হবে নতুন তথ্যে, {page}-এ।"


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace("\u00a0", " ")
    s = re.sub(r"\[\d+\]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers(s):
    out = set()
    for m in NUM.findall((s or "").translate(DEV_DIGITS)):
        m = m.replace(",", "").rstrip(".")
        if m:
            out.add(m)
    return out


def _num_supported(n, pool):
    if n in pool:
        return True
    try:
        v = float(n)
    except ValueError:
        return True
    if v.is_integer() and 0 <= v <= 12:
        return True                        # "three" in English vs 3 in Hindi
    for p in pool:
        try:
            pv = float(p)
        except ValueError:
            continue
        for k in (1e3, 1e5, 1e6, 1e7, 1e9, 1e12):
            if abs(pv * k - v) < 1e-6 * max(1, v) or abs(v * k - pv) < 1e-6 * max(1, pv):
                return True
    return False


def visible_text(sc):
    parts = [sc.get(k, "") for k in ("text", "title", "label", "suffix", "prefix", "value", "question", "answer", "myth", "fact", "place")]
    parts += sc.get("items", [])
    for p in sc.get("points", []):
        parts += [str(p.get("year", "")), p.get("label", "")]
    for k in ("a", "b"):
        if isinstance(sc.get(k), dict):
            parts += [str(sc[k].get("value", "")), sc[k].get("label", ""), sc[k].get("display", "")]
    return " ".join(str(p) for p in parts if p)


# ----------------------------------------------------------------------------- validation
def validate(sc_json, series_cfg, page):
    """Clean the model's JSON. Returns (script, problems)."""
    probs = []
    s = sc_json
    icons = set(icon_names())
    fallback_icon = "light-bulb"
    for key in ("title", "hook", "scenes", "outro"):
        if key not in s:
            return None, [f"missing {key}"]
    h = s["hook"]
    h["lines"] = [l.strip() for l in h.get("lines", []) if l.strip()][:3] or [s["title"][:18]]
    h["kicker"] = (h.get("kicker") or "क्या आप जानते हैं?")[:24]
    if h.get("icon") not in icons:
        h["icon"] = fallback_icon
    sc_out = []
    for i, sc in enumerate(s["scenes"]):
        t = sc.get("type")
        if t not in TYPES:
            probs.append(f"scene {i}: bad type {t}")
            continue
        if not sc.get("narration"):
            probs.append(f"scene {i}: no narration")
            continue
        if sc.get("icon") not in icons:
            sc["icon"] = fallback_icon
        q = sc.get("source_quotes") or ([sc["source_quote"]] if sc.get("source_quote") else [])
        sc["source_quotes"] = [x for x in q if isinstance(x, str) and x.strip()]
        if t == "stat" and not sc.get("value"):
            probs.append(f"scene {i}: stat without value")
        if t == "compare":
            from .motion.scenes import parse_number
            a, b = sc.get("a") or {}, sc.get("b") or {}
            if parse_number(a.get("value")) is None or parse_number(b.get("value")) is None:
                probs.append(f"scene {i}: compare values must be numbers")
        if t == "timeline":
            pts = sc.get("points") or []
            if not 2 <= len(pts) <= 4:
                probs.append(f"scene {i}: timeline needs 2-4 points")
        if t == "map" and not (sc.get("place_en") and sc.get("place")):
            probs.append(f"scene {i}: map needs place_en and place")
        if t == "myth" and not (sc.get("myth") and sc.get("fact")):
            probs.append(f"scene {i}: myth needs myth and fact")
        if t == "reveal" and not (sc.get("question") and sc.get("answer")):
            probs.append(f"scene {i}: reveal needs question and answer")
        if t == "list":
            sc["items"] = [x for x in sc.get("items", []) if x][:4]
            if len(sc["items"]) < 2:
                probs.append(f"scene {i}: list needs 3 items")
        sc_out.append(sc)
    s["scenes"] = sc_out
    lo, hi = cfg()["script"]["scenes"]
    if not lo <= len(sc_out) <= hi + 1:
        probs.append(f"needs {lo}-{hi} scenes, got {len(sc_out)}")
    if len({x["type"] for x in sc_out}) < 3:
        probs.append("use at least 3 different scene types")
    q = (s["outro"].get("question") or "").strip()
    qe = (s["outro"].get("question_en") or "").strip()
    qb = (s["outro"].get("question_bn") or "").strip()
    narr, pill, en = random.choice(CTAS)
    page_hi = cfg().get("page_name_hi") or page
    s["outro"] = {"question": q, "narration": f"{q} {narr.format(page=page_hi)}".strip(), "cta": pill.format(page=page),
                  "en": f"{qe} {en.format(page=page)}".strip()}
    for part in [h] + sc_out:
        if not (part.get("en") or "").strip() or not (part.get("bn") or "").strip():
            probs.append("every hook/scene needs its English 'en' and Bengali 'bn' subtitle")
            break
    s["outro"]["bn"] = f"{qb} {BN_CTA.format(page=page)}".strip()
    s["outro"]["question_en"], s["outro"]["question_bn"] = qe, qb
    ip = s.get("image_post") or {}
    pts = [p for p in ip.get("points", []) if isinstance(p, dict) and p.get("text")][:3]
    for p in pts:
        if p.get("icon") not in icons:
            p["icon"] = fallback_icon
    if ip.get("icon") not in icons:
        ip["icon"] = h["icon"]
    ip["points"] = pts
    ip["source_quotes"] = [x for x in ip.get("source_quotes", []) if isinstance(x, str) and x.strip()]
    s["image_post"] = ip
    if len(pts) < 3 or not ip.get("headline"):
        probs.append("image_post needs a headline and 3 points")
    s["thumb_text"] = [x.strip()[:16] for x in (s.get("thumb_text") or []) if isinstance(x, str) and x.strip()][:2] \
        or h["lines"][:2]
    en = (s.get("thumb_text_en") or "").strip()
    if not en or len(en) > 30:
        en = " ".join((h.get("en") or "").split()[:4]).rstrip(",.") if not en else en[:30].rsplit(" ", 1)[0]
    s["thumb_text_en"] = en
    s["hashtags"] = [("#" + x.lstrip("#")).replace(" ", "") for x in s.get("hashtags", []) if x][: cfg()["publish"]["hashtags_max"]]
    if "#techgeneration" not in {t.lower() for t in s["hashtags"]}:
        s["hashtags"].append("#TechGeneration")
    seo = s.get("seo") if isinstance(s.get("seo"), dict) else {}
    s["seo"] = {"first_line": str(seo.get("first_line") or "").strip()[:120],
                "search_terms": [str(x).strip() for x in seo.get("search_terms", []) if str(x).strip()][:6]}
    words = len(h.get("narration", "").split()) + sum(len(x["narration"].split()) for x in sc_out)
    if words > 80:
        probs.append(f"too long: {words} words (max 70)")
    if words < 38:
        probs.append(f"too short: {words} words (min 50)")
    all_narr = " ".join([h.get("narration", "")] + [x["narration"] for x in sc_out])
    if devanagari_ratio(all_narr) < 0.75:
        probs.append("write the narration in Devanagari Hindi")
    return s, probs


def quote_ok(q, art):
    """Exact phrase from the article. A quote shortened with '...' passes only if every piece is in the article,
    in order, close together."""
    pieces = [norm(p).strip(" .\"'") for p in re.split(r"\.\.\.|…", q)]
    pieces = [p for p in pieces if p]
    if not pieces or sum(len(p) for p in pieces) < 15:
        return False
    pos = -1
    start = None
    for p in pieces:
        i = art.find(p, pos + 1)
        if i < 0:
            return False
        if start is None:
            start = i
        pos = i + len(p)
    return pos - start < 600


def factcheck_code(script, article_text):
    """Every quote must really be in the article; every number must come from the quotes."""
    probs = []
    art = norm(article_text)
    all_nums = set()
    for i, sc in enumerate(script["scenes"]):
        if not sc["source_quotes"]:
            probs.append(f"scene {i + 1}: no source_quotes")
            continue
        if sc["type"] == "map" and sc.get("place_en", "").lower() not in " ".join(sc["source_quotes"]).lower():
            probs.append(f"scene {i + 1}: the place name is not in its source quotes")
        pool = set()
        for q in sc["source_quotes"]:
            if not quote_ok(q, art):
                probs.append(f"scene {i + 1}: quote not found word-for-word in the article (no '...', no edits): "
                             f"\"{q[:90]}\"")
            pool |= numbers(q)
        all_nums |= pool
        for n in numbers(sc["narration"] + " " + visible_text(sc)):
            if not _num_supported(n, pool):
                probs.append(f"scene {i + 1}: number {n} is not in its source quotes")
    ip = script.get("image_post") or {}
    ipool = set()
    for q in ip.get("source_quotes", []):
        if not quote_ok(q, art):
            probs.append(f"image_post: quote not found word-for-word in the article (no '...', no edits): \"{q[:90]}\"")
        ipool |= numbers(q)
    for p in ip.get("points", []) + [{"text": ip.get("headline", "")}]:
        for n in numbers(" ".join([p.get("text", ""), p.get("en", ""), p.get("bn", "")])):
            if not _num_supported(n, ipool | all_nums):
                probs.append(f"image_post: number {n} is not in any source quote")
    h = script["hook"]
    art_nums = numbers(article_text)
    for n in numbers(h["narration"] + " " + " ".join(h["lines"]) + " " + " ".join(script.get("thumb_text", []))):
        if not _num_supported(n, all_nums | art_nums):
            probs.append(f"hook: number {n} is not in any source quote")
    return probs


def factcheck_ai(script, lead=""):
    parts = []
    allq = []
    for i, sc in enumerate(script["scenes"]):
        allq += sc["source_quotes"]
        parts.append(f"PART scene {i + 1}\nHINDI: {sc['narration']}\nENGLISH SUBTITLE: {sc.get('en', '')}\n"
                     f"BENGALI SUBTITLE: {sc.get('bn', '')}\n"
                     f"ON SCREEN: {visible_text(sc)}\nSOURCE: {' | '.join(sc['source_quotes'])}")
    h = script["hook"]
    parts.insert(0, f"PART hook\nHINDI: {h['narration']}\nENGLISH SUBTITLE: {h.get('en', '')}\n"
                    f"ON SCREEN: {' / '.join(h['lines'])}\nSOURCE: {' | '.join(allq)} | ARTICLE LEAD: {lead[:1500]}")
    ip = script.get("image_post") or {}
    if ip:
        parts.append(f"PART image_post\nHINDI: {ip.get('headline', '')} / " + " / ".join(p['text'] for p in ip['points'])
                     + f"\nSOURCE: {' | '.join(ip.get('source_quotes', []) + allq)}")
    js = llm.ask_json(CHECK_PROMPT.format(parts="\n\n".join(parts)), temperature=0.1)
    if js.get("ok") is True and not js.get("problems"):
        return []
    return [f"{p.get('part')}: {p.get('why')}" for p in js.get("problems", [])] or ([] if js.get("ok") else ["checker said not ok"])


def _check(raw, article, scfg, page):
    script, probs = validate(copy.deepcopy(raw), scfg, page)
    if script is None:
        return None, probs
    probs += factcheck_code(script, article["text"])
    ok, bad = safety.check_script(script)
    if not ok:
        probs.append("remove these words: " + ", ".join(bad))
    return script, probs


def image_post_from_scenes(script):
    """The photo post always exists: if its own facts could not be proven, it is built from the video's
    proven scenes (same facts, shown as an infographic)."""
    pts = []
    for sc in script["scenes"]:
        txt = sc.get("text") or sc.get("label") or sc.get("answer") or sc.get("title") or ""
        if sc["type"] == "stat" and sc.get("value"):
            txt = f"{sc['value']} {sc.get('suffix', '')} - {sc.get('label', '')}".strip(" -")
        txt = (txt or sc["narration"])[:70]
        pts.append({"icon": sc.get("icon", "light-bulb"), "text": txt,
                    "en": (sc.get("en") or "")[:80], "bn": (sc.get("bn") or "")[:80]})
        if len(pts) == 3:
            break
    ip = script.setdefault("image_post", {})
    ip.update({"points": pts, "headline": script.get("title", "")[:40],
               "headline_en": script.get("thumb_text_en", ""), "headline_bn": "",
               "caption": ip.get("caption") or script.get("description", ""),
               "caption_en": ip.get("caption_en") or script.get("description_en", ""),
               "caption_bn": ip.get("caption_bn") or script.get("description_bn", ""),
               "icon": script["hook"].get("icon", "light-bulb"), "source_quotes": []})
    log("  photo post built from the proven scenes")


def safe_hook(script, article):
    """A hook that states no fact at all (nothing to prove) - used only if the written hook cannot be proven."""
    t = article["title"]
    script["hook"].update({
        "narration": f"आज जानिए {script.get('title') or t} से जुड़ी कुछ ऐसी बातें, जो बहुत कम लोग जानते हैं।",
        "en": f"Today: a few things about {t} that very few people know.",
        "bn": f"আজ জানুন {t} নিয়ে এমন কিছু কথা, যা খুব কম মানুষ জানে।",
        "lines": [script["hook"].get("lines", ["आज का तथ्य"])[0][:18], "कम लोग जानते हैं!"]})
    log("  hook could not be proven -> neutral hook used")


def write(article, series_key, page, extra_rules="", max_attempts=None):
    """ONE script call. Then only cheap fixes: code repairs (drop what cannot be proven), at most ONE AI repair,
    a neutral hook if the hook cannot be proven. -> script, or ValueError only if nothing usable is left."""
    from . import doctor
    scfg = cfg()["series"][series_key]
    lo, hi = cfg()["script"]["scenes"]
    min_scenes = max(3, lo - 1)
    if article.get("news"):
        extra_rules += ("\nTHIS IS A NEWS STORY. Say only what the news reports state, name the date, attribute claims "
                        "to the outlets, no speculation, rewrite in your own words. Background facts come from Wikipedia.")
    if article.get("sensitive"):
        extra_rules += ("\nSENSITIVE TOPIC (" + ", ".join(article["sensitive"][:5]) + "): tell only neutral, verified facts "
                        "(what, when, where, records, numbers); no graphic or violent details, no blame on any person, "
                        "group, religion, party or country, no opinion, no prediction, respectful tone; for a person "
                        "only career facts and achievements.")
    prompt = PROMPT.format(page=page, series_label=scfg["label"], n_scenes=f"{lo}-{hi}",
                           icons=", ".join(icon_names()), title=article["title"], text=article["text"][:15000],
                           extra=extra_rules)
    raw = llm.ask_json(prompt, temperature=0.8)
    script, probs = _check(raw, article, scfg, page)
    if script is None or (probs and not all(p.startswith(("scene", "image_post", "hook")) for p in probs)):
        raw = doctor.repair_script(raw, probs, article)            # the ONE AI repair
        script, probs = _check(raw, article, scfg, page)
        if script is None:
            raise ValueError(f"unusable script: {probs[:3]}")
    if probs:
        probs = doctor.prune(script, probs, article["text"], min_scenes=min_scenes)
    if any(p.startswith("hook") for p in probs):
        safe_hook(script, article)
        probs = factcheck_code(script, article["text"])
    ok, bad = safety.check_script(script)
    if not ok:
        raise ValueError(f"policy words: {bad}")
    hard = [p for p in probs if not p.startswith("image_post") and "subtitle" not in p and "too " not in p]
    if hard:
        raise ValueError(f"facts could not be proven: {hard[:3]}")
    if any(p.startswith("image_post") for p in probs) or len((script.get("image_post") or {}).get("points", [])) < 3:
        image_post_from_scenes(script)                           # rebuilt only from already-proven scenes
    # one AI fact-check; flagged scenes are dropped, a flagged hook is replaced - no rewriting loops
    for p in factcheck_ai(script, article["text"][:1500]):
        m = re.match(r"\s*scene (\d+)", p, re.I)
        if m and len(script["scenes"]) > min_scenes:
            k = int(m.group(1)) - 1
            if 0 <= k < len(script["scenes"]):
                log(f"  fact-check: dropped scene {k + 1} ({p[:80]})")
                script["scenes"][k]["_drop"] = True
        elif re.match(r"\s*hook", p, re.I):
            safe_hook(script, article)
        elif re.match(r"\s*image", p, re.I):
            script["image_post"]["_rebuild"] = True
    script["scenes"] = [s for s in script["scenes"] if not s.pop("_drop", False)]
    if script.get("image_post", {}).pop("_rebuild", False):
        image_post_from_scenes(script)
    from . import geo
    geo.resolve(script)
    log(f"  script ready ({len(script['scenes'])} scenes)")
    return script


TRANSLIT = """These words appear inside Hindi narration that will be read aloud by a Hindi voice. Write each one in
Devanagari exactly as an Indian Hindi speaker says it (brand / English words the Indian way, letters as Hindi
letter names, e.g. "MOSFET" -> "मॉसफेट", "Apple" -> "एप्पल", "M1" -> "एम1", "NASA" -> "नासा", "Wi-Fi" -> "वाई-फ़ाई").
Keep digits as digits. Answer only JSON: {{"map": {{"word": "देवनागरी"}}}}
WORDS: {words}"""

LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z0-9'’\-\.]*")


def hindi_only(script):
    """The voice speaks only Hindi: any Latin word left in a narration is written in Devanagari first."""
    parts = [script["hook"]] + script["scenes"] + [script["outro"]]
    words = sorted({w.rstrip(".") for p in parts for w in LATIN_WORD.findall(p.get("narration", ""))})
    if not words:
        return script
    try:
        mp = llm.ask_json(TRANSLIT.format(words=", ".join(words)), temperature=0.1).get("map", {})
    except Exception as e:
        log(f"  transliteration skipped: {e}")
        return script
    for p in parts:
        t = p.get("narration", "")
        for w in sorted(words, key=len, reverse=True):
            d = mp.get(w)
            if d and not LATIN_WORD.search(d):
                t = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", d, t)
        p["narration"] = t
    log(f"  Hindi-only voice: {len(words)} English words written in Devanagari")
    return script
