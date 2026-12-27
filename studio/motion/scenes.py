"""Pro motion-graphics scene templates with 3D extruded charts, spring physics,
masked kinetic typography, and the expressive 3D AI host character."""
import math
import re

import cairocffi as cairo

from .assets import icon_surf, paint, rgbf, text_surf
from .three import bar3d, card3d, draw_map, is_talking, robot
from .style import W, ease_back, ease_out, ease_spring, glow, prog, rounded_rect

CX = W / 2


def _icon_badge(ctx, look, name, x, y, size, t, appear):
    P = look.P
    s = ease_spring(appear)
    if s <= 0.01:
        return
    glow(ctx, x, y, size * 1.35, P["accent"], 0.38 * appear)
    # outer counter-rotating ring
    ctx.save()
    ctx.set_line_width(3)
    ctx.set_dash([10, 14])
    ctx.set_source_rgba(*rgbf(P["accent2"]), 0.55 * appear)
    ctx.arc(x, y, size * 0.84 * s, -t * 0.7, -t * 0.7 + 2 * math.pi)
    ctx.stroke()
    ctx.restore()
    # inner rotating dashed ring
    ctx.save()
    ctx.set_line_width(5)
    ctx.set_dash([20, 16])
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.85 * appear)
    ctx.arc(x, y, size * 0.70 * s, t * 1.0, t * 1.0 + 2 * math.pi)
    ctx.stroke()
    ctx.restore()
    # dual orbiting energy dots
    for k in range(2):
        a = t * 2.4 + k * math.pi
        r = size * 0.70 * s
        ctx.set_source_rgba(*rgbf(P["hi"] if k == 0 else P["accent2"]), appear)
        ctx.arc(x + r * math.cos(a), y + r * math.sin(a), 9, 0, 6.2832)
        ctx.fill()
    ic = icon_surf(name, int(size))
    paint(ctx, ic, x, y + 9 * math.sin(t * 2.2), scale=0.86 * s, alpha=min(1.0, appear * 1.4))


def _pill(ctx, look, text, y, t0, t, color=None, txt_color=None, size=46):
    P = look.P
    p = ease_spring(prog(t, t0, 0.5))
    if p <= 0.01:
        return
    s = text_surf(text, "bold", size, txt_color or P["ink"], max_w=860, max_lines=1, shadow=False)
    w, h = s.w + 38, s.h - 4
    col = color or P["accent"]
    glow(ctx, CX, y, w * 0.52, col, 0.28 * min(1.0, p))
    ctx.save()
    ctx.translate(CX, y)
    ctx.scale(p, p)
    rounded_rect(ctx, -w / 2, -h / 2, w, h, h / 2)
    ctx.set_source_rgb(*rgbf(col))
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.set_line_width(3)
    ctx.stroke()
    ctx.restore()
    paint(ctx, s, CX, y + 2, scale=p)


def _title(ctx, look, text, y, t, t0=0.0, size=66):
    p = ease_out(prog(t, t0, 0.48))
    s = text_surf(text, "black", size, "#FFFFFF", max_w=920, max_lines=2, hl=look.P["hi"])
    # Masked slide-up kinetic typography reveal
    ctx.save()
    ctx.rectangle(0, y - s.h / 2 - 12, W, s.h + 24)
    ctx.clip()
    paint(ctx, s, CX, y + (1 - p) * (s.h * 0.75), alpha=p)
    ctx.restore()
    # Glowing accent underline that sweeps in
    P = look.P
    wl = 250 * ease_spring(prog(t, t0 + 0.18, 0.5))
    if wl > 2:
        glow(ctx, CX, y + s.h / 2 - 4, wl * 0.55, P["accent"], 0.30)
        ctx.set_source_rgb(*rgbf(P["accent"]))
        rounded_rect(ctx, CX - wl / 2, y + s.h / 2 - 8, wl, 9, 4.5)
        ctx.fill()


