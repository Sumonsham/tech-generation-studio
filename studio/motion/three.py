"""3D-style drawing: extruded cards, a spinning globe that zooms to a place, and the channel's cartoon robot."""
import json
import math

import cairocffi as cairo
import numpy as np

from ..util import ASSETS, cfg
from .assets import rgbf
from .style import W, ease_in_out, ease_out, glow, prog, rounded_rect

_LAND = None


def mix(col, other, k):
    a, b = rgbf(col), (rgbf(other) if isinstance(other, str) else other)
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def card3d(ctx, P, x, y, w, h, alpha=1.0, color=None, depth=22, r=44):
    """A thick tile: ground shadow, coloured side wall, lit face."""
    if alpha <= 0:
        return
    col = color or P["accent"]
    for k in (3, 2, 1):
        rounded_rect(ctx, x - 6 * k + 10, y + depth + 8 * k, w + 12 * k, h, r + 6 * k)
        ctx.set_source_rgba(0, 0, 0, 0.09 * alpha)
        ctx.fill()
    for i in range(depth, 0, -2):
        rounded_rect(ctx, x + i * 0.35, y + i, w, h, r)
        ctx.set_source_rgba(*mix(col, P["bg1"], 0.25 + 0.4 * i / depth), alpha)
        ctx.fill()
    g = cairo.LinearGradient(x, y, x + w * 0.4, y + h)
    g.add_color_stop_rgba(0, *mix(P["bg2"], (1, 1, 1), 0.16), alpha)
    g.add_color_stop_rgba(1, *mix(P["bg2"], P["bg1"], 0.35), alpha)
    rounded_rect(ctx, x, y, w, h, r)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgbf(col), 0.95 * alpha)
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.35 * alpha)
    ctx.set_line_width(3)
    ctx.move_to(x + r, y + 7)
    ctx.line_to(x + w - r, y + 7)
    ctx.stroke()


def sphere(ctx, x, y, r, col, alpha=1.0):
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.05, x, y, r)
    g.add_color_stop_rgba(0, *mix(col, (1, 1, 1), 0.75), alpha)
    g.add_color_stop_rgba(0.45, *rgbf(col), alpha)
    g.add_color_stop_rgba(1, *mix(col, (0, 0, 0), 0.65), alpha)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 6.2832)
    ctx.fill()


def _land():
    global _LAND
    if _LAND is None:
        with open(ASSETS / "geo" / "land.json") as f:
            _LAND = [np.radians(np.array(r, dtype=np.float64)) for r in json.load(f)]
    return _LAND


def project(lon, lat, lon0, lat0):
    """Orthographic projection of radians -> unit disc x, y (up) and visibility."""
    d = lon - lon0
    cl = np.cos(lat)
    x = cl * np.sin(d)
    y = math.cos(lat0) * np.sin(lat) - math.sin(lat0) * cl * np.cos(d)
    z = math.sin(lat0) * np.sin(lat) + math.cos(lat0) * cl * np.cos(d)
    return x, y, z


def globe(ctx, P, cx, cy, R, lon0, lat0):
    """Coastlines only (no political borders) on a lit sphere. lon0/lat0 in degrees."""
    lon0, lat0 = math.radians(lon0), math.radians(lat0)
    glow(ctx, cx, cy, R * 1.35, P["accent"], 0.45)
    sphere(ctx, cx, cy, R, "#1E78C8")
    ctx.save()
    ctx.arc(cx, cy, R, 0, 6.2832)
    ctx.clip()
    for ring in _land():
        x, y, z = project(ring[:, 0], ring[:, 1], lon0, lat0)
        if not (z > 0).any():
            continue
        hidden = z <= 0
        if hidden.any():                                   # pull hidden points onto the edge of the globe
            n = np.hypot(x[hidden], y[hidden]) + 1e-9
            x[hidden] /= n
            y[hidden] /= n
        px, py = cx + R * x, cy - R * y
        ctx.move_to(px[0], py[0])
        for a, b in zip(px[1:].tolist(), py[1:].tolist()):
            ctx.line_to(a, b)
        ctx.close_path()
    ctx.set_source_rgb(*rgbf("#3CCB7F"))
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.7)
    ctx.set_line_width(2)
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.14)                     # latitude / longitude lines
    ctx.set_line_width(1.5)
    lines = [(np.radians(np.full(61, m)), np.radians(np.linspace(-90, 90, 61))) for m in range(-180, 180, 20)]
    lines += [(np.radians(np.linspace(-180, 180, 121)), np.radians(np.full(121, p))) for p in range(-60, 80, 20)]
    for lon, lat in lines:
        x, y, z = project(lon, lat, lon0, lat0)
        pen = False
        for a, b, v in zip((cx + R * x).tolist(), (cy - R * y).tolist(), (z > 0).tolist()):
            if v:
                (ctx.line_to if pen else ctx.move_to)(a, b)
            pen = v
        ctx.stroke()
    shade = cairo.RadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R)
    shade.add_color_stop_rgba(0, 1, 1, 1, 0.18)
    shade.add_color_stop_rgba(0.6, 0, 0, 0, 0)
    shade.add_color_stop_rgba(1, 0, 0, 0.1, 0.6)
    ctx.set_source(shade)
    ctx.paint()
    ctx.restore()


