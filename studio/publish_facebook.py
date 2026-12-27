"""Facebook Page Reels upload (Reels Publishing API: start -> rupload -> finish)."""
import time

import requests

from .util import cfg, env, log


def graph():
    return f"https://graph.facebook.com/{cfg()['publish']['graph_api_version']}"


def check_token():
    page, token = env("FB_PAGE_ID"), env("FB_PAGE_TOKEN")
    if not page or not token:
        return False, "FB_PAGE_ID / FB_PAGE_TOKEN not set"
    r = requests.get(f"{graph()}/{page}", params={"fields": "id,name", "access_token": token}, timeout=30).json()
    if "error" in r:
        return False, r["error"].get("message", str(r))
    return True, f"page OK: {r.get('name')} ({r.get('id')})"


def caption(script, article):
    c = cfg()
    seo = script.get("seo") or {}
    lines = [seo.get("first_line") or script["title"], "", script.get("description", "").strip(), ""]
    if script.get("description_en"):
        lines += ["🇬🇧 " + script["description_en"].strip(), ""]
    if script.get("description_bn"):
        lines += ["বাংলা: " + script["description_bn"].strip(), ""]
    if seo.get("search_terms"):
        lines += ["🔎 " + " | ".join(seo["search_terms"]), ""]
    if article.get("news"):
        lines += [f"📰 स्रोत: {name} — {url}" for name, url in article["sources"]]
        lines.append(f"📚 पृष्ठभूमि: Wikipedia — {article['background_url']} (CC BY-SA 4.0)")
    else:
        lines.append(f"📚 स्रोत: Wikipedia — {article['url']} (CC BY-SA 4.0)")
    if article.get("live_rate"):
        lr = article["live_rate"]
        lines.append(f"💱 रेट ({lr['date']}): Rates By Exchange Rate API — https://www.exchangerate-api.com "
                     "(सिर्फ़ जानकारी के लिए, निवेश सलाह नहीं / for information only, not financial advice)")
    if script.get("photo_credits"):
        lines.append("📷 Photos (Wikimedia Commons): " + "; ".join(script["photo_credits"]))
    if c["publish"].get("ai_voice_note", True):
        lines.append("🎙️ इस वीडियो में AI आवाज़ का इस्तेमाल हुआ है। / AI voice used.")
    tags = script.get("hashtags", [])
    if tags:
        lines += ["", " ".join(tags)]
    return "\n".join(lines).strip()[:2200]


def set_thumbnail(vid, image):
    """Our designed cover as the Reel's thumbnail (falls back to Facebook's own choice if it is refused)."""
    token = env("FB_PAGE_TOKEN")
    for wait in (0, 30, 60):
        time.sleep(wait)
        try:
            with open(image, "rb") as f:
                r = requests.post(f"{graph()}/{vid}/thumbnails", data={"is_preferred": "true", "access_token": token},
                                  files={"source": ("cover.jpg", f, "image/jpeg")}, timeout=120).json()
            if r.get("success") or r.get("id"):
                log("  cover set as the Reel thumbnail")
                return True
            log(f"  thumbnail not set yet: {str(r)[:200]}")
        except Exception as e:
            log(f"  thumbnail: {e}")
    return False


