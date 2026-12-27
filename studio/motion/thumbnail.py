"""Scroll-stopping cover (YouTube / Reels trending style): burst background, giant sticker icon with a white
outline, huge outlined Hindi text with a highlighter line, a red arrow, a number badge. The important part sits in
the centre square, because Facebook crops the cover in grids."""
import math

import cairocffi as cairo
from PIL import Image, ImageFilter

from .assets import paint, pil_to_surf, rgbf, text_surf
from .style import H, W, Look, glow, rounded_rect

_STICKERS = {}


def sticker(name, size):
    """Icon with a thick white outline + soft shadow (sticker look)."""
    k = (name, size)
    if k in _STICKERS:
        return _STICKERS[k]
    import io

    import cairosvg

    from .assets import ICON_DIR
    path = ICON_DIR / f"{name}.svg"
    if not path.exists():
        path = ICON_DIR / "light-bulb.svg"
    pad = size // 8
    icon = Image.open(io.BytesIO(cairosvg.svg2png(url=str(path), output_width=size, output_height=size))).convert("RGBA")
    base = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    base.alpha_composite(icon, (pad, pad))
    a = base.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    ring = a.filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.MaxFilter(15))
    white = Image.new("RGBA", base.size, (255, 255, 255, 0))
    white.putalpha(ring)
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    shadow.putalpha(ring.point(lambda v: int(v * 0.55)).filter(ImageFilter.GaussianBlur(18)))
    out = Image.new("RGBA", base.size, (0, 0, 0, 0))
    out.alpha_composite(shadow, (0, 14))
    out.alpha_composite(white)
    out.alpha_composite(base)
    s = pil_to_surf(out)
    _STICKERS[k] = s
    return s


def _burst(ctx, look, cx, cy, rot):
    P = look.P
    n = 18
    for i in range(n):
        a0 = rot + i * 2 * math.pi / n
        a1 = a0 + math.pi / n
        ctx.move_to(cx, cy)
        ctx.line_to(cx + 1600 * math.cos(a0), cy + 1600 * math.sin(a0))
        ctx.line_to(cx + 1600 * math.cos(a1), cy + 1600 * math.sin(a1))
        ctx.close_path()
        ctx.set_source_rgba(*rgbf(P["accent"] if i % 2 else P["accent2"]), 0.13)
        ctx.fill()
    glow(ctx, cx, cy, 650, P["accent"], 0.55)


def _arrow(ctx, x0, y0, x1, y1, bend=-160, color="#FF2D2D"):
    mx, my = (x0 + x1) / 2 + bend, (y0 + y1) / 2
    for w, col in ((40, "#FFFFFF"), (26, color)):
        ctx.set_line_width(w)
        ctx.set_line_cap(1)
        ctx.set_source_rgb(*rgbf(col))
        ctx.move_to(x0, y0)
        ctx.curve_to(mx, my, mx, my, x1, y1)
        ctx.stroke()
    ang = math.atan2(y1 - my, x1 - mx)
    for sc, col in ((1.35, "#FFFFFF"), (1.0, color)):
        L = 70 * sc
        ctx.move_to(x1 + 14 * math.cos(ang), y1 + 14 * math.sin(ang))
        ctx.line_to(x1 - L * math.cos(ang - 0.5), y1 - L * math.sin(ang - 0.5))
        ctx.line_to(x1 - L * math.cos(ang + 0.5), y1 - L * math.sin(ang + 0.5))
        ctx.close_path()
        ctx.set_source_rgb(*rgbf(col))
        ctx.fill()
    ctx.set_line_cap(0)


def _badge(ctx, look, text, cx, cy, r=150):
    P = look.P
    n = 16
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(0.2)
    for k, (rr, col) in enumerate(((r + 12, "#FFFFFF"), (r, P["hi"]))):
        for i in range(2 * n + 1):
            a = i * math.pi / n
            q = rr if i % 2 == 0 else rr * 0.82
            (ctx.move_to if i == 0 else ctx.line_to)(q * math.cos(a), q * math.sin(a))
        ctx.close_path()
        ctx.set_source_rgb(*rgbf(col))
        ctx.fill()
    ctx.restore()
    s = text_surf(text, "num", 96, P["ink"], max_w=int(r * 1.45), max_lines=1, shadow=False)
    paint(ctx, s, cx, cy + 6, rot=0.2)


