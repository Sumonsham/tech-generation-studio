"""Frame-by-frame motion-graphics renderer: cairo frames piped straight into FFmpeg."""
import math
import subprocess

import cairocffi as cairo

from ..util import cfg, log
from .assets import paint, rgbf, text_surf
from .photo import FULL, backdrop, credit, lower_third
from .scenes import DRAW
from .scenes import hud, watermark
from .style import H, W, Look, ease_in_out, ease_out, prog



# ------------------------------------------------------------------ captions
PUNCT = ("।", ".", "?", "!", ",", ":", ";", "॥")


def chunk_words(words, target=4):
    """Balanced subtitle chunks of 3-5 words (no lonely last word)."""
    n = len(words)
    if not n:
        return []
    k = max(1, round(n / target))
    sizes = [n // k + (1 if i < n % k else 0) for i in range(k)]
    chunks, i = [], 0
    for sz in sizes:
        chunks.append(words[i:i + sz])
        i += sz
    out = []
    for j, c in enumerate(chunks):
        end = chunks[j + 1][0]["s"] if j + 1 < len(chunks) else c[-1]["e"] + 0.4
        out.append({"words": c, "s": c[0]["s"], "e": min(end, c[-1]["e"] + 0.6)})
    return out


class Captions:
    """English subtitles at the bottom (YouTube style: bold white, black outline, the spoken word in colour)."""
    SIZE = 56
    FONT = "latin"
    MAXW = 920
    Y = 1420

    def __init__(self, seg_words, look):
        self.look = look
        self.chunks = [c for ws in seg_words for c in chunk_words(ws)]
        self._layout = {}

    def _lay(self, i):
        if i in self._layout:
            return self._layout[i]
        from .assets import font
        f = font(self.FONT, self.SIZE)
        space = f.getlength(" ")
        hi = self.look.P["hi"]
        items = []
        for w in self.chunks[i]["words"]:
            kw = dict(max_w=3000, max_lines=1, shadow=True, fit=False, stroke=7, stroke_color="#000000")
            a = text_surf(w["w"], self.FONT, self.SIZE, "#FFFFFF", **kw)
            b = text_surf(w["w"], self.FONT, self.SIZE, hi, **kw)
            items.append((w, a, b, f.getlength(w["w"])))
        lines, cur, cw = [], [], 0
        for it in items:
            if cur and cw + space + it[3] > self.MAXW:
                lines.append((cur, cw))
                cur, cw = [], 0
            cw += (space if cur else 0) + it[3]
            cur.append(it)
        if cur:
            lines.append((cur, cw))
        lh = self.SIZE * 1.28
        placed = []
        y = self.Y - lh * (len(lines) - 1) / 2
        for line, lw in lines:
            x = W / 2 - lw / 2
            for (w, a, b, ww) in line:
                placed.append((w, a, b, x + ww / 2, y))
                x += ww + space
            y += lh
        self._layout[i] = placed
        return placed

    def draw(self, ctx, t):
        for i, ch in enumerate(self.chunks):
            if ch["s"] - 0.05 <= t < ch["e"]:
                placed = self._lay(i)
                p = ease_out(prog(t, ch["s"] - 0.05, 0.14))
                act = None
                for (w, *_r) in placed:
                    if w["s"] <= t:
                        act = w
                for (w, a, b, x, y) in placed:
                    paint(ctx, b if w is act else a, x, y + (1 - p) * 18, alpha=p)
                return


class BengaliLine:
    """Bengali subtitle under the English one: the whole phrase of the moment, no word highlight."""
    Y = 1505

    def __init__(self, seg_words, look):
        self.look = look
        self.chunks = [c for ws in seg_words for c in chunk_words(ws, target=5)]

    def draw(self, ctx, t):
        for ch in self.chunks:
            if ch["s"] - 0.05 <= t < ch["e"]:
                txt = " ".join(w["w"] for w in ch["words"])
                s = text_surf(txt, "bn", 46, "#FFE9A8", max_w=960, max_lines=2, shadow=True, stroke=6,
                              stroke_color="#000000", spacing=1.0)
                p = ease_out(prog(t, ch["s"] - 0.05, 0.14))
                paint(ctx, s, W / 2, self.Y + s.h / 2 - 30, alpha=p)
                return


# ------------------------------------------------------------------ top bar
def draw_topbar(ctx, look, ep, t):
    """A clean Reel: no story-style progress bars, no profile picture/name row (Facebook already shows the page
    on a Reel). Only a small, quiet channel watermark (helps originality: our own branded content) and the series."""
    P = look.P
    wm = text_surf("TECH GENERATION", "latin", 26, "#FFFFFF", max_w=600, max_lines=1, shadow=True)
    paint(ctx, wm, W / 2, 120, alpha=0.42)
    sl = text_surf(ep.get("series_label", ""), "bold", 30, P["hi"], max_w=500, max_lines=1, shadow=True)
    paint(ctx, sl, W / 2, 162, alpha=0.75)


# ------------------------------------------------------------------ frames
class Renderer:
    def __init__(self, ep, fps=30):
        self.ep = ep
        self.fps = fps
        self.look = Look(ep.get("seed", 1), ep.get("series", "tech"))
        subs = [s.get("en_words") or s.get("words", []) for s in ep["segments"]]
        self.captions = Captions(subs, self.look)
        self.bengali = BengaliLine([s.get("bn_words") or [] for s in ep["segments"]], self.look)
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        self.cuts = [s["start"] for s in ep["segments"][1:]]
        self.T = 0.30
        self.hud_label = {"tech": "TECH FACT", "science": "SCIENCE FACT", "space": "SPACE FACT",
                          "inventions": "INVENTION FACT", "engineering": "ENGINEERING FACT",
                          "nature": "NATURE FACT", "cricket": "CRICKET FACT", "cinema": "CINEMA FACT",
                          "history": "HISTORY FACT", "geography": "GEOGRAPHY FACT", "gk": "GK FACT",
                          "money": "MONEY FACT"}.get(ep.get("series"), "FACT")

    def _layer(self, ctx, i, tl, scale=1.0, dx=0.0, dy=0.0, alpha=1.0, sx=1.0):
        seg = self.ep["segments"][i]
        dur = max(0.1, seg["end"] - seg["start"])
        if alpha <= 0.01:
            return
        ctx.push_group()
        s = scale * (1 + 0.035 * min(1.0, tl / dur))          # slow camera push-in
        s *= 1 + 0.045 * max(0.0, 1 - (tl % 2.5) / 0.35) if tl > 2.0 else 1
        ctx.translate(W / 2 + dx, 840 + dy)
        ctx.scale(s * sx, s)
        ctx.translate(-W / 2, -840)
        photo = seg["data"].get("photo") if seg["type"] != "map" else None
        if photo:
            backdrop(ctx, photo, min(1.0, tl / dur), i, dim=0.0 if seg["type"] in FULL else 0.62)
        if photo and seg["type"] in FULL:
            lower_third(ctx, self.look, seg, tl, self.ep)
        else:
            if seg["type"] not in ("hook", "outro"):
                watermark(ctx, self.look, f"{i:02d}", tl)
                hud(ctx, self.look, tl, i, len(self.ep["segments"]) - 2, self.hud_label)
            DRAW[seg["type"]](ctx, self.look, seg, tl, self.ep)
        if photo:
            credit(ctx, seg["data"].get("credit"))
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)

    def _streak(self, ctx, u):
        """Light streak + soft flash across a cut (u: -1..1, 0 = the cut)."""
        P = self.look.P
        a = 1 - abs(u)
        ctx.set_source_rgba(1, 1, 1, 0.10 * a)
        ctx.paint()
        x = W / 2 + u * W * 1.1
        for wdt, col, al in ((150, P["accent"], 0.25), (26, P["accent"], 0.8), (6, "#FFFFFF", 0.95)):
            ctx.save()
            ctx.translate(x, H / 2)
            ctx.rotate(0.38)
            g = cairo.LinearGradient(-wdt, 0, wdt, 0)
            g.add_color_stop_rgba(0, *rgbf(col), 0)
            g.add_color_stop_rgba(0.5, *rgbf(col), al * a)
            g.add_color_stop_rgba(1, *rgbf(col), 0)
            ctx.set_source(g)
            ctx.rectangle(-wdt, -H, wdt * 2, H * 2)
            ctx.fill()
            ctx.restore()

    def frame(self, t):
        ctx = cairo.Context(self.surface)
        look, ep = self.look, self.ep
        look.draw_background(ctx, t)
        segs = ep["segments"]
        i = len(segs) - 1
        for k, s in enumerate(segs):
            if t < s["end"]:
                i = k
                break
        seg = segs[i]
        tl = t - seg["start"]
        T = self.T
        kind = look.transition
        scale, dx, dy, alpha = 1.0, 0.0, 0.0, 1.0
        if i < len(segs) - 1 and t > seg["end"] - T:              # leaving
            p = ease_in_out((t - (seg["end"] - T)) / T)
            alpha = 1 - 0.8 * p
            if kind == "zoom":
                scale = 1 + 0.14 * p
            elif kind == "push":
                dx = -300 * p
            else:
                dy = -240 * p
        elif i > 0 and tl < T:                                    # arriving
            p = ease_out(tl / T)
            alpha = 0.25 + 0.75 * p
            if kind == "zoom":
                scale = 0.88 + 0.12 * p
            elif kind == "push":
                dx = 300 * (1 - p)
            else:
                dy = 240 * (1 - p)
        sx = 1.0
        edge = min(tl if i > 0 else T, seg["end"] - t if i < len(segs) - 1 else T)
        if edge < T and not seg["data"].get("photo"):                                      # 3D card-flip between scenes
            sx = max(0.08, math.sin(max(0.0, edge) / T * math.pi / 2))
        self._layer(ctx, i, tl, scale, dx, dy, alpha, sx)
        for c in self.cuts:
            u = (t - c) / 0.22
            if -1 < u < 1:
                self._streak(ctx, u)
        draw_topbar(ctx, look, ep, t)
        self.captions.draw(ctx, t)
        if cfg()["video"].get("bengali_subtitle", True):
            self.bengali.draw(ctx, t)
        self.surface.flush()
        return self.surface

    def still(self, t, path):
        self.frame(t).write_to_png(path)

    def render(self, audio_wav, out_mp4, crf=20):
        dur = self.ep["duration"]
        n = int(round(dur * self.fps))
        cmd = ["ffmpeg", "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(self.fps), "-i", "-",
               "-i", str(audio_wav),
               "-map", "0:v", "-map", "1:a",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
               "-profile:v", "high", "-r", str(self.fps), "-g", str(self.fps * 2),
               "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
               "-movflags", "+faststart", "-shortest", str(out_mp4)]
        log(f"rendering {n} frames ({dur:.1f}s) look={self.look.describe()}")
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for i in range(n):
                surf = self.frame(i / self.fps)
                p.stdin.write(bytes(surf.get_data()))
                if i and i % (self.fps * 10) == 0:
                    log(f"  {i}/{n} frames")
        finally:
            p.stdin.close()
            rc = p.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed ({rc})")
        return out_mp4
