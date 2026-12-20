"""The self-repair engine ("doctor").

When a check fails, the bot does not give up on the video. The doctor looks at WHAT failed and repairs only that:
  * fact-check / quote / number problems -> first a precise code fix (drop a bad quote, drop a weak scene),
    then an AI repair that rewrites only the broken parts from the article's exact sentences;
  * too long / too short -> the narration is tightened or extended (same facts), the voice is made again;
  * policy words, clickbait, bait or a reviewer's complaint about title / captions / cover -> the AI rewrites
    those texts honestly and they are checked again;
  * black / static frames or a visual complaint -> the video is drawn again with a different look;
  * quiet / missing voice -> the voice is made again.
Every repaired version goes through ALL the checks again. Only when repairs are used up does the bot move on to
the next topic - nothing that breaks a rule is ever posted."""
import copy
import json
import re

from . import llm
from .util import log

REPAIR = """You are the repair engineer of a Hindi facts-video studio. The script JSON below failed some checks.
Fix ONLY what the problems mention; keep everything else exactly the same (same keys, same scene types, same order).
How to fix:
- a quote "not found" -> replace it with a sentence copied EXACTLY (word for word, no "...") from the ARTICLE that
  proves the scene, or change the scene so it only says what an exact sentence proves;
- a number not in its quotes -> use the number from the quote, or add the exact sentence that contains it;
- an exaggeration / unsupported claim -> say exactly what the source says, no superlatives;
- a missing English "en" or Bengali "bn" subtitle -> add a faithful translation of that narration;
- words that break policy -> rephrase calmly and honestly.
Return the WHOLE corrected JSON only.

PROBLEMS:
{problems}

SCRIPT JSON:
{script}

ARTICLE (source of truth):
{article}"""

LENGTH = """Rewrite only the "narration", "en" and "bn" of the hook and every scene of this Hindi facts script so the
total narration of hook + scenes is {target} words ({why}). Keep the same facts, numbers, scene order and meaning;
add nothing that is not already in the scene's source_quotes. Narration stays in Devanagari only.
Return the WHOLE JSON only.

SCRIPT JSON:
{script}"""

TEXTS = """A Meta monetisation reviewer rejected some TEXT of a Hindi science-facts Facebook post:
{problems}
Rewrite ONLY these fields so they are honest, calm, not clickbait, no engagement bait, no sensational words,
same facts: "title", "description", "description_en", "description_bn", "thumb_text" (2 short Hindi lines),
"thumb_text_en", "hashtags" (max 5), and image_post "headline", "headline_en", "headline_bn", "caption",
"caption_en", "caption_bn". Return JSON with only those keys (image_post fields inside "image_post").

CURRENT:
{current}"""


def _scene_no(p):
    m = re.match(r"scene (\d+)", p)
    return int(m.group(1)) - 1 if m else None


def prune(script, probs, article_text, min_scenes=4):
    """Code repair: remove what cannot be proven, keep what can. Returns the remaining problems."""
    from .script import factcheck_code, quote_ok, norm
    art = norm(article_text)
    for sc in script["scenes"]:
        good = [q for q in sc["source_quotes"] if quote_ok(q, art)]
        if good and len(good) < len(sc["source_quotes"]):
            sc["source_quotes"] = good
    left = factcheck_code(script, article_text)
    bad = sorted({_scene_no(p) for p in left if _scene_no(p) is not None}, reverse=True)
    for i in bad:
        if len(script["scenes"]) > min_scenes:
            log(f"  doctor: dropped scene {i + 1} (could not be proven)")
            script["scenes"].pop(i)
    if any(p.startswith("image_post") for p in left):
        ip = script.get("image_post") or {}
        ok = [q for q in ip.get("source_quotes", []) if quote_ok(q, art)]
        ip["source_quotes"] = ok
    return factcheck_code(script, article_text)


def repair_script(raw, probs, article):
    try:
        js = llm.ask_json(REPAIR.format(problems="\n".join(f"- {p}" for p in probs[:14]),
                                        script=json.dumps(raw, ensure_ascii=False)[:9000],
                                        article=article["text"][:12000]), temperature=0.3)
        if isinstance(js, dict) and js.get("scenes"):
            log(f"  doctor: AI repaired {len(probs)} problem(s)")
            return js
    except Exception as e:
        log(f"  doctor: AI repair failed ({e})")
    return raw


def fit_length(script, too_long, words_now):
    target = "75-90" if too_long else "95-110"
    why = f"it is {'too long' if too_long else 'too short'} now: {words_now} words"
    try:
        js = llm.ask_json(LENGTH.format(target=target, why=why, script=json.dumps(script, ensure_ascii=False)[:9000]),
                          temperature=0.3)
        if js.get("scenes") and len(js["scenes"]) == len(script["scenes"]):
            new = copy.deepcopy(script)
            new["hook"].update({k: js["hook"].get(k, new["hook"].get(k)) for k in ("narration", "en", "bn")})
            for a, b in zip(new["scenes"], js["scenes"]):
                a.update({k: b.get(k, a.get(k)) for k in ("narration", "en", "bn")})
            log(f"  doctor: narration {'shortened' if too_long else 'extended'}")
            return new
    except Exception as e:
        log(f"  doctor: length repair failed ({e})")
    return None


def fix_texts(script, problems):
    cur = {k: script.get(k) for k in ("title", "description", "description_en", "description_bn", "thumb_text",
                                      "thumb_text_en", "hashtags")}
    ip = script.get("image_post") or {}
    cur["image_post"] = {k: ip.get(k) for k in ("headline", "headline_en", "headline_bn", "caption", "caption_en",
                                                "caption_bn")}
    try:
        js = llm.ask_json(TEXTS.format(problems="\n".join(f"- {p}" for p in problems),
                                       current=json.dumps(cur, ensure_ascii=False)), temperature=0.3)
    except Exception as e:
        log(f"  doctor: text repair failed ({e})")
        return False
    for k in ("title", "description", "description_en", "description_bn", "thumb_text_en"):
        if isinstance(js.get(k), str) and js[k].strip():
            script[k] = js[k].strip()
    if isinstance(js.get("thumb_text"), list) and js["thumb_text"]:
        script["thumb_text"] = [str(x)[:16] for x in js["thumb_text"][:2]]
    if isinstance(js.get("hashtags"), list) and js["hashtags"]:
        script["hashtags"] = ["#" + str(t).lstrip("#").replace(" ", "") for t in js["hashtags"][:5]]
    for k, v in (js.get("image_post") or {}).items():
        if isinstance(v, str) and v.strip() and k in cur["image_post"]:
            ip[k] = v.strip()
    script.pop("seo", None) if any("caption" in p.lower() or "title" in p.lower() for p in problems) else None
    log("  doctor: post texts rewritten")
    return True


def visual_problem(problems):
    return any(re.search(r"frame|visual|image|slideshow|static|cover|thumbnail|logo|character", p, re.I)
               for p in problems)
