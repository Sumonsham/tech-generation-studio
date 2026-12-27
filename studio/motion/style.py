"""Palettes, spring physics, and layered 3D background motifs. Every episode gets its own pro look."""
import math
import random

import cairocffi as cairo

from .assets import rgbf

W, H = 1080, 1920

PALETTES = {
    "neon_cyan":     dict(bg1="#050916", bg2="#0E2348", accent="#22D3EE", accent2="#A78BFA", hi="#FDE047", ink="#04121A"),
    "violet":        dict(bg1="#090416", bg2="#271052", accent="#C084FC", accent2="#22D3EE", hi="#FACC15", ink="#160726"),
    "emerald":       dict(bg1="#03110D", bg2="#0B332A", accent="#34D399", accent2="#60A5FA", hi="#FDE68A", ink="#04160F"),
    "solar":         dict(bg1="#120804", bg2="#311607", accent="#FB923C", accent2="#F472B6", hi="#FDE047", ink="#1F0C02"),
    "ocean":         dict(bg1="#030E1D", bg2="#0A2E56", accent="#38BDF8", accent2="#34D399", hi="#FBBF24", ink="#031423"),
    "ruby":          dict(bg1="#12050A", bg2="#381020", accent="#FB7185", accent2="#FBBF24", hi="#67E8F9", ink="#1F0610"),
    "lime":          dict(bg1="#050D06", bg2="#142D14", accent="#A3E635", accent2="#22D3EE", hi="#FDE047", ink="#0B1503"),
    "royal":         dict(bg1="#080819", bg2="#211C44", accent="#FBBF24", accent2="#818CF8", hi="#F472B6", ink="#1A1204"),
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


def ease_spring(p, damping=6.2, freq=11.5):
    """Damped spring easing for natural, snappy motion graphics."""
    p = min(1.0, max(0.0, p))
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    return 1.0 - math.exp(-damping * p) * math.cos(freq * p)


def prog(t, start, dur):
    if dur <= 0:
        return 1.0 if t >= start else 0.0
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
        self.particles = [(r.uniform(0, W), r.uniform(0, H), r.uniform(1.5, 4.5), r.uniform(14, 52), r.uniform(0, 6.28))
                          for _ in range(38)]
        self.stars = [(r.uniform(0, W), r.uniform(0, H * 0.78), r.uniform(1.0, 2.8), r.uniform(0, 6.28))
                      for _ in range(46)]
        self.circuit = self._make_circuit(r)
        self._base = None

    def describe(self):
        return f"{self.palette_name}/{self.motif}/{self.transition}"

    # ---------- background ----------
    def base(self):
        if self._base is None:
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
            c = cairo.Context(s)
            g = cairo.LinearGradient(0, 0, W * 0.35, H)
            g.add_color_stop_rgb(0, *rgbf(self.P["bg2"]))
            g.add_color_stop_rgb(0.48, *rgbf(self.P["bg1"]))
            g.add_color_stop_rgb(1, *rgbf(self.P["bg1"]))
            c.set_source(g)
            c.paint()
            # subtle top studio spotlight
            spot = cairo.RadialGradient(W / 2, 160, 40, W / 2, 260, 920)
            spot.add_color_stop_rgba(0, *rgbf(self.P["accent"]), 0.14)
            spot.add_color_stop_rgba(1, *rgbf(self.P["accent"]), 0.0)
            c.set_source(spot)
            c.paint()
            # edge vignette
            v = cairo.RadialGradient(W / 2, H * 0.45, H * 0.22, W / 2, H * 0.45, H * 0.78)
            v.add_color_stop_rgba(0, 0, 0, 0, 0)
            v.add_color_stop_rgba(1, 0, 0, 0, 0.62)
            c.set_source(v)
            c.paint()
            self._base = s
        return self._base

    def _make_circuit(self, r):
        paths = []
        for _ in range(14):
            x, y = r.choice([0, W]), r.uniform(160, H - 320)
            pts = [(x, y)]
            dx = 1 if x == 0 else -1
            for _ in range(r.randint(3, 5)):
                x += dx * r.uniform(90, 260)
                pts.append((x, y))
                y += r.choice([-1, 1]) * r.uniform(45, 160)
                pts.append((x, y))
            paths.append(pts)
        return paths

    def _draw_circuit_motif(self, ctx, t):
        P = self.P
        a = rgbf(P["accent"])
        hi = rgbf(P["hi"])
        for idx, pts in enumerate(self.circuit):
            ctx.set_line_width(2.5)
            ctx.set_source_rgba(*a, 0.14)
            ctx.move_to(*pts[0])
            for pt in pts[1:]:
                ctx.line_to(*pt)
            ctx.stroke()
            # circuit node dots
            for pt in pts[1:-1]:
                ctx.arc(pt[0], pt[1], 4.5, 0, 6.2832)
                ctx.set_source_rgba(*a, 0.22)
                ctx.fill()
            # animated glowing data packet racing along the trace
            segs = len(pts) - 1
            if segs > 0:
                u = (t * (0.28 + 0.05 * (idx % 4)) + idx * 0.19) % 1.0
                pos = u * segs
                si = min(segs - 1, int(pos))
                frac = pos - si
                px = pts[si][0] + (pts[si + 1][0] - pts[si][0]) * frac
                py = pts[si][1] + (pts[si + 1][1] - pts[si][1]) * frac
                glow(ctx, px, py, 26, P["accent"], 0.45)
                ctx.arc(px, py, 4.5, 0, 6.2832)
                ctx.set_source_rgba(*hi, 0.92)
                ctx.fill()

    def _draw_hex_motif(self, ctx, t):
        P = self.P
        a = rgbf(P["accent"])
        a2 = rgbf(P["accent2"])
        r = 68
        dx = r * 1.5
        dy = r * math.sqrt(3)
        ctx.set_line_width(2)
        for col in range(-1, int(W / dx) + 2):
            for row in range(-1, int(1340 / dy) + 2):
                cx = col * dx
                cy = row * dy + (dy / 2 if col % 2 else 0)
                pulse = 0.5 + 0.5 * math.sin(t * 1.4 + col * 0.7 + row * 0.9)
                if pulse < 0.35:
                    continue
                for k in range(6):
                    ang = k * math.pi / 3
                    px, py = cx + r * 0.92 * math.cos(ang), cy + r * 0.92 * math.sin(ang)
                    (ctx.move_to if k == 0 else ctx.line_to)(px, py)
                ctx.close_path()
                if pulse > 0.88:
                    ctx.set_source_rgba(*a2, 0.09 * (pulse - 0.85) * 6)
                    ctx.fill_preserve()
                ctx.set_source_rgba(*a, 0.06 + 0.08 * pulse)
                ctx.stroke()

    def _draw_rings_motif(self, ctx, t):
        P = self.P
        a = rgbf(P["accent"])
        a2 = rgbf(P["accent2"])
        cx, cy = W / 2, 760
        for i in range(4):
            rad = 260 + i * 145
            ctx.save()
            ctx.translate(cx, cy)
            ctx.rotate(self.angle + (0.25 if i % 2 else -0.2) * math.sin(t * 0.4 + i))
            ctx.scale(1.0, 0.34 + 0.06 * i)
            ctx.set_line_width(3.0)
            ctx.set_dash([36, 22] if i % 2 else [80, 18], t * (40 if i % 2 else -32))
            ctx.set_source_rgba(*(a if i % 2 == 0 else a2), 0.22 - i * 0.03)
            ctx.arc(0, 0, rad, 0, 6.2832)
            ctx.stroke()
            ctx.restore()

    def _draw_dots_motif(self, ctx, t):
        P = self.P
        a = rgbf(P["accent"])
        a2 = rgbf(P["accent2"])
        step = 90
        drift = (t * 28) % step
        for x in range(45, W, step):
            for y in range(120, 1340, step):
                yy = y + drift
                wave = 0.5 + 0.5 * math.sin(t * 1.8 + x * 0.008 + y * 0.006)
                r = 2.0 + 3.2 * wave
                ctx.arc(x, yy, r, 0, 6.2832)
                ctx.set_source_rgba(*(a if (x + y) % 180 == 0 else a2), 0.08 + 0.16 * wave)
                ctx.fill()

    def draw_background(self, ctx, t):
        P = self.P
        ctx.set_source_surface(self.base(), 0, 0)
        ctx.paint()

        # Volumetric aurora glows
        for i, col in enumerate((P["accent"], P["accent2"])):
            ph = self.glow_phase + i * 2.4
            gx = W * (0.5 + 0.42 * math.sin(t * 0.21 + ph))
            gy = H * (0.32 + 0.26 * math.cos(t * 0.17 + ph) + i * 0.26)
            g = cairo.RadialGradient(gx, gy, 0, gx, gy, 680)
            g.add_color_stop_rgba(0, *rgbf(col), 0.22)
            g.add_color_stop_rgba(0.5, *rgbf(col), 0.07)
            g.add_color_stop_rgba(1, *rgbf(col), 0)
            ctx.set_source(g)
            ctx.paint()

        # Subtle diagonal volumetric light beam
        ctx.save()
        bx = W * (0.3 + 0.4 * math.sin(t * 0.15 + self.glow_phase))
        ctx.translate(bx, 0)
        ctx.rotate(0.28)
        beam = cairo.LinearGradient(-180, 0, 180, 0)
        beam.add_color_stop_rgba(0, *rgbf(P["accent"]), 0)
        beam.add_color_stop_rgba(0.5, *rgbf(P["accent"]), 0.065)
        beam.add_color_stop_rgba(1, *rgbf(P["accent"]), 0)
        ctx.set_source(beam)
        ctx.rectangle(-180, -200, 360, H + 400)
        ctx.fill()
        ctx.restore()

        # Twinkling depth starfield
        for sx, sy, sr, sph in self.stars:
            al = 0.14 + 0.24 * (0.5 + 0.5 * math.sin(t * 2.3 + sph))
            ctx.arc(sx, sy, sr, 0, 6.2832)
            ctx.set_source_rgba(1, 1, 1, al)
            ctx.fill()

        # Distinct active motif layer
        if self.motif == "circuit":
            self._draw_circuit_motif(ctx, t)
        elif self.motif == "hex":
            self._draw_hex_motif(ctx, t)
        elif self.motif == "rings":
            self._draw_rings_motif(ctx, t)
        elif self.motif == "dots":
            self._draw_dots_motif(ctx, t)

        from .three import cube3d, sphere
        a = rgbf(P["accent"])
        hz = 1320                                          # 3D perspective studio floor
        g = cairo.LinearGradient(0, hz, 0, H)
        g.add_color_stop_rgba(0, *a, 0.02)
        g.add_color_stop_rgba(0.25, *a, 0.14)
        g.add_color_stop_rgba(1, *a, 0.30)
        ctx.set_source(g)
        ctx.rectangle(0, hz, W, H - hz)
        ctx.fill()

        # Glowing horizon line
        hl = cairo.LinearGradient(0, hz, W, hz)
        hl.add_color_stop_rgba(0, *a, 0)
        hl.add_color_stop_rgba(0.5, *rgbf(P["hi"]), 0.45)
        hl.add_color_stop_rgba(1, *a, 0)
        ctx.set_source(hl)
        ctx.rectangle(0, hz - 2, W, 4)
        ctx.fill()

        # Perspective floor lines
        ctx.set_line_width(2.5)
        for i in range(-9, 10):
            ctx.move_to(W / 2 + i * 42, hz)
            ctx.line_to(W / 2 + i * 350, H)
        for k in range(10):
            u = ((k + t * 0.85) % 10) / 10
            yy = hz + (H - hz) * (u * u)
            ctx.move_to(0, yy)
            ctx.line_to(W, yy)
        ctx.set_source_rgba(*a, 0.24 if self.motif == "grid" else 0.15)
        ctx.stroke()

        # Floating true-3D rotating wireframe cubes & glossy 3D spheres (parallax depth)
        for i, (x, y, rad, sp, ph) in enumerate(self.particles[:14]):
            depth = 0.55 + 0.45 * (i % 3) / 2.0
            yy = (y - t * sp * 1.4 * depth) % (H + 220) - 110
            xx = (x * 0.22 if i % 2 else W - x * 0.22) + 34 * math.sin(t * 0.75 + ph)
            r = rad * (6.5 + 5.0 * (i % 3))
            col = P["accent"] if i % 3 else P["accent2"]
            if i % 3 == 0:
                cube3d(ctx, xx, yy, r * 1.15, t * 0.7 + ph, t * 0.5 + ph * 0.7, col, alpha=0.42 * depth)
            else:
                sphere(ctx, xx, yy, r * 0.75, col, 0.48 * depth)


def rounded_rect(ctx, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def glow(ctx, x, y, r, col, a=0.45):
    if r <= 0 or a <= 0.002:
        return
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *rgbf(col), a)
    g.add_color_stop_rgba(1, *rgbf(col), 0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 6.2832)
    ctx.fill()
