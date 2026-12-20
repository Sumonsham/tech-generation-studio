"""Palettes, easing, background motifs. Every episode gets its own look (palette x motif x transition)."""
import math
import random

import cairocffi as cairo

from .assets import rgbf

W, H = 1080, 1920

PALETTES = {
    "neon_cyan":     dict(bg1="#060A18", bg2="#0F2142", accent="#22D3EE", accent2="#A78BFA", hi="#FDE047", ink="#04121A"),
    "violet":        dict(bg1="#0A0517", bg2="#26104D", accent="#C084FC", accent2="#22D3EE", hi="#FACC15", ink="#160726"),
    "emerald":       dict(bg1="#03120E", bg2="#0B3128", accent="#34D399", accent2="#60A5FA", hi="#FDE68A", ink="#04160F"),
    "solar":         dict(bg1="#130904", bg2="#2F1607", accent="#FB923C", accent2="#F472B6", hi="#FDE047", ink="#1F0C02"),
    "ocean":         dict(bg1="#030F1E", bg2="#0A2C52", accent="#38BDF8", accent2="#34D399", hi="#FBBF24", ink="#031423"),
    "ruby":          dict(bg1="#13050A", bg2="#36101F", accent="#FB7185", accent2="#FBBF24", hi="#67E8F9", ink="#1F0610"),
    "lime":          dict(bg1="#050D06", bg2="#142B13", accent="#A3E635", accent2="#22D3EE", hi="#FDE047", ink="#0B1503"),
    "royal":         dict(bg1="#09091A", bg2="#201C40", accent="#FBBF24", accent2="#818CF8", hi="#F472B6", ink="#1A1204"),
}
SERIES_PALETTES = {
    "tech": ["neon_cyan", "violet", "ocean", "lime"],
    "science": ["emerald", "neon_cyan", "solar", "ruby"],
    "space": ["violet", "ocean", "royal", "neon_cyan"],
    "inventions": ["solar", "royal", "ruby", "ocean"],
    "engineering": ["ocean", "solar", "royal", "lime"],
    "nature": ["emerald", "lime", "ocean", "solar"],
    "cricket": ["emerald", "royal", "ocean", "solar"],
    "history": ["royal", "solar", "ruby", "violet"],
    "geography": ["ocean", "emerald", "lime", "neon_cyan"],
    "gk": ["neon_cyan", "violet", "royal", "ocean"],
    "money": ["royal", "emerald", "solar", "lime"],
    "cinema": ["ruby", "royal", "violet", "solar"],
}
MOTIFS = ["grid", "dots", "circuit", "hex", "rings"]
TRANSITIONS = ["zoom", "push", "rise"]


def ease_out(p):
    p = min(1.0, max(0.0, p))
    return 1 - (1 - p) ** 3


def ease_in_out(p):
    p = min(1.0, max(0.0, p))
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_back(p, s=1.7):
    p = min(1.0, max(0.0, p))
    p -= 1
    return p * p * ((s + 1) * p + s) + 1


def prog(t, start, dur):
    return min(1.0, max(0.0, (t - start) / dur))


