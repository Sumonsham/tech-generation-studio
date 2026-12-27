"""Pro 3D graphics engine: perspective 3D cubes/prisms, extruded glassmorphic cards, 3D bars,
spinning globe with zoom & pin, and an expressive 3D-shaded AI Host character."""
import json
import math

import cairocffi as cairo
import numpy as np

from ..util import ASSETS, cfg
from .assets import rgbf
from .style import W, ease_in_out, ease_out, glow, prog, rounded_rect

_LAND = None

# Unit cube vertices & faces for true 3D perspective rendering
_CUBE_V = np.array([
    [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
    [-1, -1,  1], [1, -1,  1], [1, 1,  1], [-1, 1,  1],
], dtype=np.float64)
_CUBE_FACES = [
    (0, 1, 2, 3), (4, 5, 6, 7),
    (0, 1, 5, 4), (2, 3, 7, 6),
    (1, 2, 6, 5), (0, 3, 7, 4),
]


def mix(col, other, k):
    a, b = rgbf(col), (rgbf(other) if isinstance(other, str) else other)
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def cube3d(ctx, cx, cy, size, rx, ry, col, alpha=0.45):
    """True 3D perspective-projected rotating translucent cube with neon wireframe edges."""
    if alpha <= 0.01 or size <= 1:
        return
    cx_, sx_ = math.cos(rx), math.sin(rx)
    cy_, sy_ = math.cos(ry), math.sin(ry)
    Rx = np.array([[1, 0, 0], [0, cx_, -sx_], [0, sx_, cx_]])
    Ry = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]])
    v = (_CUBE_V @ Rx.T) @ Ry.T
    cam = 4.2
    scale = size * cam / (cam - v[:, 2])
    px = cx + v[:, 0] * scale
    py = cy + v[:, 1] * scale
    # painter's algorithm: sort faces back-to-front
    order = sorted(_CUBE_FACES, key=lambda f: sum(v[i, 2] for i in f))
    base_rgb = rgbf(col)
    for f in order:
        z_avg = sum(v[i, 2] for i in f) / 4.0
        shade = 0.55 + 0.45 * max(-1.0, min(1.0, z_avg))
        ctx.move_to(px[f[0]], py[f[0]])
        for idx in f[1:]:
            ctx.line_to(px[idx], py[idx])
        ctx.close_path()
        ctx.set_source_rgba(base_rgb[0] * shade, base_rgb[1] * shade, base_rgb[2] * shade, alpha * 0.24)
        ctx.fill_preserve()
        ctx.set_source_rgba(*mix(col, (1, 1, 1), 0.35), alpha * 0.85)
        ctx.set_line_width(2.0)
        ctx.stroke()


def bar3d(ctx, x, y, w, h, col, depth=26, alpha=1.0):
    """True 3D isometric-extruded glowing bar for comparison charts."""
    if h <= 2 or alpha <= 0.01:
        return
    dx, dy = depth * 0.85, -depth * 0.55
    # ground shadow
    ctx.save()
    rounded_rect(ctx, x - 12, y + h - 8, w + dx + 24, 24, 12)
    ctx.set_source_rgba(0, 0, 0, 0.35 * alpha)
    ctx.fill()
    ctx.restore()
    # right side extruded face (darker)
    ctx.move_to(x + w, y)
    ctx.line_to(x + w + dx, y + dy)
    ctx.line_to(x + w + dx, y + h + dy)
    ctx.line_to(x + w, y + h)
    ctx.close_path()
    g_side = cairo.LinearGradient(x + w, y, x + w + dx, y + h)
    g_side.add_color_stop_rgba(0, *mix(col, (0, 0, 0), 0.35), alpha)
    g_side.add_color_stop_rgba(1, *mix(col, (0, 0, 0), 0.68), alpha * 0.65)
    ctx.set_source(g_side)
    ctx.fill()
    # top 3D cap (brightest lit face)
    ctx.move_to(x, y)
    ctx.line_to(x + dx, y + dy)
    ctx.line_to(x + w + dx, y + dy)
    ctx.line_to(x + w, y)
    ctx.close_path()
    ctx.set_source_rgba(*mix(col, (1, 1, 1), 0.45), alpha)
    ctx.fill()
    # front lit face with vertical gradient
    g = cairo.LinearGradient(x, y, x, y + h)
    g.add_color_stop_rgba(0, *mix(col, (1, 1, 1), 0.12), alpha)
    g.add_color_stop_rgba(0.65, *rgbf(col), alpha * 0.92)
    g.add_color_stop_rgba(1, *mix(col, (0, 0, 0), 0.45), alpha * 0.55)
    ctx.rectangle(x, y, w, h)
    ctx.set_source(g)
    ctx.fill()
    # crisp neon edge highlights
    ctx.set_line_width(2.5)
    ctx.set_source_rgba(1, 1, 1, 0.55 * alpha)
    ctx.move_to(x, y)
    ctx.line_to(x + w, y)
    ctx.line_to(x + w + dx, y + dy)
    ctx.stroke()


