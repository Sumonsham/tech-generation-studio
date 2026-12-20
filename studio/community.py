"""Comment manager (pages_read_user_content + pages_manage_engagement).

Every few hours: reads new comments on our recent Reels / photo posts and
  * replies to genuine questions and comments - short, friendly Hindi, ONLY from the video's checked facts
    (an honest "not sure" is better than a guess);
  * hides spam (links, "follow back", promotions), abuse and hate - never ordinary disagreement;
  * likes friendly comments.
Fast, kind replies make Facebook show a post to more people, and a page that talks back feels human."""
import datetime as dt

import requests

from . import dedupe, llm, safety
from .util import DATA, cfg, env, load_json, log, save_json

STATE = DATA / "community.json"
MAX_REPLIES = 15

PROMPT = """You manage comments for "{page}", a Hindi science & technology facts page. The post is about: {topic}.
FACTS of the post (checked from Wikipedia - the ONLY facts you may use):
{facts}
Source: {url}

For each comment decide one action:
- "reply": a genuine question or a real comment. Reply in the commenter's language (Hindi by default), max 220
  characters, warm and simple. Use only the FACTS above; if the answer is not in them, say honestly that you are
  not sure and point to the source. Never ask for likes/shares/follows/tags, never argue, no politics/religion.
- "hide": spam (links, "follow back", promotions, money offers), abuse, hate, sexual content. NOT for disagreement.
- "like": friendly comment that needs no answer (e.g. "nice", "wow", emojis).
- "ignore": anything else.
Answer only JSON: {{"actions": [{{"id": "...", "action": "reply|hide|like|ignore", "reply": "..."}}]}}

COMMENTS:
{comments}"""


def graph():
    return f"https://graph.facebook.com/{cfg()['publish']['graph_api_version']}"


def _get(path, **params):
    params["access_token"] = env("FB_PAGE_TOKEN")
    return requests.get(f"{graph()}/{path}", params=params, timeout=30).json()


def _post(path, **data):
    data["access_token"] = env("FB_PAGE_TOKEN")
    return requests.post(f"{graph()}/{path}", data=data, timeout=30).json()


def first_comment(object_id, article):
    """A pinned-style first comment with the source (no begging for engagement)."""
    msg = f"📚 स्रोत: Wikipedia — {article['url']}\nगलती दिखे तो बताइए, हम तुरंत सुधारेंगे। 🙏"
    try:
        r = _post(f"{object_id}/comments", message=msg)
        if r.get("id"):
            log("  first comment (source) posted")
    except Exception as e:
        log(f"  first comment: {e}")


def _facts(e):
    lines = e.get("facts") or [e.get("hook", ""), e.get("title", "")]
    return "\n".join(f"- {x}" for x in lines if x)


def run(days=7):
    if not env("FB_PAGE_TOKEN"):
        log("community: no FB_PAGE_TOKEN")
        return
    state = load_json(STATE, {"done": []})
    done = set(state["done"])
    page_id = env("FB_PAGE_ID")
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    replies = hides = likes = 0
    for e in reversed(dedupe.history()):
        if e.get("mode") != "auto":
            continue
        try:
            if now - dt.datetime.fromisoformat(e["date"]) > dt.timedelta(days=days):
                continue
        except Exception:
            continue
        for oid in [e.get("facebook_id"), e.get("photo_id")]:
            if not oid:
                continue
            js = _get(f"{oid}/comments", fields="id,message,from,created_time", filter="toplevel",
                      order="reverse_chronological", limit="50")
            fresh = [c for c in js.get("data", []) if c["id"] not in done and c.get("message")
                     and (c.get("from") or {}).get("id") != page_id]
            if not fresh:
                continue
            try:
                ans = llm.ask_json(PROMPT.format(page=cfg()["page_name"], topic=e["topic"], facts=_facts(e),
                                                 url=e.get("url", ""),
                                                 comments="\n".join(f"[{c['id']}] {c['message'][:300]}" for c in fresh)),
                                   temperature=0.4)
            except Exception as ex:
                log(f"community: AI unavailable ({ex})")
                return
            for a in ans.get("actions", []):
                cid, act = a.get("id"), a.get("action")
                if cid not in {c["id"] for c in fresh}:
                    continue
                try:
                    if act == "reply" and replies < MAX_REPLIES:
                        txt = (a.get("reply") or "").strip()[:300]
                        if txt and not safety.text_problems(txt):
                            if _post(f"{cid}/comments", message=txt).get("id"):
                                replies += 1
                    elif act == "hide":
                        if _post(cid, is_hidden="true").get("success"):
                            hides += 1
                    elif act == "like":
                        if _post(f"{cid}/likes").get("success"):
                            likes += 1
                except Exception as ex:
                    log(f"  comment {cid}: {ex}")
                done.add(cid)
    state["done"] = sorted(done)[-5000:]
    state["last_run"] = now.isoformat(timespec="minutes")
    save_json(STATE, state)
    log(f"community: {replies} replies, {likes} likes, {hides} hidden")
