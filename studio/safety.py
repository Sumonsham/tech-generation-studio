"""Policy safety: topics and words that put a Facebook page's monetisation at risk are kept out.

Based on Meta's Content Monetization Policies / Partner Monetization Policies: no tragedy, violence, sexual,
drugs, weapons, religion/communal, politics, medical or financial advice, misinformation / conspiracy, and no
engagement bait or clickbait in the words."""
import re

# Wikipedia categories / titles that we never make a video about
TOPIC_BLOCK = [
    "living people", "politic", "election", "religio", "hindu", "islam", "muslim", "christian", "sikh", "jain",
    "temple", "mosque", "church", "caste", "communal", "riot", "terror", "war crime", "massacre", "genocide",
    "murder", "suicide", "killing", "assassinat", "execution", "weapon", "firearm", "explosive", "bomb",
    "drug", "narcotic", "cannabis", "alcohol", "tobacco", "sexual", "pornograph", "crime",
    "disaster", "accidents", "shipwreck", "aviation accidents", "pandemic", "disease", "disorder", "medical",
    "pharmac", "cancer", "gambling", "cryptocurrenc", "conspiracy", "pseudoscience", "paranormal", "abuse",
    "controvers", "scandal", "deaths", "piracy", "file sharing", "file-sharing", "bittorrent", "torrent",
    "shadow librar", "copyright infringement", "warez", "darknet", "dark web", "hacking", "hacker", "malware",
    "surveillance", "national identification", "identity document", "government programmes", "government schemes",
    "censorship", "lawsuit", "legal cases", "streaming service", "video on demand", "betting", "lottery",
    "battles", "wars involving", "wars of", "invasion", "conquest", "partition of", "colonial", "independence movement",
    "freedom fighters", "revolution", "rebellion", "disputed", "territorial dispute", "border dispute", "insurgen",
    "kashmir conflict", "occupied", "separatis", "genocid", "slavery", "holocaust", "famine",
    "sanctions", "political crisis", "coup", "money laundering", "tax evasion", "ponzi", "forex trading", "stock market crash",
]

# words in the Hindi script / title / description that must not appear
TEXT_BLOCK = [
    # religion / communal / politics
    "धर्म", "हिंदू", "हिन्दू", "मुस्लिम", "इस्लाम", "ईसाई", "मंदिर", "मस्जिद", "जाति", "दंगा", "चुनाव", "भाजपा",
    "कांग्रेस",
    # violence / gore / tragedy
    "खून", "लाश", "हत्या", "आत्महत्या", "कत्ल", "क़त्ल", "आतंक", "बम", "हथियार", "बंदूक", "नरसंहार", "मौत का",
    # adult / drugs
    "सेक्स", "नशा", "ड्रग्स", "शराब", "गांजा",
    # advice
    "इलाज करें", "दवा लें", "दवाई लें", "निवेश करें", "पैसे कमाएं", "पैसा कमाएं", "गारंटी", "डॉक्टर की ज़रूरत नहीं",
    # misinformation / clickbait
    "षड्यंत्र", "साज़िश", "100% सच", "100 प्रतिशत सच", "शॉकिंग", "होश उड़", "यकीन नहीं होगा", "सरकार छुपा",
    "ट्रेडिंग करें", "फॉरेक्स", "मुनाफ़ा कमाएं", "पैसे डबल", "अमीर बनें", "अभी खरीदें", "अभी बेचें",
    "अफेयर", "तलाक", "विवाद", "फिक्सिंग", "गिरफ्तार", "स्पॉयलर",
    # engagement bait (Meta demotes it)
    "कमेंट करें", "कमेंट करो", "शेयर करें", "शेयर करो", "लाइक करें", "लाइक करो", "टैग करें", "टैग करो",
    "1 लिखें", "हाँ लिखें", "yes लिखें", "comment करें", "share करें", "like करें", "tag करें",
]
TEXT_BLOCK += ["ধর্ম", "হিন্দু", "মুসলিম", "মন্দির", "মসজিদ", "দাঙ্গা", "নির্বাচন", "খুন", "আত্মহত্যা", "বোমা",
               "কমেন্ট করুন", "শেয়ার করুন", "লাইক করুন", "ট্যাগ করুন", "শকিং", "১০০% সত্যি"]
EN_BLOCK = ["comment below", "share this", "tag a friend", "like if", "shocking", "you won't believe", "100% true",
            "conspiracy", "guaranteed"]


PEOPLE_BLOCK = ["controvers", "scandal", "arrest", "convicted", "allegation", "affair", "divorce", "match-fixing",
                "match fixing", "doping", "banned", "lawsuit", "assault", "politician", "member of parliament",
                "rajya sabha", "lok sabha", "political party", "adult film", "pornograph", "erotic"]


def topic_ok(title, categories, intro="", people_ok=False):
    blob = " ".join([title, *categories]).lower()
    rules = TOPIC_BLOCK
    if people_ok:                     # sports / film series: living people allowed, but never a risky person/topic
        # a person's own categories (e.g. "Indian Hindus", "1988 births") are not the topic of the video
        rules = [w for w in TOPIC_BLOCK if w not in ("living people", "deaths", "hindu", "islam", "muslim",
                                                     "christian", "sikh", "jain", "rebellion", "pandemic")] + PEOPLE_BLOCK
    for w in rules:
        if w in blob:
            return False, f"topic: '{w}'"
    if re.match(r"^(list of|lists of|outline of|index of)", title.lower()):
        return False, "list article"
    return True, ""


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
                  sc.get("question", ""), sc.get("answer", ""),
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
