"""The scene templates. Each draws one segment of the video at local time t (seconds)."""
import math
import re

import cairocffi as cairo

from .assets import icon_surf, paint, rgbf, text_surf
from .style import W, ease_back, ease_out, glow, prog, rounded_rect

CX = W / 2


def _icon_badge(ctx, look, name, x, y, size, t, appear):
    P = look.P
    s = ease_back(appear)
    glow(ctx, x, y, size * 1.25, P["accent"], 0.35 * appear)
    # rotating dashed ring
    ctx.save()
    ctx.set_line_width(5)
    ctx.set_dash([18, 16])
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.75 * appear)
    ctx.arc(x, y, size * 0.72 * s, t * 0.9, t * 0.9 + 2 * math.pi)
    ctx.stroke()
    ctx.restore()
    # orbiting dot
    a = t * 2.2
    r = size * 0.72 * s
    ctx.set_source_rgba(*rgbf(P["hi"]), appear)
    ctx.arc(x + r * math.cos(a), y + r * math.sin(a), 11, 0, 6.2832)
    ctx.fill()
    ic = icon_surf(name, int(size))
    paint(ctx, ic, x, y + 8 * math.sin(t * 2.1), scale=0.86 * s, alpha=appear)


def _pill(ctx, look, text, y, t0, t, color=None, txt_color=None, size=46):
    P = look.P
    p = ease_back(prog(t, t0, 0.45))
    if p <= 0:
        return
    s = text_surf(text, "bold", size, txt_color or P["ink"], max_w=860, max_lines=1, shadow=False)
    w, h = s.w + 30, s.h - 6
    ctx.save()
    ctx.translate(CX, y)
    ctx.scale(p, p)
    rounded_rect(ctx, -w / 2, -h / 2, w, h, h / 2)
    ctx.set_source_rgb(*rgbf(color or P["accent"]))
    ctx.fill()
    ctx.restore()
    paint(ctx, s, CX, y + 2, scale=p)


def _title(ctx, look, text, y, t, t0=0.0, size=66):
    p = ease_out(prog(t, t0, 0.5))
    s = text_surf(text, "black", size, "#FFFFFF", max_w=920, max_lines=2, hl=look.P["hi"])
    paint(ctx, s, CX, y + (1 - p) * 50, alpha=p)
    # accent underline that sweeps in
    P = look.P
    wl = 220 * ease_out(prog(t, t0 + 0.2, 0.5))
    ctx.set_source_rgb(*rgbf(P["accent"]))
    rounded_rect(ctx, CX - wl / 2, y + s.h / 2 - 8, wl, 9, 4)
    ctx.fill()


def _card(ctx, look, x, y, w, h, alpha=1.0, border=True):
    """Glass card: soft shadow, light-to-dark fill, gradient border, top highlight."""
    P = look.P
    if alpha <= 0:
        return
    for k, a in ((26, 0.05), (16, 0.07), (8, 0.09)):
        rounded_rect(ctx, x - k / 2, y + 14 - k / 2 + k, w + k, h + k * 0.6, 38 + k / 2)
        ctx.set_source_rgba(0, 0, 0, a * alpha)
        ctx.fill()
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.13 * alpha)
    g.add_color_stop_rgba(1, 1, 1, 1, 0.04 * alpha)
    rounded_rect(ctx, x, y, w, h, 38)
    ctx.set_source(g)
    ctx.fill_preserve()
    if border:
        gb = cairo.LinearGradient(x, y, x + w, y + h)
        gb.add_color_stop_rgba(0, *rgbf(P["accent"]), 0.85 * alpha)
        gb.add_color_stop_rgba(1, *rgbf(P["accent2"]), 0.45 * alpha)
        ctx.set_source(gb)
        ctx.set_line_width(3)
        ctx.stroke()
    else:
        ctx.set_source_rgba(1, 1, 1, 0.10 * alpha)
        ctx.set_line_width(1.5)
        ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.22 * alpha)
    ctx.rectangle(x + 40, y + 1.5, w - 80, 2)
    ctx.fill()