def card3d(ctx, P, x, y, w, h, alpha=1.0, color=None, depth=24, r=42):
    """Pro 3D extruded glassmorphic tile: soft layered shadow, metallic depth wall, lit bevel & corner accents."""
    if alpha <= 0.005:
        return
    col = color or P["accent"]
    # layered ambient drop shadow
    for k in (3, 2, 1):
        rounded_rect(ctx, x - 7 * k + 12, y + depth + 9 * k, w + 14 * k, h, r + 6 * k)
        ctx.set_source_rgba(0, 0, 0, 0.11 * alpha)
        ctx.fill()
    # neon under-glow
    glow(ctx, x + w / 2, y + h + 10, max(w, h) * 0.42, col, 0.14 * alpha)
    # 3D extruded side/bottom metallic wall
    for i in range(depth, 0, -2):
        rounded_rect(ctx, x + i * 0.36, y + i, w, h, r)
        shade = 0.22 + 0.46 * (i / depth)
        ctx.set_source_rgba(*mix(col, P["bg1"], shade), alpha)
        ctx.fill()
    # glassmorphic front face
    g = cairo.LinearGradient(x, y, x + w * 0.45, y + h)
    g.add_color_stop_rgba(0, *mix(P["bg2"], (1, 1, 1), 0.20), 0.94 * alpha)
    g.add_color_stop_rgba(0.5, *mix(P["bg2"], P["bg1"], 0.28), 0.92 * alpha)
    g.add_color_stop_rgba(1, *mix(P["bg1"], (0, 0, 0), 0.25), 0.95 * alpha)
    rounded_rect(ctx, x, y, w, h, r)
    ctx.set_source(g)
    ctx.fill_preserve()
    # crisp glowing rim border
    ctx.set_source_rgba(*rgbf(col), 0.92 * alpha)
    ctx.set_line_width(4)
    ctx.stroke()
    # inner frosted glass bevel
    rounded_rect(ctx, x + 5, y + 5, w - 10, h - 10, max(6, r - 5))
    ctx.set_source_rgba(1, 1, 1, 0.16 * alpha)
    ctx.set_line_width(2)
    ctx.stroke()
    # top specular glass highlight
    sp = cairo.LinearGradient(x + r, y, x + w - r, y)
    sp.add_color_stop_rgba(0, 1, 1, 1, 0)
    sp.add_color_stop_rgba(0.35, 1, 1, 1, 0.52 * alpha)
    sp.add_color_stop_rgba(0.65, 1, 1, 1, 0.52 * alpha)
    sp.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(sp)
    ctx.set_line_width(3.5)
    ctx.move_to(x + r, y + 6)
    ctx.line_to(x + w - r, y + 6)
    ctx.stroke()