class Look:
    def __init__(self, seed, series):
        r = random.Random(seed)
        self.rng = r
        from ..insights import weighted_choice      # looks that hold viewers on this page are picked more often
        self.palette_name = weighted_choice(r, "palette", SERIES_PALETTES.get(series, list(PALETTES)))
        self.P = PALETTES[self.palette_name]
        self.motif = weighted_choice(r, "motif", MOTIFS)
        self.transition = weighted_choice(r, "transition", TRANSITIONS)
        try:                                     # no repeat of a recent look (palette + motif) on this page
            from ..dedupe import history
            recent = {"/".join((e.get("look") or "").split("/")[:2]) for e in history()[-4:]}
            for _ in range(12):
                if f"{self.palette_name}/{self.motif}" not in recent:
                    break
                self.palette_name = weighted_choice(r, "palette", SERIES_PALETTES.get(series, list(PALETTES)))
                self.motif = weighted_choice(r, "motif", MOTIFS)
            self.P = PALETTES[self.palette_name]
        except Exception:
            pass
        self.angle = r.uniform(-0.35, 0.35)
        self.glow_phase = r.uniform(0, 6.28)
        self.particles = [(r.uniform(0, W), r.uniform(0, H), r.uniform(1.5, 4.5), r.uniform(12, 45), r.uniform(0, 6.28))
                          for _ in range(34)]
        self.circuit = self._make_circuit(r)
        self._base = None

    def describe(self):
        return f"{self.palette_name}/{self.motif}/{self.transition}"

    # ---------- background ----------
    def base(self):
        if self._base is None:
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
            c = cairo.Context(s)
            g = cairo.LinearGradient(0, 0, W * 0.3, H)
            g.add_color_stop_rgb(0, *rgbf(self.P["bg2"]))
            g.add_color_stop_rgb(0.55, *rgbf(self.P["bg1"]))
            g.add_color_stop_rgb(1, *rgbf(self.P["bg1"]))
            c.set_source(g)
            c.paint()
            v = cairo.RadialGradient(W / 2, H * 0.45, H * 0.25, W / 2, H * 0.45, H * 0.75)
            v.add_color_stop_rgba(0, 0, 0, 0, 0)
            v.add_color_stop_rgba(1, 0, 0, 0, 0.55)
            c.set_source(v)
            c.paint()
            self._base = s
        return self._base

    def _make_circuit(self, r):
        paths = []
        for _ in range(16):
            x, y = r.choice([0, W]), r.uniform(150, H - 150)
            pts = [(x, y)]
            dx = 1 if x == 0 else -1
            for _ in range(r.randint(3, 5)):
                x += dx * r.uniform(80, 260)
                pts.append((x, y))
                y += r.choice([-1, 1]) * r.uniform(40, 160)
                pts.append((x, y))
            paths.append(pts)
        return paths

    def draw_background(self, ctx, t):
        P = self.P
        ctx.set_source_surface(self.base(), 0, 0)
        ctx.paint()
        # two slow glows
        for i, col in enumerate((P["accent"], P["accent2"])):
            ph = self.glow_phase + i * 2.4
            gx = W * (0.5 + 0.42 * math.sin(t * 0.21 + ph))
            gy = H * (0.35 + 0.3 * math.cos(t * 0.17 + ph) + i * 0.25)
            g = cairo.RadialGradient(gx, gy, 0, gx, gy, 620)
            g.add_color_stop_rgba(0, *rgbf(col), 0.20)
            g.add_color_stop_rgba(1, *rgbf(col), 0)
            ctx.set_source(g)
            ctx.paint()
        a = rgbf(P["accent"])
        m = self.motif
        ctx.save()
        if m == "grid":
            off = (t * 22) % 90
            ctx.set_line_width(1.5)
            ctx.set_source_rgba(*a, 0.07)
            for i in range(-1, 13):
                x = i * 90 + off * 0.3
                ctx.move_to(x, 0); ctx.line_to(x, H)
            for j in range(-1, 23):
                y = j * 90 + off
                ctx.move_to(0, y); ctx.line_to(W, y)
            ctx.stroke()
        elif m == "dots":
            for i in range(13):
                for j in range(23):
                    x, y = 45 + i * 85, 40 + j * 85
                    wave = 0.5 + 0.5 * math.sin(t * 1.6 - (x + y) * 0.006)
                    ctx.set_source_rgba(*a, 0.05 + 0.12 * wave)
                    ctx.arc(x, y, 2.2 + 2 * wave, 0, 6.2832)
                    ctx.fill()
        elif m == "circuit":
            ctx.set_line_width(2.5)
            for k, pts in enumerate(self.circuit):
                ctx.set_source_rgba(*a, 0.10)
                ctx.move_to(*pts[0])
                for p in pts[1:]:
                    ctx.line_to(*p)
                ctx.stroke()
                ex, ey = pts[-1]
                ctx.arc(ex, ey, 6, 0, 6.2832)
                ctx.stroke()
                # a pulse running along the trace
                segs = list(zip(pts, pts[1:]))
                lens = [math.dist(p, q) for p, q in segs]
                tot = sum(lens)
                d = ((t * 260 + k * 400) % (tot + 600))
                if d < tot:
                    for (p, q), L in zip(segs, lens):
                        if d <= L:
                            f = d / L
                            px, py = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                            g = cairo.RadialGradient(px, py, 0, px, py, 22)
                            g.add_color_stop_rgba(0, *a, 0.9)
                            g.add_color_stop_rgba(1, *a, 0)
                            ctx.set_source(g)
                            ctx.arc(px, py, 22, 0, 6.2832)
                            ctx.fill()
                            break
                        d -= L
        elif m == "hex":
            R = 70
            hw = R * math.sqrt(3)
            ctx.set_line_width(2)
            for j in range(-1, 20):
                for i in range(-1, 8):
                    cx = i * hw + (hw / 2 if j % 2 else 0)
                    cy = j * R * 1.5 + (t * 12) % (R * 3)
                    lit = 0.5 + 0.5 * math.sin(t * 0.9 + i * 1.3 + j * 0.7)
                    ctx.set_source_rgba(*a, 0.04 + 0.08 * lit ** 3)
                    for k in range(6):
                        an = math.pi / 6 + k * math.pi / 3
                        (ctx.move_to if k == 0 else ctx.line_to)(cx + R * math.cos(an), cy + R * math.sin(an))
                    ctx.close_path()
                    ctx.stroke()
        elif m == "rings":
            ctx.set_line_width(2)
            cx, cy = W * 0.5, H * 0.42
            for k in range(9):
                rr = ((t * 40 + k * 140) % 1260)
                ctx.set_source_rgba(*a, 0.10 * (1 - rr / 1260))
                ctx.arc(cx, cy, rr + 30, 0, 6.2832)
                ctx.stroke()
        ctx.restore()
        # floating particles
        for (x, y, rad, sp, ph) in self.particles:
            yy = (y - t * sp) % H
            xx = x + 14 * math.sin(t * 0.6 + ph)
            ctx.set_source_rgba(*a, 0.22 + 0.18 * math.sin(t * 2 + ph))
            ctx.arc(xx, yy, rad, 0, 6.2832)
            ctx.fill()


def rounded_rect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def glow(ctx, x, y, r, col, a=0.45):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *rgbf(col), a)
    g.add_color_stop_rgba(1, *rgbf(col), 0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 6.2832)
    ctx.fill()
