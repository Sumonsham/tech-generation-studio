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
    assert safety.topic_ok("Some Actor", ["Living people"])[0]                  # every topic is allowed...
    assert safety.is_sensitive("Some Actor", ["Living people"])                # ...with extra care rules
    assert not safety.topic_ok("Library Genesis", ["Shadow libraries"])[0]     # except the hard list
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


def test_insights_learning(tmp_path, monkeypatch):
    from studio import dedupe, insights
    from studio.util import save_json
    monkeypatch.setattr(dedupe, "HISTORY", tmp_path / "episodes.json")
    monkeypatch.setattr(insights, "LEARN", tmp_path / "learning.json")
    eps = []
    for i in range(8):
        good = i % 2 == 0
        eps.append({"date": f"2026-12-{10 + i:02d}T09:17+05:30", "topic": f"T{i}", "series": "space" if good else "nature",
                    "look": "violet/grid/zoom" if good else "lime/dots/push", "duration": 45, "hook": f"hook {i}",
                    "mode": "auto", "facebook_id": str(i),
                    "stats": {"blue_reels_play_count": 5000 if good else 300,
                              "post_video_avg_time_watched": 30000 if good else 9000}})
    save_json(dedupe.HISTORY, eps)
    L = insights.learn()
    assert L["dims"]["series"]["space"]["mult"] > L["dims"]["series"]["nature"]["mult"]
    assert insights.mult("palette", "violet") > 1 > insights.mult("palette", "lime")
    assert "hook 0" in L["top_hooks"] or "hook 2" in L["top_hooks"]
    assert "Hooks that worked best" in insights.writer_notes()


def test_doctor_prunes_unprovable_scene():
    from studio import doctor
    scr, _ = _script()
    scr["scenes"][1]["source_quotes"] = ["This sentence is not in the article at all, invented"]
    n = len(scr["scenes"])
    left = doctor.prune(scr, ["scene 2: quote not found"], mock.ARTICLE["text"], min_scenes=4)
    assert left == [] and len(scr["scenes"]) == n - 1


def test_doctor_keeps_good_quote():
    from studio import doctor
    scr, _ = _script()
    scr["scenes"][0]["source_quotes"].append("A made-up extra quote that is nowhere")
    assert doctor.prune(scr, ["scene 1: quote not found"], mock.ARTICLE["text"]) == []
    assert len(scr["scenes"][0]["source_quotes"]) == 1


def test_reveal_scene_renders(tmp_path):
    m = json.loads(json.dumps(mock.SCRIPT))
    m["scenes"][1] = {"type": "reveal", "narration": "अंदाज़ा लगाइए कौन-सा पुरस्कार मिला? 1956 का नोबेल!",
                      "en": "Guess the prize? The 1956 Nobel!", "bn": "পুরস্কার কী? 1956 সালের নোবেল!",
                      "question": "कौन-सा पुरस्कार मिला?", "answer": "1956 का नोबेल!", "icon": "trophy",
                      "source_quotes": ["The three shared the 1956 Nobel Prize in Physics"]}
    scr, probs = S.validate(m, cfg()["series"]["tech"], PAGE)
    assert probs == [] and S.factcheck_code(scr, mock.ARTICLE["text"]) == []
    ep, _ = timeline.build(scr, tmp_path, {"seed": 3, "series": "tech", "series_label": "x", "page_name": PAGE,
                                           "title": scr["title"]}, mock=True)
    r = Renderer(ep)
    s = ep["segments"][2]
    for k in (0.5, 0.8):
        r.still(s["start"] + (s["end"] - s["start"]) * k, str(tmp_path / f"r{k}.png"))
