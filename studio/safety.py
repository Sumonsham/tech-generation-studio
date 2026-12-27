"""Policy safety: topics and words that put a Facebook page's monetisation at risk are kept out.

Based on Meta's Content Monetization Policies / Partner Monetization Policies: no tragedy, violence, sexual,
drugs, weapons, religion/communal, politics, medical or financial advice, misinformation / conspiracy, and no
engagement bait or clickbait in the words."""
import re

# EVERY topic is allowed (the owner's rule). Only what Meta never pays for and what is illegal stays out:
HARD_BLOCK = [
    "pornograph", "erotic", "adult film", "sex work", "prostitut", "terrorist attack", "terrorist organi",
    "mass shooting", "suicide", "self-harm", "drug cartel", "drug traffick", "piracy", "warez", "shadow librar",
    "bittorrent", "torrent site", "online gambling", "sports betting", "betting", "casino", "ponzi", "child abuse",
    "sexual abuse", "rape",
]
# Sensitive subjects ARE made, but the script gets extra care rules (neutral, no graphic detail, no opinion, no blame)
SENSITIVE = [
    "politic", "election", "religio", "temple", "mosque", "church", "caste", "war", "battle", "invasion", "military",
    "crime", "murder", "death", "disaster", "accident", "pandemic", "disease", "medical", "controvers", "scandal",
    "lawsuit", "riot", "conflict", "disput", "colonial", "partition", "revolution", "weapon", "nuclear",
    "cryptocurrenc", "stock", "economy", "hacking", "surveillance", "living people",
]
TOPIC_BLOCK = HARD_BLOCK      # (old name kept for other modules)


# words in the Hindi script / title / description that must not appear
TEXT_BLOCK = [
    # graphic / hateful wording (topics are allowed; this kind of WORDING is not)
    "खून से लथपथ", "लाश", "आत्महत्या", "कत्लेआम", "नरसंहार", "मौत का मंजर", "गद्दार", "देशद्रोही",
    # adult / drugs
    "सेक्स", "नशा", "ड्रग्स", "शराब", "गांजा",
    # advice
    "इलाज करें", "दवा लें", "दवाई लें", "निवेश करें", "पैसे कमाएं", "पैसा कमाएं", "गारंटी", "डॉक्टर की ज़रूरत नहीं",
    # misinformation / clickbait
    "षड्यंत्र", "साज़िश", "100% सच", "100 प्रतिशत सच", "शॉकिंग", "होश उड़", "यकीन नहीं होगा", "सरकार छुपा",
    "ट्रेडिंग करें", "फॉरेक्स", "मुनाफ़ा कमाएं", "पैसे डबल", "अमीर बनें", "अभी खरीदें", "अभी बेचें",
    "अफेयर", "स्पॉयलर",
    # engagement bait (Meta demotes it)
    "कमेंट करें", "कमेंट करो", "शेयर करें", "शेयर करो", "लाइक करें", "लाइक करो", "टैग करें", "टैग करो",
    "1 लिखें", "हाँ लिखें", "yes लिखें", "comment करें", "share करें", "like करें", "tag करें",
]
TEXT_BLOCK += ["আত্মহত্যা", "কমেন্ট করুন", "শেয়ার করুন", "লাইক করুন", "ট্যাগ করুন", "শকিং", "১০০% সত্যি"]
EN_BLOCK = ["comment below", "share this", "tag a friend", "like if", "shocking", "you won't believe", "100% true",
            "conspiracy", "guaranteed"]


def topic_ok(title, categories, intro="", people_ok=True):
    """-> (allowed, why). Everything is allowed except HARD_BLOCK (checked on the title, the article's first
    sentence and its categories). Use is_sensitive() to add the extra care rules."""
    blob = " ".join([title, intro[:300], *categories]).lower()
    for w in HARD_BLOCK:
        if w in blob:
            return False, f"not allowed: '{w}'"
    if re.match(r"^(list of|lists of|outline of|index of)", title.lower()):
        return False, "list article"
    return True, ""


def is_sensitive(title, categories, intro=""):
    blob = " ".join([title, intro[:300], *categories]).lower()
    return [w for w in SENSITIVE if w in blob]


def text_problems(text):
    low = text.lower()
    # a blocked word must START a word (so "बम" does not match "एल्बम")
    out = [w for w in TEXT_BLOCK if re.search(r"(?<![\u0900-\u097F\u0980-\u09FFa-z])" + re.escape(w.lower()), low)]
    out += [w for w in EN_BLOCK if w in low]
    return out


def script_text(script):
    parts = [script.get("title", ""), script.get("description", ""), " ".join(script.get("hashtags", []))]
    h = script["hook"]
    parts += [h.get("narration", ""), " ".join(h.get("lines", [])), h.get("kicker", "")]
    for sc in script["scenes"]:
        parts += [sc.get("narration", ""), sc.get("text", ""), sc.get("title", ""), sc.get("label", ""),
                  sc.get("question", ""), sc.get("answer", ""), sc.get("myth", ""), sc.get("fact", ""), sc.get("place", ""),
                  sc.get("suffix", ""), " ".join(sc.get("items", []))]
        parts += [p.get("label", "") for p in sc.get("points", [])]
        for k in ("a", "b"):
            if isinstance(sc.get(k), dict):
                parts.append(sc[k].get("label", ""))
    parts += [script["outro"].get("question", ""), " ".join(script.get("thumb_text", [])), script.get("thumb_text_en", "")]
    ip = script.get("image_post") or {}
    parts += [ip.get("headline", ""), ip.get("caption", "")] + [p.get("text", "") for p in ip.get("points", [])]
    parts += [script["hook"].get("en", ""), script["hook"].get("bn", "")]
    parts += [sc.get("en", "") + " " + sc.get("bn", "") for sc in script["scenes"]]
    parts += [(script.get("seo") or {}).get("first_line", ""), " ".join((script.get("seo") or {}).get("search_terms", []))]
    parts += [script.get("description_en", ""), script.get("description_bn", ""), ip.get("caption_en", ""),
              ip.get("caption_bn", ""), ip.get("headline_en", ""), ip.get("headline_bn", "")]
    parts += [p.get("en", "") + " " + p.get("bn", "") for p in ip.get("points", [])]
    return "\n".join(p for p in parts if p)


def check_script(script):
    probs = text_problems(script_text(script))
    return (not probs), probs
