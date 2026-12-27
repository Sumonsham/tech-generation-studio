"""The director: topic -> script -> fact-checks -> voice -> motion graphics -> gates -> Facebook."""
import argparse
import datetime as dt
import json
import os
import random
import re
import shutil
import sys
import traceback


from . import community, insights, photos, policy, safety, seo, llm, dedupe, gates, mock, music, publish_facebook, script as scriptmod, timeline, topics
from .motion.assets import icon_names, raqm_ok
from .tts import VoiceError
from .motion.poster import make_poster
from .motion.thumbnail import make_cover
from .motion.render import Renderer
from .util import FONTS, OUT, GateFail, cfg, env, log, slug

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def now_ist():
    return dt.datetime.now(IST)


def pick_series(slot=None):
    forced = env("SERIES")
    if forced:
        return forced
    at, nslot = next_slot()
    slot = slot or nslot
    plan = cfg()["weekly_plan"][DAYS[at.weekday()]]
    return insights.adjust_series(plan[0] if slot == "morning" else plan[-1])


def next_slot():
    """The next posting time (IST) at least 25 minutes away -> (datetime, 'morning'|'evening').
    Every run, early or late (GitHub sometimes starts hours late), makes the video for THIS slot and schedules it
    on Facebook for exactly that time - so a late run can never post at the wrong time."""
    n = now_ist()
    cands = []
    for i, hm in enumerate(cfg()["publish"].get("times_ist", [])):
        h, m = map(int, hm.split(":"))
        for day in (0, 1, 2):
            at = (n + dt.timedelta(days=day)).replace(hour=h, minute=m, second=0, microsecond=0)
            if at - n >= dt.timedelta(minutes=25):
                cands.append((at, "morning" if h < 14 else "evening"))
    return min(cands)


def publish_slot():
    """Exact Facebook publish time for this run, or None = post right away (PUBLISH_NOW=yes)."""
    if env("PUBLISH_NOW", "no").lower() in ("yes", "true", "1"):
        publish_slot.last = None
        return None
    publish_slot.last = next_slot()[0]
    return publish_slot.last


publish_slot.last = None


def summary(md):
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(md + "\n")


def voice_and_time(scr, series_key, work, is_mock, seed):
    """Voice + timing. -> (ep, parts) or raises GateFail('length: ...')."""
    c = cfg()
    meta = {"seed": seed, "series": series_key, "page_name": c["page_name"],
            "series_label": c["series"][series_key]["label"], "title": scr["title"]}
    ep, parts = timeline.build(scr, work, meta, mock=is_mock)
    if ep["duration"] > c["script"]["max_seconds"] and not is_mock:
        log(f"  {ep['duration']:.1f}s is long -> faster voice")
        ep, parts = timeline.build(scr, work, meta, mock=is_mock, rate="+15%")
    if ep["duration"] > c["script"]["max_seconds"] + 3:
        raise GateFail(f"length: too long ({ep['duration']:.1f}s)")
    if ep["duration"] < c["script"]["min_seconds"]:
        raise GateFail(f"length: too short ({ep['duration']:.1f}s)")
    return ep, parts


def render_video(ep, parts, work, look_seed):
    c = cfg()
    ep["seed"] = look_seed
    wav = work / "mix.wav"
    music.mix(ep, parts, wav, c["video"]["music_volume"], seed=look_seed)
    r = Renderer(ep, fps=c["video"]["fps"])
    video = work / "video.mp4"
    r.render(wav, video, crf=c["video"]["crf"])
    return video, r.look.describe()


def make_art(scr, ep, article, work, seed):
    make_cover(scr, ep, work / "cover.jpg", seed=seed + 2)
    if scr.get("image_post", {}).get("points") and not article.get("news"):
        stat = next((s.get("value") for s in scr["scenes"] if s["type"] == "stat" and len(str(s.get("value", ""))) <= 5), None)
        make_poster(scr["image_post"], ep, article["title"], work / "image_post.jpg", seed=seed + 1, badge=stat)


def _words(scr):
    return len(scr["hook"]["narration"].split()) + sum(len(s["narration"].split()) for s in scr["scenes"])