def upload_reel(video, description, state="PUBLISHED", thumb=None, at=None):
    page, token = env("FB_PAGE_ID"), env("FB_PAGE_TOKEN")
    if not page or not token:
        raise RuntimeError("FB_PAGE_ID / FB_PAGE_TOKEN secrets are missing")
    g = graph()
    ver = cfg()["publish"]["graph_api_version"]
    last = None
    for attempt in range(3):
        try:
            r = requests.post(f"{g}/{page}/video_reels", data={"upload_phase": "start", "access_token": token},
                              timeout=60).json()
            if "video_id" not in r:
                raise RuntimeError(f"start: {str(r)[:300]}")
            vid = r["video_id"]
            up_url = r.get("upload_url") or f"https://rupload.facebook.com/video-upload/{ver}/{vid}"
            with open(video, "rb") as f:
                data = f.read()
            up = requests.post(up_url, headers={"Authorization": f"OAuth {token}", "offset": "0",
                                                "file_size": str(len(data))}, data=data, timeout=900).json()
            if not up.get("success"):
                raise RuntimeError(f"upload: {str(up)[:300]}")
            fin = requests.post(f"{g}/{page}/video_reels",
                                data={"upload_phase": "finish", "video_id": vid, "video_state": state,
                                      "description": description, "access_token": token,
                                      **({"scheduled_publish_time": str(int(at.timestamp()))}
                                         if state == "SCHEDULED" and at else {})}, timeout=120).json()
            if not fin.get("success"):
                raise RuntimeError(f"finish: {str(fin)[:300]}")
            log(f"  Facebook reel {vid} -> {state}")
            if thumb:
                set_thumbnail(vid, thumb)
            return vid
        except Exception as e:
            last = e
            msg = str(e)
            log(f"  Facebook attempt {attempt + 1} failed: {msg[:250]}")
            if "'code': 190" in msg or "'code': 200" in msg:     # bad / expired token or missing permission
                break
            time.sleep(20)
    raise RuntimeError(f"Facebook upload failed: {last}")


def status(vid):
    token = env("FB_PAGE_TOKEN")
    try:
        return requests.get(f"{graph()}/{vid}", params={"fields": "status", "access_token": token}, timeout=30).json()
    except Exception as e:
        return {"error": str(e)}


def upload_story(video):
    """The same Reel also goes to the Page Story (24 h at the top of followers' feeds)."""
    page, token = env("FB_PAGE_ID"), env("FB_PAGE_TOKEN")
    g = graph()
    ver = cfg()["publish"]["graph_api_version"]
    r = requests.post(f"{g}/{page}/video_stories", data={"upload_phase": "start", "access_token": token},
                      timeout=60).json()
    if "video_id" not in r:
        raise RuntimeError(f"story start: {str(r)[:300]}")
    vid = r["video_id"]
    with open(video, "rb") as f:
        data = f.read()
    up = requests.post(r.get("upload_url") or f"https://rupload.facebook.com/video-upload/{ver}/{vid}",
                       headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data))},
                       data=data, timeout=600).json()
    if not up.get("success"):
        raise RuntimeError(f"story upload: {str(up)[:300]}")
    fin = requests.post(f"{g}/{page}/video_stories", data={"upload_phase": "finish", "video_id": vid,
                                                           "access_token": token}, timeout=120).json()
    if not fin.get("success"):
        raise RuntimeError(f"story finish: {str(fin)[:300]}")
    log(f"  Facebook story {fin.get('post_id') or vid}")
    return fin.get("post_id") or vid


def photo_caption(script, article):
    ip = script.get("image_post") or {}
    lines = [ip.get("headline", ""), "", ip.get("caption", "").strip(), ""]
    if ip.get("caption_en"):
        lines += ["🇬🇧 " + ip["caption_en"].strip(), ""]
    if ip.get("caption_bn"):
        lines += ["বাংলা: " + ip["caption_bn"].strip(), ""]
    lines += [f"📚 स्रोत / Source: Wikipedia — {article['url']} (CC BY-SA 4.0)"]
    tags = script.get("hashtags", [])
    if tags:
        lines += ["", " ".join(tags[:3])]
    return "\n".join(lines).strip()


def upload_photo(image, message, when=None):
    """Photo post; with `when` (datetime) it is scheduled (Facebook needs 10 min - 30 days ahead)."""
    page, token = env("FB_PAGE_ID"), env("FB_PAGE_TOKEN")
    data = {"message": message, "access_token": token}
    if when is not None:
        data.update(published="false", scheduled_publish_time=str(int(when.timestamp())))
    with open(image, "rb") as f:
        r = requests.post(f"{graph()}/{page}/photos", data=data,
                          files={"source": ("card.jpg", f, "image/jpeg")}, timeout=120).json()
    if not r.get("id"):
        raise RuntimeError(f"photo: {str(r)[:300]}")
    log(f"  Facebook photo post {r['id']}" + (f" scheduled {when:%d %b %H:%M}" if when else ""))
    return r["id"]