def make_cover(script, ep, out_jpg, seed=1):
    look = Look(seed, ep.get("series", "tech"))
    P = look.P
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    hero = script["hook"].get("photo")
    if hero:
        from .photo import backdrop
        backdrop(ctx, hero, 0.4, 0)
    else:
        look.draw_background(ctx, 2.0)
        _burst(ctx, look, W / 2, 760, 0.1)
    # dark band behind the text for contrast
    g = cairo.LinearGradient(0, 1050, 0, 1650)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(0.4, 0, 0, 0, 0.55)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.75)
    ctx.set_source(g)
    ctx.rectangle(0, 1050, W, 600)
    ctx.fill()
    hk = script["hook"]
    if not hero:
        paint(ctx, sticker(hk.get("icon", "light-bulb"), 540), W / 2 - 30, 730, rot=-0.08)
    # number badge from the strongest stat
    stat = next((s for s in script["scenes"] if s["type"] == "stat" and len(str(s.get("value", ""))) <= 5), None)
    if stat:
        _badge(ctx, look, str(stat["value"]), W - 230, 470)
    lines = (script.get("thumb_text") or hk.get("lines") or [script["title"]])[:2]
    y = 1090
    for i, line in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        if last:
            s = text_surf(line, "black", 150, P["ink"], max_w=980, max_lines=1, shadow=False)
            ctx.save()
            ctx.translate(W / 2, y + s.h / 2)
            ctx.rotate(-0.03)
            rounded_rect(ctx, -s.w / 2 + 6, -s.h / 2 + 30, s.w - 12, s.h - 46, 22)
            ctx.set_source_rgb(*rgbf(P["hi"]))
            ctx.fill()
            ctx.restore()
            paint(ctx, s, W / 2, y + s.h / 2, rot=-0.03)
        else:
            s = text_surf(line, "black", 150, "#FFFFFF", max_w=980, max_lines=1, stroke=12, stroke_color="#000000")
            paint(ctx, s, W / 2, y + s.h / 2)
        y += s.h - 70
    en = (script.get("thumb_text_en") or "").upper()
    if en:
        es = text_surf(en, "num", 70, "#FFFFFF", max_w=980, max_lines=1, stroke=9, stroke_color="#000000")
        paint(ctx, es, W / 2, y + es.h / 2 + 40)
    if not hero:
        _arrow(ctx, 200, 1080, 320, 860, bend=-150)
    tag = text_surf({"tech": "TECH FACT", "science": "SCIENCE", "space": "SPACE", "inventions": "INVENTION",
                     "engineering": "ENGINEERING", "nature": "NATURE", "cricket": "CRICKET", "cinema": "CINEMA",
                     "history": "HISTORY", "geography": "GEOGRAPHY", "gk": "DID YOU KNOW",
                     "money": "WORLD CURRENCY"}.get(ep.get("series"), "FACT"),
                    "latin", 46, P["ink"], max_w=600, max_lines=1, shadow=False)
    rounded_rect(ctx, W / 2 - tag.w / 2 + 6, 300, tag.w - 12, 80, 40)
    ctx.set_source_rgb(*rgbf(P["accent"]))
    ctx.fill()
    paint(ctx, tag, W / 2, 342)
    br = text_surf("Tech Generation", "latin", 44, "#FFFFFF", max_w=600, max_lines=1)
    paint(ctx, br, W / 2, 235, alpha=0.9)
    surf.flush()
    png = str(out_jpg) + ".png"
    surf.write_to_png(png)
    Image.open(png).convert("RGB").save(out_jpg, quality=94)
    import os
    os.remove(png)
    return out_jpg