def sphere(ctx, x, y, r, col, alpha=1.0):
    if r <= 0.5 or alpha <= 0.005:
        return
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.05, x, y, r)
    g.add_color_stop_rgba(0, *mix(col, (1, 1, 1), 0.80), alpha)
    g.add_color_stop_rgba(0.42, *rgbf(col), alpha)
    g.add_color_stop_rgba(0.85, *mix(col, (0, 0, 0), 0.55), alpha)
    g.add_color_stop_rgba(1, *mix(col, (0, 0, 0), 0.72), alpha)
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
    """Coastlines only (no political borders) on a lit 3D sphere with atmosphere rim. lon0/lat0 in degrees."""
    lon0, lat0 = math.radians(lon0), math.radians(lat0)
    glow(ctx, cx, cy, R * 1.42, P["accent"], 0.48)
    sphere(ctx, cx, cy, R, "#1A72C6")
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
    ctx.set_source_rgba(1, 1, 1, 0.72)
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
    shade.add_color_stop_rgba(0, 1, 1, 1, 0.22)
    shade.add_color_stop_rgba(0.6, 0, 0, 0, 0)
    shade.add_color_stop_rgba(1, 0, 0, 0.12, 0.65)
    ctx.set_source(shade)
    ctx.paint()
    ctx.restore()
    # atmospheric rim ring
    ctx.arc(cx, cy, R, 0, 6.2832)
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.55)
    ctx.set_line_width(4)
    ctx.stroke()


def pin(ctx, P, x, y, t):
    """Drops onto the point, bounces, sends glowing ripples."""
    if t <= 0:
        return
    drop = 1 - ease_out(prog(t, 0, 0.4))
    bounce = math.sin(max(0, t - 0.4) * 11) * 30 * math.exp(-max(0, t - 0.4) * 4) if t > 0.4 else 0
    for k in range(3):
        u = (t * 0.85 + k / 3) % 1
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1, 0.45)
        ctx.arc(0, 0, 20 + u * 185, 0, 6.2832)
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