def _card(ctx, look, x, y, w, h, alpha=1.0, border=True):
    """Pro 3D glassmorphic tile."""
    card3d(ctx, look.P, x, y, w, h, alpha=alpha, color=look.P["accent"] if border else look.P["accent2"])


def shine(ctx, x, y, w, h, r, t, t0, dur=0.75):
    """A glossy light sweep across a shape (once, at t0)."""
    p = (t - t0) / dur
    if not 0 < p < 1:
        return
    ctx.save()
    rounded_rect(ctx, x, y, w, h, r)
    ctx.clip()
    cx = x - 220 + (w + 440) * p
    g = cairo.LinearGradient(cx - 130, y, cx + 130, y + h * 0.35)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.28)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(g)
    ctx.paint()
    ctx.restore()


def hud(ctx, look, t, index, total, label):
    """Futuristic holographic HUD around the stage."""
    P = look.P
    p = ease_out(prog(t, 0.0, 0.45))
    L = 74 * p
    x0, y0, x1, y1 = 46, 232, W - 46, 1320
    ctx.set_line_width(4)
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.80)
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        ctx.move_to(cx + dx * L, cy); ctx.line_to(cx, cy); ctx.line_to(cx, cy + dy * L)
    ctx.stroke()
    if label:
        s = text_surf(label, "latin", 24, P["accent2"], max_w=500, max_lines=1, shadow=False, align="left")
        paint(ctx, s, x0 + 28 + s.w / 2, y0 + 6, alpha=0.92 * p)
    cnt = text_surf(f"{index:02d} / {total:02d}", "latin", 24, "#FFFFFF", max_w=300, max_lines=1, shadow=False)
    paint(ctx, cnt, x1 - 26 - cnt.w / 2 + 24, y0 + 6, alpha=0.6 * p)
    sy = y0 + ((t * 135) % (y1 - y0))
    g = cairo.LinearGradient(x0, 0, x1, 0)
    g.add_color_stop_rgba(0, *rgbf(P["accent"]), 0)
    g.add_color_stop_rgba(0.5, *rgbf(P["accent"]), 0.13)
    g.add_color_stop_rgba(1, *rgbf(P["accent"]), 0)
    ctx.set_source(g)
    ctx.rectangle(x0, sy, x1 - x0, 2.5)
    ctx.fill()


def watermark(ctx, look, text, t):
    """Huge hollow number behind the scene, drifting slowly (depth)."""
    s = text_surf(text, "num", 560, look.P["accent"], max_w=1400, max_lines=1, shadow=False, fit=False,
                  outline_only=True, stroke=3)
    paint(ctx, s, W / 2 + 160 - t * 14, 900 + t * 6, alpha=0.075)


