"""Offline tests: no keys, no network."""
import json
import random

from studio import mock, safety, script as S, timeline
from studio.motion.assets import raqm_ok
from studio.motion.render import Renderer, chunk_words
from studio.util import cfg

PAGE = "Tech Generation"


def _script():
    random.seed(1)
    return S.validate(json.loads(json.dumps(mock.SCRIPT)), cfg()["series"]["tech"], PAGE)


def test_raqm():
    assert raqm_ok(), "Hindi text shaping needs Pillow with RAQM"


def test_mock_script_valid_and_factchecked():
    scr, probs = _script()
    assert probs == []
    assert S.factcheck_code(scr, mock.ARTICLE["text"]) == []
    assert safety.check_script(scr)[0]


def test_factcheck_catches_invented_number():
    scr, _ = _script()
    scr["scenes"][0]["narration"] = "पहला ट्रांजिस्टर 1950 में बना था।"
    assert any("1950" in p for p in S.factcheck_code(scr, mock.ARTICLE["text"]))


def test_factcheck_catches_fake_quote():
    scr, _ = _script()
    scr["scenes"][1]["source_quotes"] = ["The transistor was invented on the Moon"]
    assert any("not found" in p for p in S.factcheck_code(scr, mock.ARTICLE["text"]))


def test_safety_blocks_bait_and_topics():
    assert safety.text_problems("वीडियो पसंद आए तो शेयर करें")
    assert safety.text_problems("एक शॉकिंग सच")
    assert not safety.text_problems("यह एल्बम बहुत पुराना है")       # 'बम' inside a word is fine
    assert not safety.topic_ok("Some Actor", ["Living people"])[0]
    assert safety.topic_ok("Transistor", ["Semiconductor devices"])[0]


def test_subtitle_chunks_balanced():
    words = [{"w": f"w{i}", "s": i * 0.3, "e": i * 0.3 + 0.25} for i in range(9)]
    ch = chunk_words(words)
    assert all(2 <= len(c["words"]) <= 5 for c in ch)
    assert sum(len(c["words"]) for c in ch) == 9


def test_render_frames(tmp_path):
    scr, _ = _script()
    ep, parts = timeline.build(scr, tmp_path, {"seed": 5, "series": "tech", "series_label": "टेक की दुनिया",
                                               "page_name": PAGE, "title": scr["title"]}, mock=True)
    assert 25 < ep["duration"] < 61
    assert all(s.get("en_words") for s in ep["segments"])
    r = Renderer(ep)
    for s in ep["segments"]:
        r.still(s["start"] + 1.5, str(tmp_path / f"{s['type']}.png"))
    assert (tmp_path / "outro.png").stat().st_size > 50_000