def shine(ctx, x, y, w, h, r, t, t0, dur=0.8):
    """A light sweep across a shape (once, at t0)."""
    p = (t - t0) / dur
    if not 0 < p < 1:
        return
    ctx.save()
    rounded_rect(ctx, x, y, w, h, r)
    ctx.clip()
    cx = x - 200 + (w + 400) * p
    g = cairo.LinearGradient(cx - 120, y, cx + 120, y + h * 0.3)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.22)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(g)
    ctx.paint()
    ctx.restore()


def hud(ctx, look, t, index, total, label):
    """Tech HUD around the stage: animated corner brackets, scene counter, a slow scan line."""
    P = look.P
    p = ease_out(prog(t, 0.0, 0.5))
    L = 70 * p
    x0, y0, x1, y1 = 46, 232, W - 46, 1330
    ctx.set_line_width(4)
    ctx.set_source_rgba(*rgbf(P["accent"]), 0.75)
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        ctx.move_to(cx + dx * L, cy); ctx.line_to(cx, cy); ctx.line_to(cx, cy + dy * L)
    ctx.stroke()
    if label:
        s = text_surf(label, "latin", 24, P["accent2"], max_w=500, max_lines=1, shadow=False, align="left")
        paint(ctx, s, x0 + 26 + s.w / 2, y0 + 6, alpha=0.9 * p)
    cnt = text_surf(f"{index:02d} / {total:02d}", "latin", 24, "#FFFFFF", max_w=300, max_lines=1, shadow=False)
    paint(ctx, cnt, x1 - 26 - cnt.w / 2 + 24, y0 + 6, alpha=0.55 * p)
    sy = y0 + ((t * 120) % (y1 - y0))
    g = cairo.LinearGradient(x0, 0, x1, 0)
    g.add_color_stop_rgba(0, *rgbf(P["accent"]), 0)
    g.add_color_stop_rgba(0.5, *rgbf(P["accent"]), 0.10)
    g.add_color_stop_rgba(1, *rgbf(P["accent"]), 0)
    ctx.set_source(g)
    ctx.rectangle(x0, sy, x1 - x0, 2)
    ctx.fill()


def watermark(ctx, look, text, t):
    """Huge hollow number behind the scene, drifting slowly (depth)."""
    s = text_surf(text, "num", 560, look.P["accent"], max_w=1400, max_lines=1, shadow=False, fit=False,
                  outline_only=True, stroke=3)
    paint(ctx, s, W / 2 + 160 - t * 14, 900 + t * 6, alpha=0.07)


