"""Real coordinates for map scenes, from Wikipedia (the AI's own numbers are never used)."""
from .topics import api
from .util import log


def coords(title):
    try:
        js = api({"action": "query", "prop": "coordinates", "titles": title, "redirects": "1"})
        c = js["query"]["pages"][0]["coordinates"][0]
        return c["lat"], c["lon"]
    except Exception:
        return None


def resolve(script):
    """A map scene without real coordinates becomes a normal fact card."""
    for sc in script["scenes"]:
        if sc["type"] != "map":
            continue
        c = coords(sc.get("place_en", ""))
        if c:
            sc["lat"], sc["lon"] = c
        else:
            log(f"  no coordinates for {sc.get('place_en')} -> fact card")
            sc["type"], sc["text"] = "fact", sc.get("label") or sc.get("place", "")