def build_checked(article, scr, series_key, work, is_mock):
    """Make everything and pass every gate. A failed gate is REPAIRED (doctor) and checked again; only when the
    repairs are used up does this raise GateFail (then the next topic is tried)."""
    from . import doctor
    seed = random.randint(1, 10 ** 9)
    look_seed = seed
    ep = parts = video = look = None
    if not is_mock and cfg()["video"].get("photos", True):
        photos.attach(scr, photos.fetch(article, work))
    need_voice, need_render = True, True
    reviewed = False
    for rnd in range(1, 6):
        (work / "script.json").write_text(json.dumps(scr, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            if need_voice:
                ep, parts = voice_and_time(scr, series_key, work, is_mock, seed)
                need_render = True
            if need_render:
                video, look = render_video(ep, parts, work, look_seed)
            make_art(scr, ep, article, work, look_seed)
            report = gates.run(video, ep, scr, mock=is_mock)
        except GateFail as e:
            msg = str(e)
            log(f"  repair round {rnd}: {msg}")
            if rnd == 5:
                raise
            need_voice = need_render = False
            if msg.startswith("length:") or "duration" in msg:
                too_long = "long" in msg or (ep is not None and ep["duration"] > cfg()["script"]["max_seconds"])
                if not too_long or len(scr["scenes"]) <= 3:
                    raise
                dropped = scr["scenes"].pop(-1)                  # code fix, no AI: drop the last scene
                log(f"  too long -> dropped the last scene ({dropped['type']})")
                need_voice = True
            elif "policy words" in msg:
                doctor.fix_texts(scr, [msg])
            elif "Devanagari" in msg:
                scr, need_voice = scriptmod.hindi_only(scr), True
            elif "voice" in msg or "audio" in msg:
                need_voice = True
            elif any(k in msg for k in ("black", "static", "resolution")):
                look_seed += 7919                                # draw it again with a different look
                need_render = True
            else:
                raise
            continue
        log(f"  gates passed: {report}")
        need_voice = need_render = False                 # what is built stays built unless a repair needs it
        desc = publish_facebook.caption(scr, article)
        if is_mock:
            return scr, ep, video, look, report, desc
        if reviewed:                                   # reviewed once already and fixed: post (code checks passed)
            return scr, ep, video, look, report, desc
        ok, probs = policy.review(video, work / "cover.jpg", report["duration"], {
            "title": scr["title"], "reel_caption": desc, "photo_caption": publish_facebook.photo_caption(scr, article),
            "cover_text": scr.get("thumb_text", []) + [scr.get("thumb_text_en", "")],
            "infographic": scr.get("image_post", {}).get("points", [])})
        if ok:
            return scr, ep, video, look, report, desc
        log(f"  monetisation review -> {probs[:3]} (one text fix, then post)")
        if reviewed:
            return scr, ep, video, look, report, publish_facebook.caption(scr, article)
        reviewed = True
        doctor.fix_texts(scr, probs)
        if not safety.check_script(scr)[0]:
            raise GateFail("text fix added policy words")
        if any(re.search(r"follow|sign-?off|last frame|final frame|outro|end of the video", p, re.I) for p in probs):
            scr["outro"]["cta"] = cfg()["page_name"]               # the end card shows only the channel name
            need_render = True
        elif doctor.visual_problem(probs):
            look_seed += 7919
            need_render = True
    raise GateFail("repairs used up")


def produce_one(series_key, mode, is_mock):
    stamp = now_ist().strftime("%Y%m%d-%H%M")
    page = cfg()["page_name"]
    if is_mock:
        articles = iter([dict(mock.ARTICLE, series=series_key)])
    else:
        articles = topics.pick(series_key, dedupe.used_titles(), seed=None)
    last_err = None
    for n_try, article in enumerate(articles):
        if n_try >= 5:                       # keep a run short; the next run tries again with fresh topics
            break
        series_key = article.get("series", series_key)
        work = OUT / f"{stamp}-{slug(article['title'])}"
        work.mkdir(parents=True, exist_ok=True)
        try:
            if is_mock:
                scr, probs = scriptmod.validate(json.loads(json.dumps(mock.SCRIPT)), cfg()["series"][series_key], page)
                probs += scriptmod.factcheck_code(scr, article["text"])
                if probs:
                    raise GateFail(f"mock script problems: {probs}")
            else:
                notes = insights.writer_notes()
                scr = scriptmod.write(article, series_key, page, extra_rules=notes)
                why = dedupe.hook_problem(scr["hook"]["narration"])
                if why:
                    log(f"  {why} -> neutral hook (no rewrite)")
                    scriptmod.safe_hook(scr, article)
            if not is_mock:
                from .trending import LAST_TERMS
                if LAST_TERMS and not (scr.get("seo") or {}).get("first_line"):
                    scr = seo.optimise(scr, article, LAST_TERMS)      # only if the writer left SEO empty
                scr = scriptmod.hindi_only(scr)
            scr, ep, video, look, report, desc = build_checked(article, scr, series_key, work, is_mock)
            (work / "caption.txt").write_text(desc, encoding="utf-8")
            (work / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            (work / "image_caption.txt").write_text(publish_facebook.photo_caption(scr, article), encoding="utf-8")
            fb_id = story_id = photo_id = None
            if mode in ("draft", "auto") and cfg()["publish"]["facebook"] and not is_mock:
                at = publish_slot() if mode == "auto" else None
                state = "DRAFT" if mode == "draft" else ("SCHEDULED" if at else "PUBLISHED")
                fb_id = publish_facebook.upload_reel(video, desc, state, thumb=work / "cover.jpg", at=at)
                if at:
                    log(f"  Reel scheduled for {at:%d %b %H:%M} IST")
            if mode == "auto" and not is_mock:
                if fb_id:
                    community.first_comment(fb_id, article)
                x = cfg().get("extras", {})
                if x.get("story", True):
                    try:
                        at = publish_slot.last
                        wait = (at - now_ist()).total_seconds() + 90 if at else 0
                        if 0 < wait <= 140 * 60:                 # the Story goes up right after the Reel is live
                            log(f"  waiting {wait / 60:.0f} min to post the Story after the Reel goes live")
                            import time
                            time.sleep(max(0, wait))
                        story_id = publish_facebook.upload_story(video)
                    except Exception as e:
                        log(f"  story failed (the reel is fine): {e}")
                img = work / "image_post.jpg"
                if x.get("image_post", True) and img.exists():
                    try:
                        when = (publish_slot.last or now_ist()) + dt.timedelta(hours=float(x.get("image_post_delay_hours", 3)))
                        photo_id = publish_facebook.upload_photo(img, publish_facebook.photo_caption(scr, article), when)
                    except Exception as e:
                        log(f"  photo post failed (the reel is fine): {e}")
            if fb_id and mode == "auto":
                link = f"https://www.facebook.com/reel/{fb_id}"
                kit = (f"{scr['title']}\n\n{(scr.get('seo') or {}).get('first_line') or scr.get('description', '')}\n\n"
                       f"▶️ पूरा वीडियो देखें: {link}")
                (work / "group_share.txt").write_text(kit, encoding="utf-8")
                summary(f"#### 👥 Groups (Facebook allows this only by hand)\nReel: {link}\n```\n{kit}\n```")
            if not is_mock:
                dedupe.add({"date": now_ist().isoformat(timespec="minutes"), "topic": article["title"],
                            "url": article["url"], "series": series_key, "title": scr["title"],
                            "hook": scr["hook"]["narration"], "duration": report["duration"], "look": look,
                            "mode": mode, "facebook_id": fb_id,
                            "slot": next_slot()[1] if not publish_slot.last else
                            ("morning" if publish_slot.last.hour < 14 else "evening"),
                            "slot_key": (f"{publish_slot.last:%Y-%m-%d}-"
                                         f"{'morning' if publish_slot.last.hour < 14 else 'evening'}")
                            if publish_slot.last else None, "story_id": story_id, "photo_id": photo_id,
                            "trending": bool(article.get("trending")),
                            "facts": [scr["hook"]["narration"]] + [s["narration"] for s in scr["scenes"]],
                            "types": [s["type"] for s in scr["scenes"]], "hook_style": insights.LAST_STYLE[0]})
            summary(f"### ✅ {scr['title']}\n- topic: [{article['title']}]({article['url']})\n- series: {series_key}"
                    f" · {report['duration']}s · look {look} · trending: {bool(article.get('trending'))}\n"
                    f"- mode: **{mode}** · reel `{fb_id}` · story `{story_id}` · photo `{photo_id}`\n\n```\n{desc}\n```")
            log(f"DONE -> {video}")
            return video
        except VoiceError as e:
            raise SystemExit(str(e))
        except llm.LLMError as e:
            raise SystemExit(f"no AI model answered ({e}). Check GEMINI_API_KEY / GROQ_API_KEY.")
        except (GateFail, ValueError) as e:
            last_err = e
            log(f"  ✗ {article['title']}: {e} -> next topic")
            summary(f"- ✗ {article['title']}: {e}")
            continue
    raise SystemExit(f"no video could pass all checks this run (last problem: {last_err})")


def cmd_run(a):
    mode = (a.mode or env("PUBLISH_MODE") or "draft").lower()
    if mode not in ("draft", "auto", "none"):
        raise SystemExit(f"unknown mode {mode}")
    if not raqm_ok():
        raise SystemExit("Pillow has no RAQM support: Hindi text would be drawn wrongly. Install libraqm / libfribidi.")
    # one video per slot: GitHub's schedule, its backups and the external cron (cron-job.org) may all start a
    # run - only the first makes the video. A manual run with force=yes always makes one.
    if os.environ.get("GITHUB_ACTIONS") and env("FORCE", "no").lower() not in ("yes", "true", "1") and not a.mock:
        at, slot = next_slot()
        key = f"{at:%Y-%m-%d}-{slot}"
        done = [e for e in dedupe.history() if e.get("slot_key") == key and e.get("facebook_id")]
        if done:
            log(f"the {slot} video for {at:%d %b} is already made ({done[-1]['topic']}) - nothing to do")
            return
        log(f"making the {slot} video for {at:%d %b %H:%M} IST")
    series_key = a.series or pick_series(a.slot)
    if series_key not in cfg()["series"]:
        raise SystemExit(f"unknown series {series_key}")
    log(f"series={series_key} mode={mode} mock={a.mock}")
    if not a.mock and env("FB_PAGE_TOKEN"):
        try:                                   # learn from the latest Insights before making the next video
            insights.collect()
            insights.learn()
        except Exception as e:
            log(f"  insights skipped: {e}")
    for i in range(int(cfg().get("videos_per_run", 1))):
        produce_one(series_key, mode if not a.mock else "none", a.mock)


def cmd_check(a):
    ok = True

    def line(good, text):
        nonlocal ok
        ok &= bool(good)
        print(("✅ " if good else "❌ ") + text)

    line(raqm_ok(), "Pillow RAQM (Hindi shaping)")
    line(all((FONTS / f).exists() for f in ("Mukta-ExtraBold.ttf", "Poppins-Black.ttf")), "fonts")
    line(len(icon_names()) > 100, f"icons: {len(icon_names())}")
    line(shutil.which("ffmpeg") is not None, "ffmpeg")
    import requests as _rq
    for name in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_TTS_KEY"):
        k = env(name)
        if not k:
            continue
        r = _rq.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent",
                     headers={"x-goog-api-key": k}, json={"contents": [{"parts": [{"text": "Say OK"}]}]}, timeout=60)
        why = "" if r.status_code == 200 else f" -> {r.status_code}: {r.json().get('error', {}).get('message', '')[:160]}"
        line(r.status_code == 200, f"{name} (text){why}")
    line(bool(env("GROQ_API_KEY")), "GROQ_API_KEY (backup)")
    try:
        import tempfile
        from .tts import _gemini_tts, probe_duration
        out = tempfile.mktemp(suffix=".wav")
        _gemini_tts("नमस्ते दोस्तों, मैं हूँ टेक जनरेशन।", out)
        line(probe_duration(out) > 1, f"Gemini Hindi male voice ({cfg()['voice'].get('gemini_voice')})")
    except Exception as e:
        line(False, f"Gemini voice: {str(e)[:200]} (edge-tts Madhur will be used)")
    if env("FB_PAGE_TOKEN"):
        good, msg = publish_facebook.check_token()
        line(good, f"Facebook: {msg}")
    else:
        line(False, "FB_PAGE_ID / FB_PAGE_TOKEN not set")
    try:
        a_ = topics.fetch("Transistor")
        line(a_ and len(a_["text"]) > 5000, "Wikipedia reachable")
    except Exception as e:
        line(False, f"Wikipedia: {e}")
    try:
        from . import trending
        top = trending.wiki_top("en", 1, 50)
        line(len(top) > 10, f"Wikipedia most-viewed list: {len(top)} (e.g. {', '.join(t for t, _ in top[:5])})")
    except Exception as e:
        line(False, f"Wikipedia most-viewed: {e}")
    try:
        from . import trending
        g = trending.google_trends(cfg().get("trending", {}).get("geo", "IN"))
        line(len(g) > 0, f"Google Trends India: {len(g)} (e.g. {', '.join(t for t, _ in g[:5])})")
    except Exception as e:
        line(False, f"Google Trends: {e}")
    try:
        import tempfile
        from .tts import speak
        d = tempfile.mkdtemp()
        wav, dur, words = speak("नमस्ते दोस्तों, आज हम एक कमाल का तथ्य जानेंगे।", d, "voicetest")
        line(dur > 1 and len(words) >= 5, f"Hindi male voice ({cfg()['voice']['name']}): {dur:.1f}s, {len(words)} word timings")
    except Exception as e:
        line(False, f"voice: {e}")
    print("series today:", pick_series("morning"), "/", pick_series("evening"))
    sys.exit(0 if ok else 1)


def main(argv=None):
    p = argparse.ArgumentParser(prog="studio")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--mock", action="store_true", help="no keys / network: sample script, silent voice")
    r.add_argument("--mode", choices=["draft", "auto", "none"])
    r.add_argument("--series")
    r.add_argument("--slot", choices=["morning", "evening"])
    sub.add_parser("check")
    sub.add_parser("insights", help="read Facebook Insights and update what the bot has learned")
    sub.add_parser("community", help="reply to / like / hide new comments")
    a = p.parse_args(argv)
    try:
        {"run": cmd_run, "check": cmd_check, "insights": lambda _a: insights.run(),
         "community": lambda _a: community.run()}[a.cmd](a)
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
