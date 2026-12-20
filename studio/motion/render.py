"""Frame-by-frame motion-graphics renderer: cairo frames piped straight into FFmpeg."""
import subprocess

import cairocffi as cairo

from ..util import log
from .assets import paint, rgbf, text_surf
from .scenes import DRAW
from .scenes import hud, watermark
from .style import H, W, Look, ease_in_out, ease_out, prog, rounded_rect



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
    SIZE = 58
    FONT = "latin"
    MAXW = 920
    Y = 1470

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


# ------------------------------------------------------------------ top bar
def draw_topbar(ctx, look, ep, t):
    P = look.P
    segs = ep["segments"]
    n = len(segs)
    x0, x1, y = 60, W - 60, 62
    gap = 10
    sw = (x1 - x0 - gap * (n - 1)) / n
    for i, s in enumerate(segs):
        x = x0 + i * (sw + gap)
        rounded_rect(ctx, x, y, sw, 8, 4)
        ctx.set_source_rgba(1, 1, 1, 0.18)
        ctx.fill()
        f = prog(t, s["start"], max(0.01, s["end"] - s["start"]))
        if f > 0:
            rounded_rect(ctx, x, y, sw * f, 8, 4)
            ctx.set_source_rgb(*rgbf(P["accent"]))
            ctx.fill()
    # brand
    ctx.set_source_rgb(*rgbf(P["accent"]))
    ctx.arc(96, 150, 34, 0, 6.2832)
    ctx.fill()
    paint(ctx, text_surf("TG", "num", 30, P["ink"], max_w=80, max_lines=1, shadow=False), 96, 153)
    b = text_surf(ep.get("page_name", "Tech Generation").upper(), "latin", 34, "#FFFFFF", max_w=600, max_lines=1,
                  align="left", shadow=False)
    paint(ctx, b, 146 + b.w / 2 - 24, 152)
    sl = text_surf(ep.get("series_label", ""), "bold", 34, P["hi"], max_w=420, max_lines=1, shadow=False)
    paint(ctx, sl, W - 60 - sl.w / 2 + 24, 150)
    src = text_surf("स्रोत: Wikipedia", "medium", 28, "#FFFFFF", max_w=400, max_lines=1, shadow=False)
    paint(ctx, src, W - 60 - src.w / 2 + 24, 198, alpha=0.6)


# ------------------------------------------------------------------ frames
class Renderer:
    def __init__(self, ep, fps=30):
        self.ep = ep
        self.fps = fps
        self.look = Look(ep.get("seed", 1), ep.get("series", "tech"))
        subs = [s.get("en_words") or s.get("words", []) for s in ep["segments"]]
        self.captions = Captions(subs, self.look)
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        self.cuts = [s["start"] for s in ep["segments"][1:]]
        self.T = 0.30
        self.hud_label = {"tech": "TECH FACT", "science": "SCIENCE FACT", "space": "SPACE FACT",
                          "inventions": "INVENTION FACT", "engineering": "ENGINEERING FACT",
                          "nature": "NATURE FACT"}.get(ep.get("series"), "FACT")

    def _layer(self, ctx, i, tl, scale=1.0, dx=0.0, dy=0.0, alpha=1.0):
        seg = self.ep["segments"][i]
        dur = max(0.1, seg["end"] - seg["start"])
        if alpha <= 0.01:
            return
        ctx.push_group()
        s = scale * (1 + 0.035 * min(1.0, tl / dur))          # slow camera push-in
        ctx.translate(W / 2 + dx, 840 + dy)
        ctx.scale(s, s)
        ctx.translate(-W / 2, -840)
        if seg["type"] not in ("hook", "outro"):
            watermark(ctx, self.look, f"{i:02d}", tl)
            hud(ctx, self.look, tl, i, len(self.ep["segments"]) - 2, self.hud_label)
        DRAW[seg["type"]](ctx, self.look, seg, tl, self.ep)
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
        self._layer(ctx, i, tl, scale, dx, dy, alpha)
        for c in self.cuts:
            u = (t - c) / 0.22
            if -1 < u < 1:
                self._streak(ctx, u)
        draw_topbar(ctx, look, ep, t)
        self.captions.draw(ctx, t)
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
