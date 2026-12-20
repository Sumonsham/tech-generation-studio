"""The separate photo post: a 4:5 infographic with 3 facts (same look as the reel, different content)."""
import cairocffi as cairo
from PIL import Image

from .assets import icon_surf, paint, rgbf, text_surf
from .scenes import _card
from .style import Look, rounded_rect

PW, PH = 1080, 1350


def make_poster(ip, ep, article_title, out_jpg, seed=1, badge=None):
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
    # icon + headline in 3 languages
    # hero illustration: light burst + big sticker icon (+ a number badge) - a designed graphic, not text on a photo
    from .thumbnail import _badge, _burst, sticker
    ctx.save()
    ctx.rectangle(0, 0, PW, 330)
    ctx.clip()
    _burst(ctx, look, PW / 2, 195, 0.3)
    ctx.restore()
    paint(ctx, sticker(ip.get("icon", "light-bulb"), 180), PW / 2, 190, rot=-0.06)
    if badge:
        _badge(ctx, look, str(badge), PW - 175, 235, r=88)
    y = 330
    hl = text_surf(ip["headline"], "black", 64, "#FFFFFF", max_w=960, max_lines=2)
    paint(ctx, hl, PW / 2, y + hl.h / 2 - 20)
    y += hl.h - 40
    for txt, key, size, col in ((ip.get("headline_en"), "latin", 34, P["hi"]), (ip.get("headline_bn"), "bn", 38, "#FFFFFF")):
        if txt:
            t = text_surf(txt, key, size, col, max_w=960, max_lines=1, shadow=True)
            paint(ctx, t, PW / 2, y + t.h / 2 - 14)
            y += t.h - 22
    y += 18
    pts = ip["points"][:3]
    gap = 22
    avail = PH - 95 - y
    for scale in (1.0, 0.93, 0.86, 0.8, 0.74, 0.68, 0.62, 0.56):
        cards = []
        for p in pts:
            rows = [text_surf(p["text"], "bold", int(44 * scale), "#FFFFFF", max_w=800, max_lines=2, align="left",
                              shadow=False, spacing=1.0)]
            if p.get("en"):
                rows.append(text_surf(p["en"], "latin", int(28 * scale), "#CFE3F5", max_w=760, max_lines=2,
                                      align="left", shadow=False, spacing=1.0))
            if p.get("bn"):
                rows.append(text_surf(p["bn"], "bn_semi", int(33 * scale), "#FFE9A8", max_w=760, max_lines=2,
                                      align="left", shadow=False, spacing=1.0))
            h = sum(r.h - 44 for r in rows) + 36
            cards.append((p, rows, max(130, h)))
        if sum(c[2] for c in cards) + gap * (len(cards) - 1) <= avail:
            break
    for i, (p, rows, ch) in enumerate(cards):
        _card(ctx, look, 50, y, PW - 100, ch, alpha=1.0, border=(i == 0))
        ctx.set_source_rgb(*rgbf(P["accent"] if i % 2 == 0 else P["accent2"]))
        rounded_rect(ctx, 50, y + 22, 10, ch - 44, 5)
        ctx.fill()
        paint(ctx, icon_surf(p.get("icon", "light-bulb"), 92), 140, y + ch / 2)
        ry = y + 18
        for r in rows:
            paint(ctx, r, 206 + r.w / 2 - 24, ry + r.h / 2 - 22)
            ry += r.h - 44
        y += ch + gap
    src = text_surf(f"स्रोत / Source: Wikipedia • {article_title}", "medium", 26, "#FFFFFF", max_w=980,
                    max_lines=1, shadow=False)
    paint(ctx, src, PW / 2, PH - 42, alpha=0.65)
    surf.flush()
    png = str(out_jpg) + ".png"
    surf.write_to_png(png)
    Image.open(png).convert("RGB").save(out_jpg, quality=93)
    import os
    os.remove(png)
    return out_jpg