# ---------------------------------------------------------------------------- scenes
def draw_hook(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    tt = t + 0.55          # frame 0 already shows the whole headline (cover frame + 1st-second retention)
    _pill(ctx, look, d.get("kicker") or "क्या आप जानते हैं?", 360, -1, tt)
    robot(ctx, P, CX - 105, 645, 1.12 * ease_spring(prog(tt, 0.0, 0.6)), t,
          talking=is_talking(seg, t), wave=t < 1.8, mood="excited")
    _icon_badge(ctx, look, d.get("icon", "light-bulb"), 825, 585, 195, t, ease_out(prog(tt, 0.12, 0.5)))
    lines = (d.get("lines") or [ep.get("title", "")])[:3]
    y = 890
    for i, line in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        s = text_surf(line, "black", 104, P["ink"] if last else "#FFFFFF", max_w=920, max_lines=2,
                      shadow=not last)
        p = ease_out(prog(tt, 0.08 + i * 0.12, 0.42))
        pulse = 1 + 0.014 * math.sin(t * 3.2 + i)
        cy = y + s.h / 2 + (1 - p) * 65
        if last:
            bw = (s.w - 8) * ease_spring(prog(tt, 0.30, 0.45))
            ctx.save()
            ctx.translate(CX, cy)
            ctx.rotate(-0.025)
            rounded_rect(ctx, -(s.w - 8) / 2, -s.h / 2 + 22, max(0, bw), s.h - 34, 18)
            ctx.set_source_rgb(*rgbf(P["hi"]))
            ctx.fill()
            ctx.restore()
            shine(ctx, CX - s.w / 2, cy - s.h / 2 + 22, s.w, s.h - 34, 18, t, 0.6)
        paint(ctx, s, CX, cy, scale=pulse, alpha=p)
        y += s.h - 14


def _fmt_count(value, frac):
    if float(value).is_integer() and 1000 <= value <= 2100:     # a year counts up from 40 years earlier
        return str(int(round(value - 40 * (1 - frac))))
    v = value * frac
    if float(value).is_integer():
        n = int(round(v))
        if 1000 <= value <= 2100:          # a year: no separators
            return str(n)
        return f"{n:,}"
    dec = len(str(value).split(".")[1]) if "." in str(value) else 1
    return f"{v:,.{min(dec, 2)}f}"


def parse_number(s):
    m = re.search(r"-?\d[\d,]*(\.\d+)?", str(s))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def draw_stat(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    cy = 810
    R = 295
    appear = ease_out(prog(t, 0, 0.45))
    _icon_badge(ctx, look, d.get("icon", "bar-chart"), CX, 405, 148, t, appear)
    glow(ctx, CX, cy, R * 1.4, P["accent"], 0.25 * appear)

    # 3D tilted outer holographic orbit ring around gauge
    ctx.save()
    ctx.translate(CX, cy)
    ctx.rotate(-0.22 + 0.08 * math.sin(t))
    ctx.scale(1.0, 0.34)
    ctx.set_line_width(4)
    ctx.set_source_rgba(*rgbf(P["accent2"]), 0.35 * appear)
    ctx.arc(0, 0, R + 75, 0, 6.2832)
    ctx.stroke()
    ctx.restore()

    # gauge track
    ctx.set_line_width(32)
    ctx.set_source_rgba(1, 1, 1, 0.08 * appear)
    ctx.arc(CX, cy, R, 0, 6.2832)
    ctx.stroke()

    sweep = ease_out(prog(t, 0.12, 1.25)) * 0.84
    if sweep > 0:
        ctx.set_line_cap(1)
        # outer glow pass
        ctx.set_line_width(44)
        ctx.set_source_rgba(*rgbf(P["accent"]), 0.22)
        ctx.arc(CX, cy, R, -math.pi / 2, -math.pi / 2 + sweep * 2 * math.pi)
        ctx.stroke()
        # crisp core arc
        ctx.set_line_width(28)
        ctx.set_source_rgb(*rgbf(P["accent"]))
        ctx.arc(CX, cy, R, -math.pi / 2, -math.pi / 2 + sweep * 2 * math.pi)
        ctx.stroke()
        a = -math.pi / 2 + sweep * 2 * math.pi
        hx, hy = CX + R * math.cos(a), cy + R * math.sin(a)
        glow(ctx, hx, hy, 54, P["hi"], 0.75)
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.arc(hx, hy, 18, 0, 6.2832)
        ctx.fill()
        ctx.set_line_cap(0)

    # rotating tick marks
    ctx.set_line_width(4)
    for k in range(48):
        an = k / 48 * 2 * math.pi + t * 0.18
        r1, r2 = R - 52, R - (66 if k % 4 == 0 else 58)
        ctx.set_source_rgba(*rgbf(P["accent2"]), 0.38 * appear)
        ctx.move_to(CX + r1 * math.cos(an), cy + r1 * math.sin(an))
        ctx.line_to(CX + r2 * math.cos(an), cy + r2 * math.sin(an))
        ctx.stroke()

    raw = str(d.get("value", ""))
    num = parse_number(raw)
    frac = ease_out(prog(t, 0.12, 1.25))
    if num is not None and re.fullmatch(r"\s*-?[\d,]+(\.\d+)?\s*", raw):
        shown = _fmt_count(num, frac)
    else:
        shown = raw
    pop_s = 1.0 + 0.06 * max(0.0, 1.0 - abs(t - 1.38) / 0.18) if t > 1.2 else 1.0
    s = text_surf(f"{d.get('prefix', '')}{shown}", "num", 150, "#FFFFFF", max_w=470, max_lines=1, shadow=True)
    paint(ctx, s, CX, cy - 20, scale=(0.88 + 0.12 * appear) * pop_s, alpha=appear)
    shine(ctx, CX - 260, cy - 130, 520, 220, 40, t, 1.45)
    if d.get("suffix"):
        su = text_surf(d["suffix"], "black", 60, P["hi"], max_w=430, max_lines=1)
        paint(ctx, su, CX, cy + 95, alpha=ease_out(prog(t, 0.55, 0.4)))
    if d.get("label"):
        lb = text_surf(d["label"], "bold", 64, "#FFFFFF", max_w=860, max_lines=3, hl=P["hi"])
        p = ease_out(prog(t, 0.42, 0.45))
        paint(ctx, lb, CX, cy + R + 55 + lb.h / 2 + (1 - p) * 40, alpha=p)

    # Mini animated 3D host commenting from the top-right corner
    robot(ctx, P, 915, 430, 0.48 * ease_spring(prog(t, 0.15, 0.55)), t,
          talking=is_talking(seg, t), mood="excited", point=-1)


def draw_fact(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _pill(ctx, look, f"तथ्य #{d.get('index', 1)}", 365, 0.0, t, color=P["accent2"])
    s = text_surf(d.get("text", ""), "bold", 74, "#FFFFFF", max_w=790, max_lines=6, spacing=1.18, hl=P["hi"])
    ch = max(420, s.h + 200)
    y0 = 845 - ch / 2 + 30
    p = ease_spring(prog(t, 0.04, 0.58))
    dy = (1 - min(1.0, p)) * 95
    _card(ctx, look, 80, y0 + dy, 920, ch, alpha=min(1.0, p))
    shine(ctx, 80, y0 + dy, 920, ch, 42, t, 0.85)
    # glowing left accent bar
    bh = (ch - 120) * ease_out(prog(t, 0.25, 0.55))
    ctx.set_source_rgb(*rgbf(P["accent"]))
    rounded_rect(ctx, 82, y0 + dy + 60, 10, bh, 5)
    ctx.fill()
    _icon_badge(ctx, look, d.get("icon", "light-bulb"), CX, y0 + dy, 168, t, ease_out(prog(t, 0.18, 0.45)))
    q = ease_out(prog(t, 0.30, 0.48))
    paint(ctx, s, CX, y0 + dy + 110 + s.h / 2 + (1 - q) * 32, alpha=q)
    # Animated 3D mini host pointing at the fact card
    robot(ctx, P, 915, 1185, 0.50 * ease_spring(prog(t, 0.2, 0.55)), t,
          talking=is_talking(seg, t), mood="normal", point=-1)


def draw_compare(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _title(ctx, look, d.get("title", ""), 410, t)
    a, b = d.get("a", {}), d.get("b", {})
    va, vb = parse_number(a.get("value")) or 1, parse_number(b.get("value")) or 1
    mx = max(abs(va), abs(vb), 1e-9)
    base, maxh = 1170, 505
    grow = ease_out(prog(t, 0.25, 1.15))

    # 3D platform base line
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.35)
    rounded_rect(ctx, 130, base, 820, 8, 4)
    ctx.fill()

    for i, (it, v, col) in enumerate(((a, va, P["accent"]), (b, vb, P["accent2"]))):
        x = 320 if i == 0 else 740
        h = maxh * max(0.12, abs(v) / mx) * grow
        bar3d(ctx, x - 110, base - h, 210, h, col, depth=30, alpha=min(1.0, grow * 1.4))
        glow(ctx, x, base - h, 130, col, 0.32 * grow)
        shine(ctx, x - 110, base - h, 210, h, 8, t, 1.45 + i * 0.25)
        raw = str(it.get("value", ""))
        if it.get("display"):
            shown = it["display"]
        else:
            shown = _fmt_count(v, grow) if re.fullmatch(r"\s*-?[\d,]+(\.\d+)?\s*", raw) else raw
        vs = text_surf(shown + (f" {d['unit']}" if d.get("unit") else ""), "num", 62, "#FFFFFF", max_w=380, max_lines=1)
        paint(ctx, vs, x + 10, base - h - 62, alpha=grow)
        ls = text_surf(it.get("label", ""), "bold", 52, "#FFFFFF", max_w=400, max_lines=2)
        paint(ctx, ls, x, base + 34 + ls.h / 2, alpha=ease_out(prog(t, 0.18, 0.4)))

    vp = ease_spring(prog(t, 0.85, 0.45))
    if vp > 0.01:
        vy = base - maxh * 0.55
        glow(ctx, CX, vy, 110 * vp, P["hi"], 0.45)
        ctx.save()
        ctx.set_line_width(4)
        ctx.set_dash([14, 12], t * 40)
        ctx.set_source_rgba(*rgbf(P["hi"]), 0.85)
        ctx.arc(CX, vy, 74 * vp, 0, 6.2832)
        ctx.stroke()
        ctx.restore()
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.arc(CX, vy, 58 * vp, 0, 6.2832)
        ctx.fill()
        paint(ctx, text_surf("VS", "num", 48, P["ink"], max_w=200, max_lines=1, shadow=False), CX, vy + 4, scale=vp)


def draw_timeline(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _title(ctx, look, d.get("title", ""), 405, t)
    pts = d.get("points", [])[:4]
    n = max(1, len(pts))
    x0, y0 = 200, 585
    step = min(225, 730 / max(1, n - 1)) if n > 1 else 0
    per = max(0.45, (seg["end"] - seg["start"] - 0.9) / n)
    line_p = ease_out(prog(t, 0.18, per * n))
    ctx.set_line_width(9)
    ctx.set_source_rgba(1, 1, 1, 0.14)
    ctx.move_to(x0, y0); ctx.line_to(x0, y0 + step * (n - 1)); ctx.stroke()
    ctx.set_source_rgb(*rgbf(P["accent"]))
    ctx.move_to(x0, y0); ctx.line_to(x0, y0 + step * (n - 1) * line_p); ctx.stroke()
    for i, pt in enumerate(pts):
        y = y0 + i * step
        p = ease_spring(prog(t, 0.18 + i * per, 0.48))
        if p <= 0.01:
            continue
        glow(ctx, x0, y, 76, P["accent"], 0.55 * min(1, p))
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.arc(x0, y, 22 * min(1.2, p), 0, 6.2832)
        ctx.fill()
        # sleek 3D mini card for each timeline node
        dx = (1 - min(1.0, p)) * 140
        card3d(ctx, P, x0 + 48 + dx, y - 62, 740, 128, alpha=min(1.0, p), color=P["accent"] if i % 2 == 0 else P["accent2"], depth=14, r=28)
        ys = text_surf(str(pt.get("year", "")), "num", 58, P["hi"], max_w=640, max_lines=1, align="left")
        paint(ctx, ys, x0 + 78 + dx + ys.w / 2, y - 24, alpha=min(1, p))
        ls = text_surf(pt.get("label", ""), "semi", 44, "#FFFFFF", max_w=680, max_lines=2, align="left", hl=P["accent"])
        paint(ctx, ls, x0 + 78 + dx + ls.w / 2, y + 26, alpha=min(1, p))


def draw_list(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _title(ctx, look, d.get("title", ""), 405, t)
    items = d.get("items", [])[:4]
    n = max(1, len(items))
    per = max(0.45, (seg["end"] - seg["start"] - 0.9) / n)
    top, bottom, gap = 550, 1285, 26
    rh = min(186, (bottom - top - gap * (n - 1)) / n)
    y = top + max(0, (bottom - top - (rh * n + gap * (n - 1))) / 2 - 36)
    for i, it in enumerate(items):
        s = text_surf(it, "bold", 54, "#FFFFFF", max_w=680, max_lines=2, align="left", hl=P["hi"], spacing=1.02)
        sc = min(1.0, (rh - 16) / max(1, (s.h - 48)))
        p = ease_spring(prog(t, 0.25 + i * per, 0.5))
        if p > 0.01:
            dx = (1 - min(1.0, p)) * 320
            _card(ctx, look, 90 + dx, y, 900, rh, alpha=min(1.0, p), border=(i % 2 == 0))
            shine(ctx, 90 + dx, y, 900, rh, 42, t, 0.5 + i * per)
            pb = ease_spring(prog(t, 0.25 + i * per, 0.5))
            col = P["accent"] if i % 2 == 0 else P["accent2"]
            glow(ctx, 175 + dx, y + rh / 2, 94, col, 0.4 * min(1.0, p))
            ctx.set_source_rgb(*rgbf(col))
            ctx.arc(175 + dx, y + rh / 2, 48 * min(1.15, pb), 0, 6.2832)
            ctx.fill()
            paint(ctx, text_surf(str(i + 1), "num", 52, P["ink"], max_w=100, max_lines=1, shadow=False),
                  175 + dx, y + rh / 2 + 4, scale=min(1.15, pb))
            paint(ctx, s, 250 + s.w * sc / 2 - 24 * sc + dx, y + rh / 2, scale=sc, alpha=min(1.0, p))
        y += rh + gap


def draw_outro(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    q = d.get("question", "")
    if q:
        s = text_surf(q, "bold", 64, "#FFFFFF", max_w=820, max_lines=4)
        p = ease_spring(prog(t, 0.0, 0.55))
        ch = s.h + 120
        dy = (1 - min(1.0, p)) * 65
        _card(ctx, look, 80, 290 + dy, 920, ch, alpha=min(1.0, p))
        paint(ctx, icon_surf("thinking-face", 120), CX, 290 + dy, scale=ease_spring(prog(t, 0.18, 0.45)))
        paint(ctx, s, CX, 290 + 70 + s.h / 2 + dy, alpha=min(1.0, p))
    ly = 885
    robot(ctx, P, CX, ly, 0.96 * ease_spring(prog(t, 0.3, 0.6)), t,
          talking=is_talking(seg, t), wave=True, mood="happy")
    name = text_surf(ep.get("page_name", "Tech Generation"), "latin", 66, "#FFFFFF", max_w=900, max_lines=1)
    paint(ctx, name, CX, ly + 255, alpha=ease_out(prog(t, 0.75, 0.45)))
    _pill(ctx, look, d.get("cta", "ऐसे ही तथ्यों के लिए फ़ॉलो करें"), ly + 345, 0.95, t, color=P["hi"], size=46)


DRAW = {
    "hook": draw_hook, "stat": draw_stat, "fact": draw_fact, "compare": draw_compare,
    "timeline": draw_timeline, "list": draw_list, "outro": draw_outro,
}


def draw_reveal(ctx, look, seg, t, ep):
    """'Guess first': 3D perspective flip card with pulsing '?', countdown ring, answer pop & 3D confetti."""
    d = seg["data"]
    P = look.P
    dur = seg["end"] - seg["start"]
    flip_at = max(1.6, dur * 0.42)
    for w in seg.get("words", []):
        if "?" in w["w"]:
            flip_at = max(1.2, min(dur - 1.2, w["e"] - seg["start"] + 0.35))
            break
    _pill(ctx, look, "सोचिए...", 370, 0.0, t, color=P["accent2"])
    cy = 795
    if t < flip_at + 0.25:
        k = 1.0 - ease_in_out_local(prog(t, flip_at - 0.05, 0.3))
        p = ease_spring(prog(t, 0.04, 0.52))
        qs = text_surf(d.get("question", ""), "bold", 72, "#FFFFFF", max_w=780, max_lines=4, hl=P["hi"])
        ch = max(460, qs.h + 220)
        dy = (1 - min(1.0, p)) * 80
        ctx.save()
        ctx.translate(CX, cy)
        # 3D perspective skew during card flip
        m = cairo.Matrix(max(0.001, k), (1 - k) * 0.18, 0, 1, 0, 0)
        ctx.transform(m)
        ctx.translate(-CX, -cy)
        _card(ctx, look, 90, cy - ch / 2 + dy, 900, ch, alpha=min(1.0, p))
        qm = text_surf("?", "num", 150, P["hi"], max_w=200, max_lines=1)
        paint(ctx, qm, CX, cy - ch / 2 + 95 + dy, scale=1 + 0.09 * math.sin(t * 6.5), alpha=min(1.0, p))
        paint(ctx, qs, CX, cy + 50 + dy, alpha=min(1.0, p))
        ctx.restore()
        if t < flip_at - 0.05:
            frac = prog(t, 0.35, flip_at - 0.40)
            ctx.set_line_width(10)
            ctx.set_source_rgba(*rgbf(P["accent"]), 0.92)
            ctx.arc(CX, cy + ch / 2 + 88, 44, -math.pi / 2, -math.pi / 2 + 2 * math.pi * (1 - frac))
            ctx.stroke()
        robot(ctx, P, 915, 1180, 0.50 * min(1.0, p), t, talking=is_talking(seg, t), mood="thinking", point=-1)

    if t >= flip_at + 0.1:
        tt = t - flip_at - 0.1
        k = ease_spring(prog(tt, 0, 0.42))
        an = text_surf(d.get("answer", ""), "black", 90, P["ink"], max_w=780, max_lines=3, shadow=False)
        ch = max(380, an.h + 200)
        # expanding shockwave ring on reveal
        if tt < 0.75:
            u = tt / 0.75
            ctx.set_line_width(10 * (1 - u))
            ctx.set_source_rgba(*rgbf(P["hi"]), 0.75 * (1 - u))
            ctx.arc(CX, cy, 120 + 540 * ease_out(u), 0, 6.2832)
            ctx.stroke()
        ctx.save()
        ctx.translate(CX, cy)
        m = cairo.Matrix(max(0.001, min(1.05, k)), -(1 - min(1.0, k)) * 0.18, 0, 1, 0, 0)
        ctx.transform(m)
        ctx.translate(-CX, -cy)
        # 3D extruded yellow answer card
        for i in range(18, 0, -2):
            rounded_rect(ctx, 90 + i * 0.35, cy - ch / 2 + i, 900, ch, 40)
            ctx.set_source_rgba(*rgbf(P["accent"]), 0.75)
            ctx.fill()
        rounded_rect(ctx, 90, cy - ch / 2, 900, ch, 40)
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.fill()
        paint(ctx, icon_surf(d.get("icon", "check-mark-button"), 130), CX, cy - ch / 2 + 20, scale=min(1.15, k))
        paint(ctx, an, CX, cy + 40)
        ctx.restore()
        shine(ctx, 90, cy - ch / 2, 900, ch, 40, tt, 0.35)
        robot(ctx, P, 915, 1180, 0.54 * min(1.1, k), t, talking=is_talking(seg, t), wave=True, mood="happy")
        # 3D tumbling confetti burst
        if tt < 1.5:
            import random as _r
            rr = _r.Random(7)
            for i in range(44):
                a = rr.uniform(0, 2 * math.pi)
                sp = rr.uniform(320, 960)
                x = CX + math.cos(a) * sp * tt
                y = cy + math.sin(a) * sp * tt + 620 * tt * tt
                col = (P["accent"], P["accent2"], P["hi"], "#FFFFFF")[i % 4]
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(tt * (6 + i % 7))
                ctx.scale(1.0, 0.3 + 0.7 * abs(math.cos(tt * 9 + i)))
                ctx.set_source_rgba(*rgbf(col), max(0, 1 - tt / 1.5))
                ctx.rectangle(-8, -5, 16, 10)
                ctx.fill()
                ctx.restore()


def ease_in_out_local(p):
    p = min(1.0, max(0.0, p))
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


DRAW["reveal"] = draw_reveal


def draw_myth(ctx, look, seg, t, ep):
    """Myth card gets laser-slashed with glowing sparks, then the 3D fact card slides in."""
    d, P = seg["data"], look.P
    cut = max(1.1, (seg["end"] - seg["start"]) * 0.42)
    for top, label, text, col, t0 in ((360, "मिथक", d.get("myth", ""), "#FF4D4D", 0.0),
                                      (830, "सच", d.get("fact", ""), P["hi"], cut)):
        p = ease_spring(prog(t, t0, 0.5))
        if p <= 0.01:
            continue
        x = 90 + (1 - min(1.0, p)) * 520
        _card(ctx, look, x, top, 900, 395, alpha=min(1.0, p))
        _pill(ctx, look, label, top, t0, t, color=col)
        s = text_surf(text, "black", 66, "#FFFFFF", max_w=800, max_lines=3, hl=P["hi"])
        paint(ctx, s, x + 450, top + 215, scale=min(1.0, 295 / max(1, s.h)), alpha=min(1.0, p))
    k = ease_out(prog(t, cut - 0.35, 0.28))
    if k > 0:
        x1, y1 = 160, 690
        x2, y2 = 160 + 760 * k, 690 - 220 * k
        # glowing laser outer + white hot core
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgba(1.0, 0.2, 0.25, 0.45)
        ctx.set_line_width(36)
        ctx.move_to(x1, y1); ctx.line_to(x2, y2); ctx.stroke()
        ctx.set_source_rgb(*rgbf("#FF3B5C"))
        ctx.set_line_width(18)
        ctx.move_to(x1, y1); ctx.line_to(x2, y2); ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 0.85)
        ctx.set_line_width(6)
        ctx.move_to(x1, y1); ctx.line_to(x2, y2); ctx.stroke()
        if k < 0.99:
            glow(ctx, x2, y2, 60, "#FF4D4D", 0.85)
    robot(ctx, P, 915, 1185, 0.48 * ease_spring(prog(t, 0.15, 0.5)), t,
          talking=is_talking(seg, t), mood="thinking" if t < cut else "happy", point=-1)


DRAW["myth"] = draw_myth


def draw_map_scene(ctx, look, seg, t, ep):
    d, P = seg["data"], look.P
    dur = seg["end"] - seg["start"]
    _title(ctx, look, d.get("place", ""), 320, t, size=72)
    draw_map(ctx, P, d, t, dur)
    lp = ease_spring(prog(t, min(3.0, dur * 0.65), 0.5))
    if lp > 0.01 and d.get("label"):
        s = text_surf(d["label"], "bold", 48, "#FFFFFF", max_w=640, max_lines=2, hl=P["hi"])
        card3d(ctx, P, 90, 1080, 700, 190, alpha=min(1, lp), color=P["hi"])
        paint(ctx, s, 440, 1175, scale=min(1.08, lp))
    robot(ctx, P, 915, 1150, 0.56, t, talking=is_talking(seg, t), mood="excited", point=-1)


DRAW["map"] = draw_map_scene
