"""Offline sample data: lets the whole pipeline run with no keys and no network (python -m studio run --mock)."""

ARTICLE = {
    "title": "Transistor",
    "url": "https://en.wikipedia.org/wiki/Transistor",
    "series": "tech",
    "text": (
        "A transistor is a semiconductor device used to amplify or switch electrical signals and power. "
        "John Bardeen, Walter Brattain and William Shockley at Bell Labs invented the first working transistor in 1947. "
        "The three shared the 1956 Nobel Prize in Physics for their achievement. "
        "The most widely used type of transistor is the metal–oxide–semiconductor field-effect transistor (MOSFET), "
        "which was invented at Bell Labs in 1959. "
        "The MOSFET is the most frequently manufactured device in history, with an estimated total of 13 sextillion "
        "manufactured between 1960 and 2018. "
        "In 1971, the Intel 4004 microprocessor contained 2,300 transistors. "
        "Modern processors can contain tens of billions of transistors on a single chip. "
        "The Apple M1 chip, released in 2020, contains 16 billion transistors. "
        "The transistor is on the list of IEEE milestones in electronics. "
    ) * 3,
}

SCRIPT = {
    "title": "एक छोटी-सी चीज़ जिसने पूरी दुनिया बदल दी",
    "hook": {
        "narration": "आपके फ़ोन के अंदर अरबों छोटे-छोटे स्विच हैं, और इनकी शुरुआत सिर्फ़ एक आविष्कार से हुई थी।",
        "en": "There are billions of tiny switches inside your phone, and it all started with one invention.",
        "lines": ["आपके फ़ोन में", "अरबों स्विच!"],
        "icon": "mobile-phone",
        "kicker": "क्या आप जानते हैं?",
    },
    "scenes": [
        {"type": "stat", "narration": "पहला काम करने वाला ट्रांजिस्टर 1947 में बेल लैब्स में बना था।",
         "en": "The first working transistor was made at Bell Labs in 1947.", "value": "1947", "prefix": "", "suffix": "पहला ट्रांजिस्टर", "label": "बेल लैब्स, अमेरिका", "icon": "light-bulb",
         "source_quotes": ["invented the first working transistor in 1947"]},
        {"type": "fact", "narration": "इसे बनाने वाले तीन वैज्ञानिकों को 1956 में भौतिकी का नोबेल पुरस्कार मिला।",
         "en": "The three scientists who built it won the 1956 Nobel Prize in Physics.", "text": "तीनों आविष्कारकों को 1956 में भौतिकी का नोबेल पुरस्कार मिला", "icon": "trophy",
         "source_quotes": ["The three shared the 1956 Nobel Prize in Physics"]},
        {"type": "timeline", "narration": "1959 में MOSFET आया, और 1971 के Intel 4004 प्रोसेसर में 2300 ट्रांजिस्टर थे।",
         "en": "The MOSFET came in 1959, and the 1971 Intel 4004 processor had 2,300 transistors.", "title": "ट्रांजिस्टर का सफ़र",
         "points": [{"year": "1947", "label": "पहला ट्रांजिस्टर"}, {"year": "1959", "label": "MOSFET का आविष्कार"},
                    {"year": "1971", "label": "Intel 4004 में 2,300 ट्रांजिस्टर"}],
         "source_quotes": ["invented the first working transistor in 1947", "which was invented at Bell Labs in 1959", "In 1971, the Intel 4004 microprocessor contained 2,300 transistors"]},
        {"type": "compare", "narration": "तुलना कीजिए, 1971 के चिप में 2300 ट्रांजिस्टर थे, और 2020 की Apple M1 चिप में 16 अरब।",
         "en": "Compare: the 1971 chip had 2,300 transistors, Apple's M1 in 2020 has 16 billion.", "title": "तब बनाम अब", "unit": "",
         "a": {"label": "Intel 4004 (1971)", "value": "2300"},
         "b": {"label": "Apple M1 (2020)", "value": "16000000000", "display": "16 अरब"},
         "source_quotes": ["In 1971, the Intel 4004 microprocessor contained 2,300 transistors", "The Apple M1 chip, released in 2020, contains 16 billion transistors"]},
        {"type": "list", "narration": "यह ट्रांजिस्टर सिग्नल को बढ़ाता है, स्विच करता है, और इतिहास में सबसे ज़्यादा बनने वाला उपकरण है।",
         "en": "A transistor amplifies signals, switches them, and is the most manufactured device in history.", "title": "ट्रांजिस्टर क्या करता है?",
         "items": ["बिजली के सिग्नल को बढ़ाता है", "सिग्नल को ऑन-ऑफ़ (स्विच) करता है", "इतिहास में सबसे ज़्यादा बना उपकरण"],
         "source_quotes": ["used to amplify or switch electrical signals and power", "The MOSFET is the most frequently manufactured device in history"]},
    ],
    "outro": {
        "narration": "आपको इनमें से कौन-सा तथ्य सबसे ज़्यादा हैरान करने वाला लगा? ऐसे ही तथ्यों के लिए टेक जनरेशन को फ़ॉलो करें।",
        "question": "इनमें से कौन-सा तथ्य आपको सबसे हैरान करने वाला लगा?",
        "question_en": "Which of these facts surprised you the most?",
    },
    "image_post": {
        "headline": "ट्रांजिस्टर: एक नज़र में",
        "icon": "laptop",
        "points": [
            {"icon": "trophy", "text": "1956 में इसके तीन आविष्कारकों को भौतिकी का नोबेल पुरस्कार मिला"},
            {"icon": "gear", "text": "MOSFET का आविष्कार 1959 में बेल लैब्स में हुआ"},
            {"icon": "hundred-points", "text": "1960 से 2018 के बीच लगभग 13 sextillion MOSFET बने"},
        ],
        "source_quotes": ["The three shared the 1956 Nobel Prize in Physics", "which was invented at Bell Labs in 1959",
                          "with an estimated total of 13 sextillion manufactured between 1960 and 2018"],
        "caption": "क्या आप जानते हैं कि इतिहास में सबसे ज़्यादा बनने वाला उपकरण MOSFET है? 1960 से 2018 के बीच इसके लगभग 13 sextillion पीस बने।",
    },
    "description": "पहला ट्रांजिस्टर 1947 में बना और आज एक चिप में अरबों ट्रांजिस्टर होते हैं। जानिए इस छोटे-से आविष्कार की बड़ी कहानी।",
    "hashtags": ["#TechFacts", "#Transistor", "#विज्ञान", "#TechGeneration"],
}