def robot(ctx, P, x, y, s, t, talking=False, wave=False, mood="normal", point=0):
    """Pro 3D-shaded animated AI Host ('Nova'): glossy metallic head & armor, hover thruster,
    orbiting holo-ring, articulated gesturing arms, expressive LED eyes & voice equalizer mouth."""
    if not cfg()["video"].get("robot", True):
        return
    if s <= 0.01:
        return
    bob = 13 * math.sin(t * 2.5)
    ctx.save()
    ctx.translate(x, y + bob * s)
    ctx.scale(s, s)

    # 1. Ground shadow & holographic floor ring
    ctx.save()
    ctx.translate(0, 245 - bob * 0.6)
    ctx.scale(1, 0.22)
    ctx.arc(0, 0, 128 - 9 * math.sin(t * 2.5), 0, 6.2832)
    ctx.set_source_rgba(0, 0, 0, 0.42)
    ctx.fill()
    ctx.set_line_width(8)
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.45 + 0.2 * math.sin(t * 4))
    ctx.arc(0, 0, 145, 0, 6.2832)
    ctx.stroke()
    ctx.restore()

    # 2. Orbiting holographic halo behind body
    ctx.save()
    ctx.translate(0, 115)
    ctx.rotate(-0.18 + 0.08 * math.sin(t * 1.4))
    ctx.scale(1, 0.28)
    ctx.set_line_width(7)
    ctx.set_dash([44, 24], t * 65)
    ctx.set_source_rgba(*rgbf(P["accent2"]), 0.55)
    ctx.arc(0, 0, 175, 0, 6.2832)
    ctx.stroke()
    ctx.restore()

    # 3. Animated hover thruster flame below torso
    flame_h = 56 + 18 * math.sin(t * 26)
    glow(ctx, 0, 206, 75, P["accent"], 0.48)
    fg = cairo.LinearGradient(0, 185, 0, 185 + flame_h)
    fg.add_color_stop_rgba(0, 1, 1, 1, 0.95)
    fg.add_color_stop_rgba(0.4, *rgbf(P["accent"]), 0.85)
    fg.add_color_stop_rgba(1, *rgbf(P["accent2"]), 0.0)
    ctx.move_to(-26, 185)
    ctx.curve_to(-18, 185 + flame_h * 0.7, -4, 185 + flame_h, 0, 185 + flame_h)
    ctx.curve_to(4, 185 + flame_h, 18, 185 + flame_h * 0.7, 26, 185)
    ctx.close_path()
    ctx.set_source(fg)
    ctx.fill()

    # subtle body lean
    lean = 0.045 * math.sin(t * 1.7) + (0.06 * point)
    ctx.rotate(lean)

    # 4. Articulated 3D arms (shoulder -> elbow -> glowing hand)
    for side in (-1, 1):
        base_ang = 0.55 + 0.12 * math.sin(t * 2.5 + side)
        if talking:
            base_ang += 0.22 * math.sin(t * 6.5 + side * 1.7)
        if wave and side == 1:
            base_ang = -1.95 + 0.45 * math.sin(t * 9.5)
        elif point != 0 and side == (1 if point > 0 else -1):
            base_ang = -0.35 + 0.08 * math.sin(t * 4.5)
        sx_, sy_ = side * 98, 72
        ex = sx_ + side * (56 * math.cos(base_ang))
        ey = sy_ + 56 * math.sin(base_ang)
        hx = ex + side * (52 * math.cos(base_ang - 0.35))
        hy = ey + 52 * math.sin(base_ang - 0.35)
        # shoulder orb
        sphere(ctx, sx_, sy_, 24, P["accent"])
        # upper + lower arm with glossy stroke
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_width(30)
        ctx.set_source_rgb(*mix("#DCE8F8", P["bg2"], 0.22))
        ctx.move_to(sx_, sy_)
        ctx.line_to(ex, ey)
        ctx.line_to(hx, hy)
        ctx.stroke()
        ctx.set_line_width(10)
        ctx.set_source_rgba(1, 1, 1, 0.55)
        ctx.move_to(sx_, sy_ - 4)
        ctx.line_to(ex, ey - 4)
        ctx.stroke()
        # glowing hand orb
        glow(ctx, hx, hy, 42, P["accent"], 0.35)
        sphere(ctx, hx, hy, 25, P["accent"])

    # 5. Sleek 3D metallic torso with glowing energy core
    ctx.save()
    ctx.translate(0, 118)
    ctx.scale(1.0, 0.94)
    sphere(ctx, 0, 0, 96, "#DCE7F7")
    # chest armor collar
    rounded_rect(ctx, -64, -46, 128, 74, 34)
    cg = cairo.LinearGradient(-64, -46, 64, 28)
    cg.add_color_stop_rgb(0, *mix("#1B2640", P["bg2"], 0.45))
    cg.add_color_stop_rgb(1, *mix("#0B1020", P["bg1"], 0.5))
    ctx.set_source(cg)
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.75)
    ctx.set_line_width(4)
    ctx.stroke()
    # pulsing arc-reactor style chest core
    pulse = 0.75 + 0.25 * math.sin(t * 5.2)
    glow(ctx, 0, -9, 44 * pulse, P["hi"], 0.65)
    sphere(ctx, 0, -9, 20, P["hi"])
    ctx.restore()

    # 6. Dual futuristic headset / ear pods + glowing antenna
    ctx.set_line_width(9)
    ctx.set_source_rgb(0.75, 0.84, 0.96)
    ctx.move_to(0, -138)
    ctx.line_to(0, -184)
    ctx.stroke()
    glow(ctx, 0, -196, 60, P["hi"], 0.55 + 0.35 * math.sin(t * 6.5))
    sphere(ctx, 0, -196, 19, P["hi"])

    for side in (-1, 1):
        rounded_rect(ctx, side * 136 - 22, -88, 44, 92, 22)
        ctx.set_source_rgb(*mix("#CBD9EE", P["accent"], 0.25))
        ctx.fill()
        glow(ctx, side * 150, -42, 34, P["accent"], 0.45)
        sphere(ctx, side * 148, -42, 16, P["accent"])

    # 7. Glossy 3D helmet head with rim highlight
    g = cairo.RadialGradient(-60, -110, 14, 0, -40, 210)
    g.add_color_stop_rgb(0, 1, 1, 1)
    g.add_color_stop_rgb(0.55, *mix("#D8E5F8", P["accent"], 0.12))
    g.add_color_stop_rgb(1, *mix("#8BA1C4", P["bg2"], 0.38))
    rounded_rect(ctx, -142, -144, 284, 204, 94)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.65)
    ctx.set_line_width(4.5)
    ctx.stroke()

    # Dark curved OLED face visor + glass reflection
    rounded_rect(ctx, -116, -114, 232, 144, 62)
    vg = cairo.LinearGradient(0, -114, 0, 30)
    vg.add_color_stop_rgb(0, 0.04, 0.07, 0.16)
    vg.add_color_stop_rgb(1, 0.01, 0.02, 0.07)
    ctx.set_source(vg)
    ctx.fill()
    # visor top glass reflection arc
    ctx.save()
    rounded_rect(ctx, -104, -104, 208, 46, 23)
    rg = cairo.LinearGradient(0, -104, 0, -58)
    rg.add_color_stop_rgba(0, 1, 1, 1, 0.22)
    rg.add_color_stop_rgba(1, 1, 1, 1, 0.0)
    ctx.set_source(rg)
    ctx.fill()
    ctx.restore()

    # 8. Expressive LED eyes (blink, gaze, and mood expressions)
    blink = 0.10 if (t % 3.2) > 3.04 else 1.0
    look = 9 * math.sin(t * 1.1) + (12 * point)
    for side in (-1, 1):
        ex = side * 48 + look
        ey = -58
        glow(ctx, ex, ey, 42, P["accent"], 0.42)
        if mood == "happy" and blink > 0.5:
            # happy arched ^ ^ eyes
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_width(11)
            ctx.set_source_rgb(*rgbf(P["accent"]))
            ctx.arc(ex, ey + 10, 22, math.pi * 1.15, math.pi * 1.85)
            ctx.stroke()
        else:
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(1.0, blink * (1.12 if mood == "excited" else 1.0))
            ctx.arc(0, 0, 24, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*rgbf(P["accent"]))
            ctx.fill()
            # inner bright pupil & specular dot
            ctx.arc(ex - 7, ey - 8, 7 * blink, 0, 6.2832)
            ctx.set_source_rgb(1, 1, 1)
            ctx.fill()
            if mood == "thinking" and side == 1:
                # curious raised eyebrow
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.set_line_width(6)
                ctx.set_source_rgb(*rgbf(P["hi"]))
                ctx.move_to(ex - 22, ey - 32)
                ctx.line_to(ex + 22, ey - 38)
                ctx.stroke()

    # 9. Voice-synced 5-bar LED equalizer mouth when talking, friendly smile when silent
    if talking:
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for bi in range(-2, 3):
            bx = look + bi * 14
            amp = 6 + 18 * abs(math.sin(t * 15 + bi * 1.3)) * (1.0 - 0.18 * abs(bi))
            ctx.set_line_width(7)
            ctx.set_source_rgb(*rgbf(P["hi"]))
            ctx.move_to(bx, -10 - amp)
            ctx.line_to(bx, -10 + amp)
            ctx.stroke()
    else:
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(8)
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.arc(look, -22, 26, 0.55, 2.59)
        ctx.stroke()

    ctx.restore()


def is_talking(seg, t):
    a = seg.get("start", 0) + t
    return any(w["s"] <= a < w["e"] for w in seg.get("words", []))
