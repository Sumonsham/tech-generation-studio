"""Real photos for the scenes: only free licences (public domain, CC0, CC BY, CC BY-SA) from the images of the
Wikipedia article, with credit on screen and in the caption."""
import html
import io
import re
from urllib.parse import unquote

import requests
from PIL import Image

from .topics import UA, api
from .util import log

FREE = re.compile(r"^(cc0|public domain|pd\b|cc[ -]by([ -]sa)?[ -]?\d)", re.I)
SKIP = re.compile(r"logo|flag|icon|map|locator|diagram|chart|signature|seal|coat of arms|poster|cover|symbol|stamp", re.I)


def _text(meta, key):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", meta.get(key, {}).get("value", "")))).strip()


def usable(page):
    """-> (url, credit) for a free, big enough photograph, else None."""
    i = (page.get("imageinfo") or [{}])[0]
    meta = i.get("extmetadata", {})
    lic = _text(meta, "LicenseShortName")
    if i.get("mime") != "image/jpeg" or i.get("width", 0) < 900 or i.get("height", 0) < 600:
        return None
    if SKIP.search(page.get("title", "")) or not FREE.match(lic) or re.search(r"\b(nc|nd)\b", lic, re.I):
        return None
    return i.get("thumburl") or i["url"], f"{_text(meta, 'Artist')[:40] or 'Wikimedia Commons'} / {lic}"


def fetch(article, work, n=5):
    url = article.get("background_url") or article["url"]
    title = unquote(url.rsplit("/wiki/", 1)[-1]).replace("_", " ")
    out = []
    try:
        lead = api({"action": "query", "prop": "pageimages", "piprop": "name", "titles": title, "redirects": "1"})
        first = lead["query"]["pages"][0].get("pageimage", "").replace("_", " ")
        js = api({"action": "query", "generator": "images", "gimlimit": "50", "titles": title, "redirects": "1",
                  "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1600"})
        pages = sorted(js.get("query", {}).get("pages", []), key=lambda p: p.get("title", "")[5:] != first)
        for p in pages:
            got = usable(p)
            if not got:
                continue
            path = work / f"photo{len(out)}.jpg"
            data = requests.get(got[0], headers=UA, timeout=40).content
            Image.open(io.BytesIO(data)).convert("RGB").save(path, quality=92)
            out.append({"path": str(path), "credit": got[1]})
            if len(out) >= n:
                break
    except Exception as e:
        log(f"  photos: {e}")
    log(f"  {len(out)} free photos for {title}")
    return out


def attach(script, photos):
    if not photos:
        return
    parts = [script["hook"]] + [s for s in script["scenes"] if s["type"] != "map"] + [script["outro"]]
    for k, part in enumerate(parts):
        part["photo"] = photos[k % len(photos)]["path"]
        part["credit"] = photos[k % len(photos)]["credit"]
    script["photo_credits"] = sorted({p["credit"] for p in photos})