def pin(ctx, P, x, y, t):
    """Drops onto the point, bounces, sends ripples."""
    if t <= 0:
        return
    drop = 1 - ease_out(prog(t, 0, 0.4))
    bounce = math.sin(max(0, t - 0.4) * 11) * 30 * math.exp(-max(0, t - 0.4) * 4) if t > 0.4 else 0
    for k in range(3):
        u = (t * 0.8 + k / 3) % 1
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1, 0.45)
        ctx.arc(0, 0, 20 + u * 170, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(*rgbf(P["hi"]), 0.9 * (1 - u))
        ctx.set_line_width(6)
        ctx.stroke()
    hy = y - 130 - drop * 500 - abs(bounce)
    ctx.move_to(x, hy + 130)
    ctx.curve_to(x - 20, hy + 80, x - 72, hy + 40, x - 72, hy)
    ctx.arc(x, hy, 72, math.pi, 2 * math.pi)
    ctx.curve_to(x + 72, hy + 40, x + 20, hy + 80, x, hy + 130)
    ctx.set_source_rgb(*rgbf("#FF3B5C"))
    ctx.fill()
    sphere(ctx, x, hy, 34, "#FFFFFF")


def draw_map(ctx, P, d, t, dur):
    lon, lat = float(d["lon"]), float(d["lat"])
    fly = min(2.6, dur * 0.55)
    k = ease_in_out(prog(t, 0.15, fly))
    R = 340 * (1500 / 340) ** (ease_in_out(prog(t, 0.15 + fly * 0.35, fly * 0.8)) * 1.0)
    cx, cy = W / 2, 810
    card3d(ctx, P, 60, 400, 960, 830)
    ctx.save()
    rounded_rect(ctx, 64, 404, 952, 822, 42)
    ctx.clip()
    ctx.set_source_rgb(*mix(P["bg1"], (0, 0, 0), 0.4))
    ctx.paint()
    for i in range(70):                                    # stars
        ctx.arc(70 + (i * 379) % 940, 410 + (i * 211) % 800, 1.5 + i % 3, 0, 6.2832)
        ctx.set_source_rgba(1, 1, 1, 0.35 + 0.3 * math.sin(t * 3 + i))
        ctx.fill()
    globe(ctx, P, cx, cy + 40, R, lon - 110 * (1 - k), lat * k + 8 * (1 - k))
    if k > 0.999:
        pin(ctx, P, cx, cy + 40, t - 0.15 - fly)
    ctx.restore()


def robot(ctx, P, x, y, s, t, talking=False, wave=False):
    """The channel's own cartoon robot: floats, blinks, looks around, talks and waves."""
    if not cfg()["video"].get("robot"):
        return
    ctx.save()
    ctx.translate(x, y + 14 * math.sin(t * 2.4) * s)
    ctx.scale(s, s)
    ctx.save()                                             # shadow
    ctx.translate(0, 235)
    ctx.scale(1, 0.18)
    ctx.arc(0, 0, 120 - 8 * math.sin(t * 2.4), 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.fill()
    ctx.rotate(0.045 * math.sin(t * 1.7))
    for side in (-1, 1):                                   # arms
        a = 0.45 + 0.1 * math.sin(t * 2.4 + side)
        if wave and side == 1:
            a = -2.0 + 0.45 * math.sin(t * 9)
        ex, ey = side * (105 + 85 * math.cos(a)), 70 + 85 * math.sin(a)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(34)
        ctx.set_source_rgb(*mix("#FFFFFF", P["accent"], 0.35))
        ctx.move_to(side * 90, 75)
        ctx.line_to(ex, ey)
        ctx.stroke()
        sphere(ctx, ex, ey, 30, P["accent"])
    ctx.save()                                             # body
    ctx.translate(0, 120)
    ctx.scale(1, 0.95)
    sphere(ctx, 0, 0, 100, "#DCE6F5")
    ctx.restore()
    sphere(ctx, 0, 118, 26, P["hi"])
    ctx.set_line_width(10)                                 # antenna
    ctx.set_source_rgb(0.75, 0.8, 0.9)
    ctx.move_to(0, -135)
    ctx.line_to(0, -178)
    ctx.stroke()
    glow(ctx, 0, -190, 55, P["hi"], 0.5 + 0.4 * math.sin(t * 6))
    sphere(ctx, 0, -190, 20, P["hi"])
    for side in (-1, 1):
        sphere(ctx, side * 142, -40, 30, P["accent"])
    g = cairo.RadialGradient(-55, -100, 10, 0, -40, 200)    # head
    g.add_color_stop_rgb(0, 1, 1, 1)
    g.add_color_stop_rgb(1, *mix("#AEBFDC", P["accent"], 0.2))
    rounded_rect(ctx, -140, -140, 280, 200, 92)
    ctx.set_source(g)
    ctx.fill()
    rounded_rect(ctx, -112, -110, 224, 140, 62)            # face screen
    ctx.set_source_rgb(0.03, 0.05, 0.12)
    ctx.fill()
    blink = 0.12 if (t % 3.1) > 2.95 else 1.0
    look = 8 * math.sin(t * 0.9)
    for side in (-1, 1):
        ctx.save()
        ctx.translate(side * 48 + look, -58)
        ctx.scale(1, blink)
        ctx.arc(0, 0, 24, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*rgbf(P["accent"]))
        ctx.fill()
        ctx.arc(side * 48 + look - 8, -66, 7 * blink, 0, 6.2832)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill()
    ctx.set_source_rgb(*rgbf(P["hi"]))
    if talking:
        ctx.save()
        ctx.translate(look, -8)
        ctx.scale(1, 0.25 + 0.75 * abs(math.sin(t * 13)))
        ctx.arc(0, 0, 22, 0, 6.2832)
        ctx.restore()
        ctx.fill()
    else:
        ctx.set_line_width(9)
        ctx.arc(look, -22, 28, 0.6, 2.54)
        ctx.stroke()
    ctx.restore()


def is_talking(seg, t):
    a = seg.get("start", 0) + t
    return any(w["s"] <= a < w["e"] for w in seg.get("words", []))
