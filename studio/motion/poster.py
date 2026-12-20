"""The separate photo post: a 4:5 infographic with 3 facts (same look as the reel, different content)."""
import cairocffi as cairo
from PIL import Image

from .assets import icon_surf, paint, rgbf, text_surf
from .scenes import _card, _icon_badge
from .style import Look, rounded_rect

PW, PH = 1080, 1350


def make_poster(ip, ep, article_title, out_jpg, seed=1):
    look = Look(seed, ep.get("series", "tech"))
    P = look.P
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, PW, PH)
    ctx = cairo.Context(surf)
    ctx.save()
    ctx.translate(0, -285)                     # use the middle of the 9:16 background
    look.draw_background(ctx, 3.0)
    ctx.restore()
    # brand row
    ctx.set_source_rgb(*rgbf(P["accent"]))
    ctx.arc(90, 80, 34, 0, 6.2832)
    ctx.fill()
    paint(ctx, text_surf("TG", "num", 30, P["ink"], max_w=80, max_lines=1, shadow=False), 90, 83)
    b = text_surf(ep.get("page_name", "Tech Generation").upper(), "latin", 34, "#FFFFFF", max_w=600, max_lines=1,
                  align="left", shadow=False)
    paint(ctx, b, 140 + b.w / 2 - 24, 82)
    sl = text_surf(ep.get("series_label", ""), "bold", 34, P["hi"], max_w=420, max_lines=1, shadow=False)
    paint(ctx, sl, PW - 60 - sl.w / 2 + 24, 80)
    # icon + headline
    _icon_badge(ctx, look, ip.get("icon", "light-bulb"), PW / 2, 245, 190, 1.2, 1.0)
    hl = text_surf(ip["headline"], "black", 80, "#FFFFFF", max_w=940, max_lines=2)
    paint(ctx, hl, PW / 2, 400 + hl.h / 2 - 20)
    y = 400 + hl.h - 10
    # three fact cards
    pts = ip["points"][:3]
    avail = PH - 110 - y
    ch = min(240, (avail - 2 * 26) / 3)
    for i, p in enumerate(pts):
        _card(ctx, look, 60, y, PW - 120, ch, alpha=1.0, border=(i == 0))
        ctx.set_source_rgb(*rgbf(P["accent"] if i % 2 == 0 else P["accent2"]))
        rounded_rect(ctx, 60, y + 24, 10, ch - 48, 5)
        ctx.fill()
        paint(ctx, icon_surf(p.get("icon", "light-bulb"), 104), 160, y + ch / 2)
        t = text_surf(p["text"], "bold", 50, "#FFFFFF", max_w=740, max_lines=3, align="left", shadow=False)
        paint(ctx, t, 236 + t.w / 2 - 24, y + ch / 2)
        y += ch + 26
    src = text_surf(f"स्रोत: Wikipedia • {article_title}", "medium", 28, "#FFFFFF", max_w=960, max_lines=1, shadow=False)
    paint(ctx, src, PW / 2, PH - 50, alpha=0.65)
    surf.flush()
    png = str(out_jpg) + ".png"
    surf.write_to_png(png)
    Image.open(png).convert("RGB").save(out_jpg, quality=93)
    import os
    os.remove(png)
    return out_jpg
