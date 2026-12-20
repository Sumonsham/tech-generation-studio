"""Text (Devanagari via Pillow + raqm) and icons (Noto SVG via cairosvg) turned into cached cairo surfaces."""
import io
import re
from functools import lru_cache

import cairocffi as cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from ..util import ASSETS, FONTS

FONT_FILES = {
    "black": "Mukta-ExtraBold.ttf",
    "bold": "Mukta-Bold.ttf",
    "semi": "Mukta-SemiBold.ttf",
    "medium": "Mukta-Medium.ttf",
    "num": "Poppins-Black.ttf",
    "latin": "Poppins-Bold.ttf",
    "bn": "HindSiliguri-Bold.ttf",
    "bn_semi": "HindSiliguri-SemiBold.ttf",
}


def raqm_ok():
    return features.check("raqm")


@lru_cache(maxsize=64)
def font(key, size):
    return ImageFont.truetype(str(FONTS / FONT_FILES[key]), size, layout_engine=ImageFont.Layout.RAQM
                              if raqm_ok() else ImageFont.Layout.BASIC)


def hex_rgb(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def rgbf(h):
    r, g, b, _ = hex_rgb(h)
    return r / 255, g / 255, b / 255


class Surf:
    """A cairo ImageSurface plus the buffer it lives in (kept alive)."""
    __slots__ = ("surface", "w", "h", "_buf")

    def __init__(self, surface, w, h, buf):
        self.surface, self.w, self.h, self._buf = surface, w, h, buf


def pil_to_surf(img):
    img = img.convert("RGBA")
    w, h = img.size
    a = np.asarray(img, dtype=np.uint16)
    alpha = a[..., 3]
    prem = (a[..., :3] * alpha[..., None] + 127) // 255
    bgra = np.empty((h, w, 4), dtype=np.uint8)
    bgra[..., 0] = prem[..., 2]
    bgra[..., 1] = prem[..., 1]
    bgra[..., 2] = prem[..., 0]
    bgra[..., 3] = alpha
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, w)
    if stride != w * 4:
        pad = np.zeros((h, stride), dtype=np.uint8)
        pad[:, : w * 4] = bgra.reshape(h, w * 4)
        raw = pad
    else:
        raw = bgra
    buf = bytearray(raw.tobytes())
    surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h, stride)
    return Surf(surf, w, h, buf)


def wrap(text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and fnt.getlength(t) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines or [""]


def fit_font(text, key, size, max_w, max_lines, min_size=34):
    """Largest font size (<= size) whose wrapped text fits in max_lines."""
    min_size = min(min_size, size)
    while size > min_size:
        f = font(key, size)
        lines = wrap(text, f, max_w)
        if len(lines) <= max_lines and all(f.getlength(l) <= max_w for l in lines):
            return f, lines
        size -= 4
    f = font(key, min_size)
    return f, wrap(text, f, max_w)


_TEXT_CACHE = {}
NUMLIKE = re.compile(r"[\d०-९০-৯]")


def text_surf(text, key="bold", size=64, color="#FFFFFF", max_w=900, max_lines=4, align="center",
              spacing=1.12, shadow=True, fit=True, hl=None, stroke=0, stroke_color="#000000", outline_only=False):
    """Text -> cached surface. hl: colour for words containing digits (numbers pop out, like pro infographics).
    stroke: outline width (subtitles). outline_only: hollow letters (big watermarks)."""
    k = (text, key, size, color, max_w, max_lines, align, spacing, shadow, fit, hl, stroke, stroke_color, outline_only)
    if k in _TEXT_CACHE:
        return _TEXT_CACHE[k]
    if fit:
        f, lines = fit_font(text, key, size, max_w, max_lines)
    else:
        f = font(key, size)
        lines = wrap(text, f, max_w)
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * spacing)
    widths = [int(f.getlength(l)) for l in lines]
    pad = 24 + stroke
    W = max(widths) + pad * 2
    H = lh * (len(lines) - 1) + asc + desc + pad * 2
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    space = f.getlength(" ")
    for i, l in enumerate(lines):
        x = pad + ((W - 2 * pad - widths[i]) // 2 if align == "center" else 0)
        y = pad + i * lh
        kw = dict(font=f, stroke_width=stroke, stroke_fill=hex_rgb(stroke_color)) if stroke else dict(font=f)
        if outline_only:
            d.text((x, y), l, fill=(0, 0, 0, 0), stroke_width=max(2, stroke or 3), stroke_fill=hex_rgb(color), font=f)
        elif hl and NUMLIKE.search(l):
            for w in l.split(" "):
                d.text((x, y), w, fill=hex_rgb(hl if NUMLIKE.search(w) else color), **kw)
                x += f.getlength(w) + space
        else:
            d.text((x, y), l, fill=hex_rgb(color), **kw)
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh.putalpha(img.getchannel("A").point(lambda v: int(v * 0.6)))
        sh = sh.filter(ImageFilter.GaussianBlur(8))
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.alpha_composite(sh, (0, 6))
        base.alpha_composite(img)
        img = base
    s = pil_to_surf(img)
    _TEXT_CACHE[k] = s
    return s


ICON_DIR = ASSETS / "icons"


def icon_names():
    return sorted(p.stem for p in ICON_DIR.glob("*.svg"))


_ICON_CACHE = {}


def icon_surf(name, size):
    k = (name, size)
    if k in _ICON_CACHE:
        return _ICON_CACHE[k]
    import cairosvg
    path = ICON_DIR / f"{name}.svg"
    if not path.exists():
        path = ICON_DIR / "light-bulb.svg"
    png = cairosvg.svg2png(url=str(path), output_width=size, output_height=size)
    s = pil_to_surf(Image.open(io.BytesIO(png)))
    _ICON_CACHE[k] = s
    return s


def paint(ctx, s, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    """Paint a Surf centred at (cx, cy)."""
    if alpha <= 0.004 or scale <= 0.001:
        return
    ctx.save()
    ctx.translate(cx, cy)
    if rot:
        ctx.rotate(rot)
    if scale != 1.0:
        ctx.scale(scale, scale)
    ctx.set_source_surface(s.surface, -s.w / 2, -s.h / 2)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint_with_alpha(min(1.0, alpha))
    ctx.restore()
