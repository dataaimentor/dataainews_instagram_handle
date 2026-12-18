"""Brand design system for Data AI News slides (carousel + reel cover).

Colors/handle come from config/brand.yaml so slides stay on-brand.
Canvas: carousel 1080x1350 (4:5), reel cover 1080x1920 (9:16).
Safe margins: 84px sides, nothing important in the bottom 140px.
"""
import os

try:
    import yaml
except Exception:  # pragma: no cover
    yaml = None
from PIL import Image, ImageDraw, ImageFont

CAROUSEL_SIZE = (1080, 1350)
REEL_COVER_SIZE = (1080, 1920)
MARGIN = 84

_DEFAULTS = {
    "brand_name": "Data AI News",
    "handle": "@dataainews",
    "colors": {
        "background": "#071426",
        "panel": "#10243B",
        "cyan": "#39D5FF",
        "purple": "#9274FF",
        "white": "#F7FAFF",
    },
}
MUTED = "#AFC2D8"


def load_brand(path="config/brand.yaml"):
    brand = dict(_DEFAULTS)
    brand["colors"] = dict(_DEFAULTS["colors"])
    if yaml is not None and os.path.exists(path):
        try:
            loaded = yaml.safe_load(open(path, encoding="utf-8")) or {}
            for key in ("brand_name", "handle"):
                if loaded.get(key):
                    brand[key] = loaded[key]
            brand["colors"].update(loaded.get("colors") or {})
        except Exception:
            pass
    return brand


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw, text, fnt, max_width):
    lines, current = [], ""
    for word in str(text).split():
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def draw_text_block(draw, text, xy, fnt, fill, max_width, line_gap=10, max_lines=None):
    """Draw wrapped text; returns y just below the block."""
    x, y = xy
    lines = wrap(draw, text, fnt, max_width)
    if max_lines:
        lines = lines[:max_lines]
    bbox = draw.textbbox((0, 0), "Ag", font=fnt)
    line_h = (bbox[3] - bbox[1]) + line_gap
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill)
        y += line_h
    return y


def base_canvas(size, brand, kicker):
    colors = brand["colors"]
    im = Image.new("RGB", size, colors["background"])
    d = ImageDraw.Draw(im)
    w, h = size
    d.ellipse((w - 360, -300, w + 260, 320), fill="#142B4B")
    d.ellipse((-320, h - 380, 300, h + 240), fill="#142B4B")
    d.rounded_rectangle((48, 48, w - 48, h - 48), radius=44,
                        fill=colors["panel"], outline="#234866", width=3)
    d.text((MARGIN, 92), brand["brand_name"].upper(), font=font(34, True),
           fill=colors["cyan"])
    if kicker:
        d.text((MARGIN, 142), kicker.upper(), font=font(25, True),
               fill=colors["purple"])
    d.text((MARGIN, h - 118), brand["handle"], font=font(28, True), fill=MUTED)
    return im, d


def chip(draw, xy, text, brand):
    colors = brand["colors"]
    fnt = font(24, True)
    box = draw.textbbox((0, 0), text, font=fnt)
    width = box[2] - box[0] + 44
    x, y = xy
    draw.rounded_rectangle((x, y, x + width, y + 58), radius=18, fill=colors["cyan"])
    draw.text((x + 22, y + 13), text, font=fnt, fill=colors["background"])
    return x + width


def progress(draw, size, index, total, brand):
    w, h = size
    y = h - 158
    draw.rounded_rectangle((MARGIN, y, w - MARGIN, y + 10), radius=5, fill="#29445E")
    if total > 0:
        fill_w = int((w - 2 * MARGIN) * (index + 1) / total)
        draw.rounded_rectangle((MARGIN, y, MARGIN + fill_w, y + 10), radius=5,
                               fill=brand["colors"]["cyan"])
    label = f"{index + 1}/{total}"
    fnt = font(24, True)
    tw = draw.textbbox((0, 0), label, font=fnt)[2]
    draw.text((w - MARGIN - tw, h - 118), label, font=fnt, fill=MUTED)