# ---------------------------------------------------------------------------- scenes
def draw_hook(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    tt = t + 0.55          # frame 0 already shows the whole headline (cover frame + 1st-second retention)
    _pill(ctx, look, d.get("kicker") or "क्या आप जानते हैं?", 400, -1, tt)
    _icon_badge(ctx, look, d.get("icon", "light-bulb"), CX, 660, 300, t, ease_out(prog(tt, 0.0, 0.5)))
    lines = (d.get("lines") or [ep.get("title", "")])[:3]
    y = 930
    for i, line in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        s = text_surf(line, "black", 104, P["ink"] if last else "#FFFFFF", max_w=920, max_lines=2,
                      shadow=not last)
        p = ease_out(prog(tt, 0.1 + i * 0.12, 0.45))
        pulse = 1 + 0.012 * math.sin(t * 3 + i)
        cy = y + s.h / 2 + (1 - p) * 70
        if last:
            # YouTube-style highlighter box that sweeps in behind the key line
            bw = (s.w - 10) * ease_out(prog(tt, 0.35, 0.4))
            ctx.save()
            ctx.translate(CX, cy)
            ctx.rotate(-0.025)
            rounded_rect(ctx, -(s.w - 10) / 2, -s.h / 2 + 22, bw, s.h - 34, 18)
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
    cy = 820
    R = 300
    appear = ease_out(prog(t, 0, 0.5))
    _icon_badge(ctx, look, d.get("icon", "bar-chart"), CX, 410, 150, t, appear)
    glow(ctx, CX, cy, R * 1.3, P["accent"], 0.22 * appear)
    ctx.set_line_width(30)
    ctx.set_source_rgba(1, 1, 1, 0.08 * appear)
    ctx.arc(CX, cy, R, 0, 6.2832)
    ctx.stroke()
    sweep = ease_out(prog(t, 0.15, 1.3)) * 0.82
    if sweep > 0:
        ctx.set_line_cap(1)  # round
        ctx.set_source_rgb(*rgbf(P["accent"]))
        ctx.arc(CX, cy, R, -math.pi / 2, -math.pi / 2 + sweep * 2 * math.pi)
        ctx.stroke()
        a = -math.pi / 2 + sweep * 2 * math.pi
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.arc(CX + R * math.cos(a), cy + R * math.sin(a), 20, 0, 6.2832)
        ctx.fill()
        ctx.set_line_cap(0)
    # tick marks
    ctx.set_line_width(4)
    for k in range(48):
        an = k / 48 * 2 * math.pi + t * 0.15
        r1, r2 = R - 52, R - (64 if k % 4 == 0 else 58)
        ctx.set_source_rgba(*rgbf(P["accent2"]), 0.35 * appear)
        ctx.move_to(CX + r1 * math.cos(an), cy + r1 * math.sin(an))
        ctx.line_to(CX + r2 * math.cos(an), cy + r2 * math.sin(an))
        ctx.stroke()
    raw = str(d.get("value", ""))
    num = parse_number(raw)
    frac = ease_out(prog(t, 0.15, 1.3))
    if num is not None and re.fullmatch(r"\s*-?[\d,]+(\.\d+)?\s*", raw):
        shown = _fmt_count(num, frac)
    else:
        shown = raw
    s = text_surf(f"{d.get('prefix', '')}{shown}", "num", 150, "#FFFFFF", max_w=470, max_lines=1, shadow=True)
    paint(ctx, s, CX, cy - 20, scale=0.9 + 0.1 * appear, alpha=appear)
    shine(ctx, CX - 260, cy - 130, 520, 220, 40, t, 1.5)
    if d.get("suffix"):
        su = text_surf(d["suffix"], "black", 60, P["hi"], max_w=430, max_lines=1)
        paint(ctx, su, CX, cy + 95, alpha=ease_out(prog(t, 0.6, 0.4)))
    if d.get("label"):
        lb = text_surf(d["label"], "bold", 66, "#FFFFFF", max_w=920, max_lines=3, hl=P["hi"])
        p = ease_out(prog(t, 0.45, 0.5))
        paint(ctx, lb, CX, cy + R + 60 + lb.h / 2 + (1 - p) * 40, alpha=p)


def draw_fact(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _pill(ctx, look, f"तथ्य #{d.get('index', 1)}", 380, 0.0, t, color=P["accent2"])
    s = text_surf(d.get("text", ""), "bold", 76, "#FFFFFF", max_w=800, max_lines=6, spacing=1.18, hl=P["hi"])
    ch = max(420, s.h + 200)
    y0 = 860 - ch / 2 + 40
    p = ease_out(prog(t, 0.05, 0.55))
    dy = (1 - p) * 90
    _card(ctx, look, 80, y0 + dy, 920, ch, alpha=p)
    shine(ctx, 80, y0 + dy, 920, ch, 38, t, 0.9)
    # left accent bar
    bh = (ch - 120) * ease_out(prog(t, 0.3, 0.6))
    ctx.set_source_rgb(*rgbf(P["accent"]))
    rounded_rect(ctx, 80, y0 + dy + 60, 10, bh, 5)
    ctx.fill()
    _icon_badge(ctx, look, d.get("icon", "light-bulb"), CX, y0 + dy, 170, t, ease_out(prog(t, 0.2, 0.45)))
    q = ease_out(prog(t, 0.35, 0.5))
    paint(ctx, s, CX, y0 + dy + 110 + s.h / 2 + (1 - q) * 30, alpha=q)


def draw_compare(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _title(ctx, look, d.get("title", ""), 420, t)
    a, b = d.get("a", {}), d.get("b", {})
    va, vb = parse_number(a.get("value")) or 1, parse_number(b.get("value")) or 1
    mx = max(abs(va), abs(vb), 1e-9)
    base, maxh = 1230, 560
    grow = ease_out(prog(t, 0.3, 1.2))
    for i, (it, v, col) in enumerate(((a, va, P["accent"]), (b, vb, P["accent2"]))):
        x = 330 if i == 0 else 750
        h = maxh * max(0.1, abs(v) / mx) * grow
        g = cairo.LinearGradient(0, base - h, 0, base)
        g.add_color_stop_rgb(0, *rgbf(col))
        g.add_color_stop_rgba(1, *rgbf(col), 0.35)
        ctx.set_source(g)
        rounded_rect(ctx, x - 115, base - h, 230, h, 26)
        ctx.fill()
        glow(ctx, x, base - h, 120, col, 0.3 * grow)
        shine(ctx, x - 115, base - h, 230, h, 26, t, 1.5 + i * 0.25)
        raw = str(it.get("value", ""))
        if it.get("display"):
            shown = it["display"]
        else:
            shown = _fmt_count(v, grow) if re.fullmatch(r"\s*-?[\d,]+(\.\d+)?\s*", raw) else raw
        vs = text_surf(shown + (f" {d['unit']}" if d.get("unit") else ""), "num", 64, "#FFFFFF", max_w=380, max_lines=1)
        paint(ctx, vs, x, base - h - 50, alpha=grow)
        ls = text_surf(it.get("label", ""), "bold", 54, "#FFFFFF", max_w=400, max_lines=2)
        paint(ctx, ls, x, base + 30 + ls.h / 2, alpha=ease_out(prog(t, 0.2, 0.4)))
    ctx.set_source_rgba(1, 1, 1, 0.25)
    ctx.rectangle(140, base, 800, 4)
    ctx.fill()
    vp = ease_back(prog(t, 0.9, 0.4))
    if vp > 0:
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.arc(CX, base - maxh * 0.55, 60 * vp, 0, 6.2832)
        ctx.fill()
        paint(ctx, text_surf("VS", "num", 50, P["ink"], max_w=200, max_lines=1, shadow=False), CX, base - maxh * 0.55 + 4, scale=vp)


def draw_timeline(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _title(ctx, look, d.get("title", ""), 420, t)
    pts = d.get("points", [])[:4]
    n = max(1, len(pts))
    x0, y0 = 220, 600
    step = min(230, 760 / max(1, n - 1)) if n > 1 else 0
    per = max(0.5, (seg["end"] - seg["start"] - 1.0) / n)
    line_p = ease_out(prog(t, 0.2, per * n))
    ctx.set_line_width(8)
    ctx.set_source_rgba(1, 1, 1, 0.15)
    ctx.move_to(x0, y0); ctx.line_to(x0, y0 + step * (n - 1)); ctx.stroke()
    ctx.set_source_rgb(*rgbf(P["accent"]))
    ctx.move_to(x0, y0); ctx.line_to(x0, y0 + step * (n - 1) * line_p); ctx.stroke()
    for i, pt in enumerate(pts):
        y = y0 + i * step
        p = ease_back(prog(t, 0.2 + i * per, 0.45))
        if p <= 0:
            continue
        glow(ctx, x0, y, 70, P["accent"], 0.5 * min(1, p))
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.arc(x0, y, 24 * p, 0, 6.2832)
        ctx.fill()
        ys = text_surf(str(pt.get("year", "")), "num", 70, P["accent"], max_w=640, max_lines=1, align="left")
        paint(ctx, ys, x0 + 60 + ys.w / 2, y - 30, alpha=min(1, p))
        ls = text_surf(pt.get("label", ""), "semi", 50, "#FFFFFF", max_w=700, max_lines=2, align="left", hl=P["hi"])
        paint(ctx, ls, x0 + 60 + ls.w / 2 + (1 - min(1, p)) * 40, y + 30 + ls.h / 2 - 20, alpha=min(1, p))


def draw_list(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    _title(ctx, look, d.get("title", ""), 420, t)
    items = d.get("items", [])[:4]
    n = max(1, len(items))
    per = max(0.5, (seg["end"] - seg["start"] - 1.0) / n)
    top, bottom, gap = 560, 1300, 26
    rh = min(190, (bottom - top - gap * (n - 1)) / n)
    y = top + max(0, (bottom - top - (rh * n + gap * (n - 1))) / 2 - 40)
    for i, it in enumerate(items):
        s = text_surf(it, "bold", 54, "#FFFFFF", max_w=680, max_lines=2, align="left", hl=P["hi"], spacing=1.02)
        sc = min(1.0, (rh - 16) / (s.h - 48))
        p = ease_out(prog(t, 0.3 + i * per, 0.45))
        if p > 0:
            dx = (1 - p) * 300
            _card(ctx, look, 90 + dx, y, 900, rh, alpha=p, border=False)
            shine(ctx, 90 + dx, y, 900, rh, 38, t, 0.55 + i * per)
            pb = ease_back(prog(t, 0.3 + i * per, 0.45))
            col = P["accent"] if i % 2 == 0 else P["accent2"]
            glow(ctx, 175 + dx, y + rh / 2, 90, col, 0.35 * p)
            ctx.set_source_rgb(*rgbf(col))
            ctx.arc(175 + dx, y + rh / 2, 50 * pb, 0, 6.2832)
            ctx.fill()
            paint(ctx, text_surf(str(i + 1), "num", 54, P["ink"], max_w=100, max_lines=1, shadow=False),
                  175 + dx, y + rh / 2 + 4, scale=pb)
            paint(ctx, s, 250 + s.w * sc / 2 - 24 * sc + dx, y + rh / 2, scale=sc, alpha=p)
        y += rh + gap


def draw_outro(ctx, look, seg, t, ep):
    d = seg["data"]
    P = look.P
    q = d.get("question", "")
    if q:
        s = text_surf(q, "bold", 66, "#FFFFFF", max_w=820, max_lines=4)
        p = ease_out(prog(t, 0.0, 0.5))
        ch = s.h + 120
        _card(ctx, look, 80, 340 + (1 - p) * 60, 920, ch, alpha=p)
        paint(ctx, icon_surf("thinking-face", 120), CX, 340 + (1 - p) * 60, scale=ease_back(prog(t, 0.2, 0.4)))
        paint(ctx, s, CX, 340 + 70 + s.h / 2 + (1 - p) * 60, alpha=p)
    ly = 900
    lp = ease_out(prog(t, 0.4, 0.9))
    glow(ctx, CX, ly, 260, P["accent"], 0.4 * lp)
    ctx.set_line_width(12)
    ctx.set_source_rgb(*rgbf(P["accent"]))
    ctx.arc(CX, ly, 130, -math.pi / 2, -math.pi / 2 + 2 * math.pi * lp)
    ctx.stroke()
    ctx.set_source_rgba(*rgbf(P["accent2"]), 0.9)
    ctx.set_line_width(5)
    ctx.arc(CX, ly, 150, math.pi / 2 + t, math.pi / 2 + t + 2 * math.pi * lp * 0.6)
    ctx.stroke()
    paint(ctx, text_surf("TG", "num", 120, "#FFFFFF", max_w=300, max_lines=1), CX, ly + 8,
          scale=ease_back(prog(t, 0.6, 0.5)))
    name = text_surf(ep.get("page_name", "Tech Generation"), "latin", 70, "#FFFFFF", max_w=900, max_lines=1)
    paint(ctx, name, CX, ly + 215, alpha=ease_out(prog(t, 0.8, 0.5)))
    _pill(ctx, look, d.get("cta", "ऐसे ही तथ्यों के लिए फ़ॉलो करें"), ly + 315, 1.0, t, color=P["hi"], size=48)


DRAW = {
    "hook": draw_hook, "stat": draw_stat, "fact": draw_fact, "compare": draw_compare,
    "timeline": draw_timeline, "list": draw_list, "outro": draw_outro,
}


def draw_reveal(ctx, look, seg, t, ep):
    """'Guess first': a question card with a pulsing '?', then the card flips and the answer pops with a burst."""
    d = seg["data"]
    P = look.P
    dur = seg["end"] - seg["start"]
    flip_at = max(1.6, dur * 0.42)
    for w in seg.get("words", []):                  # flip right after the spoken question mark
        if "?" in w["w"]:
            flip_at = max(1.2, min(dur - 1.2, w["e"] - seg["start"] + 0.35))
            break
    _pill(ctx, look, "सोचिए...", 380, 0.0, t, color=P["accent2"])
    cy = 800
    if t < flip_at + 0.25:
        # question side (shrinks to 0 width during the flip)
        k = 1.0 - ease_in_out_local(prog(t, flip_at - 0.05, 0.3))
        p = ease_out(prog(t, 0.05, 0.5))
        qs = text_surf(d.get("question", ""), "bold", 74, "#FFFFFF", max_w=780, max_lines=4, hl=P["hi"])
        ch = max(460, qs.h + 220)
        ctx.save()
        ctx.translate(CX, cy)
        ctx.scale(max(0.001, k), 1)
        ctx.translate(-CX, -cy)
        _card(ctx, look, 90, cy - ch / 2 + (1 - p) * 80, 900, ch, alpha=p)
        qm = text_surf("?", "num", 150, P["hi"], max_w=200, max_lines=1)
        paint(ctx, qm, CX, cy - ch / 2 + 95 + (1 - p) * 80, scale=1 + 0.08 * math.sin(t * 6), alpha=p)
        paint(ctx, qs, CX, cy + 50 + (1 - p) * 80, alpha=p)
        ctx.restore()
        # countdown ring
        if t < flip_at - 0.05:
            frac = prog(t, 0.4, flip_at - 0.45)
            ctx.set_line_width(10)
            ctx.set_source_rgba(*rgbf(P["accent"]), 0.9)
            ctx.arc(CX, cy + ch / 2 + 90, 44, -math.pi / 2, -math.pi / 2 + 2 * math.pi * (1 - frac))
            ctx.stroke()
    if t >= flip_at + 0.1:
        tt = t - flip_at - 0.1
        k = ease_back(prog(tt, 0, 0.35))
        an = text_surf(d.get("answer", ""), "black", 92, P["ink"], max_w=780, max_lines=3, shadow=False)
        ch = max(380, an.h + 200)
        ctx.save()
        ctx.translate(CX, cy)
        ctx.scale(max(0.001, k), 1)
        ctx.translate(-CX, -cy)
        rounded_rect(ctx, 90, cy - ch / 2, 900, ch, 40)
        ctx.set_source_rgb(*rgbf(P["hi"]))
        ctx.fill()
        paint(ctx, icon_surf(d.get("icon", "check-mark-button"), 130), CX, cy - ch / 2 + 20, scale=k)
        paint(ctx, an, CX, cy + 40)
        ctx.restore()
        shine(ctx, 90, cy - ch / 2, 900, ch, 40, tt, 0.4)
        # confetti burst
        if tt < 1.4:
            import random as _r
            rr = _r.Random(7)
            for i in range(36):
                a = rr.uniform(0, 2 * math.pi)
                sp = rr.uniform(300, 900)
                x = CX + math.cos(a) * sp * tt
                y = cy + math.sin(a) * sp * tt + 600 * tt * tt
                col = (P["accent"], P["accent2"], P["hi"], "#FFFFFF")[i % 4]
                ctx.set_source_rgba(*rgbf(col), max(0, 1 - tt / 1.4))
                ctx.rectangle(x, y, 14, 8)
                ctx.fill()


def ease_in_out_local(p):
    p = min(1.0, max(0.0, p))
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


DRAW["reveal"] = draw_reveal
