"""Cinematic photo scenes: slow camera move over a real photo, short text in the lower third."""
from functools import lru_cache

import cairocffi as cairo
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from .assets import paint, pil_to_surf, rgbf, text_surf
from .style import H, W, ease_in_out, ease_out, prog, rounded_rect

FULL = ("hook", "fact", "stat")          # photo is the picture; other scene types draw graphics over a dimmed photo


@lru_cache(maxsize=16)
def layers(path):
    im = ImageEnhance.Color(Image.open(path).convert("RGB")).enhance(1.12)
    back = ImageOps.fit(im, (W // 4, H // 4)).filter(ImageFilter.GaussianBlur(7)).resize((W, H))
    back = ImageEnhance.Brightness(back).enhance(0.45)
    tall = im.height >= im.width * 1.25
    front = ImageOps.fit(im, (W, H) if tall else (W, 1120), Image.LANCZOS, centering=(0.5, 0.4))
    front = front.convert("RGBA")
    if not tall:                                             # soft top and bottom edges
        ramp = Image.new("L", (1, front.height), 255)
        for y in range(90):
            ramp.putpixel((0, y), int(255 * y / 90))
            ramp.putpixel((0, front.height - 1 - y), int(255 * y / 90))
        front.putalpha(ramp.resize(front.size))
    return pil_to_surf(back), pil_to_surf(front), tall


def backdrop(ctx, path, u, k, dim=0.0):
    """u = 0..1 through the scene, k picks the camera direction."""
    back, front, tall = layers(path)
    e = ease_in_out(u)
    paint(ctx, back, W / 2, H / 2, scale=1.05 + 0.08 * e)
    zoom = 1.04 + 0.16 * (e if k % 2 == 0 else 1 - e)
    pan = (-1 if k % 4 < 2 else 1) * 36 * (e - 0.5)
    paint(ctx, front, W / 2 + pan, H / 2 if tall else 760, scale=zoom)
    g = cairo.LinearGradient(0, 0, 0, H)
    for at, a in ((0, 0.55), (0.16, 0.0), (0.45, 0.0), (0.68, 0.82), (1, 0.92)):
        g.add_color_stop_rgba(at, 0, 0, 0, a)
    ctx.set_source(g)
    ctx.paint()
    if dim:
        ctx.set_source_rgba(0.02, 0.04, 0.09, dim)
        ctx.paint()


def credit(ctx, text):
    if text:
        s = text_surf("Photo: " + text, "latin", 20, "#FFFFFF", max_w=1000, max_lines=1, shadow=True)
        paint(ctx, s, W / 2, 222, alpha=0.6)


def lower_third(ctx, look, seg, t, ep):
    d, P, kind = seg["data"], look.P, seg["type"]
    if kind == "hook":
        big, small = d.get("lines") or [ep.get("title", "")], ""
    elif kind == "stat":
        big, small = [f"{d.get('prefix', '')}{d.get('value', '')}"], f"{d.get('suffix', '')} • {d.get('label', '')}".strip(" •")
    else:
        big, small = [], d.get("text", "")
    rows = [text_surf(x, "black", 104, "#FFFFFF", max_w=940, max_lines=2, stroke=5) for x in big[:2]]
    if small:
        rows.append(text_surf(small, "bold", 58 if big else 68, "#FFFFFF", max_w=920, max_lines=3, hl=P["hi"]))
    y = 1320 - sum(r.h - 30 for r in rows)
    bar = 160 * ease_out(prog(t, 0.05, 0.4)) if kind != "hook" else 160
    rounded_rect(ctx, W / 2 - bar / 2, y - 24, bar, 10, 5)
    ctx.set_source_rgb(*rgbf(P["hi"]))
    ctx.fill()
    for i, s in enumerate(rows):
        p = 1.0 if kind == "hook" else ease_out(prog(t, 0.1 + i * 0.15, 0.45))
        paint(ctx, s, W / 2, y + s.h / 2 + (1 - p) * 50, alpha=p)
        y += s.h - 30
