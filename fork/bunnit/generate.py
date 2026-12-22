#!/usr/bin/env python3
"""Generate the Bunnit branding assets (fork-only, not affiliated with Rabby).

Rabby's licence reserves its brand name and logo, so republished builds of this
fork replace them with an original "B" monogram and the name "Bunnit".

Usage: generate.py <roboto_bold.ttf> <out_dir>
Needs Pillow and fontTools. Output is committed under fork/bunnit/assets/ and
copied over the upstream checkout by apply.sh, so CI does not run this.
"""
import os
import sys

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

GREEN = "#1E9E6A"  # brand colour
GREEN_LIGHT = "#5FD3A0"  # on dark backgrounds
NAVY = "#192945"  # wordmark text, light theme
OFFWHITE = "#F7FAFC"  # wordmark text, dark theme
WHITE = "#FFFFFF"

# The monogram is a stroked "B" on a 108x108 grid (adaptive-icon viewport).
STROKE = 10.0
PATH = "M40.5,76 V32 H53.5 A10,10 0 0 1 53.5,52 H40.5 M40.5,52 H55.5 A12,12 0 0 1 55.5,76 H40.5"
# Extent of the stroked glyph in grid units (x0, y0, x1, y1).
EXTENT = (35.5, 27.0, 72.5, 81.0)


def hex_rgba(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def draw_b(draw, scale, ox, oy, color):
    """Rasterise the stroked B: lines + arcs + round joins."""
    w = STROKE * scale
    r = w / 2

    def P(x, y):
        return (ox + x * scale, oy + y * scale)

    def line(a, b):
        draw.line([P(*a), P(*b)], fill=color, width=round(w))

    def arc(cx, cy, rad):
        outer = (rad + STROKE / 2) * scale
        x, y = P(cx, cy)
        draw.arc([x - outer, y - outer, x + outer, y + outer], -90, 90, fill=color, width=round(w))

    line((40.5, 32), (40.5, 76))
    line((40.5, 32), (53.5, 32))
    arc(53.5, 42, 10)
    line((53.5, 52), (40.5, 52))
    line((40.5, 52), (55.5, 52))
    arc(55.5, 64, 12)
    line((55.5, 76), (40.5, 76))
    for x, y in [(40.5, 32), (53.5, 32), (53.5, 52), (40.5, 52), (55.5, 52), (55.5, 76), (40.5, 76)]:
        cx, cy = P(x, y)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


SS = 4  # supersampling


def render(size, bg=None, shape=None, color=WHITE, grid_to_px=None, offset=(0, 0)):
    """grid_to_px: pixels per grid unit (before supersampling); offset in px."""
    W, H = size
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if bg is not None:
        if shape == "circle":
            d.ellipse([0, 0, W * SS - 1, H * SS - 1], fill=hex_rgba(bg))
        else:
            d.rounded_rectangle([0, 0, W * SS - 1, H * SS - 1], radius=0.18 * W * SS, fill=hex_rgba(bg))
    draw_b(d, grid_to_px * SS, offset[0] * SS, offset[1] * SS, hex_rgba(color))
    return im.resize((W, H), Image.LANCZOS)


def vector_xml(color):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!-- Bunnit monogram (fork/bunnit/generate.py) -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:pathData="{PATH}"
        android:strokeColor="{color}"
        android:strokeWidth="{STROKE:g}"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:fillColor="#00000000" />
</vector>
"""


def fit(box_w, box_h, fill=0.8):
    """Scale/offset to centre the glyph extent in a box, filling `fill` of the tighter side."""
    gw, gh = EXTENT[2] - EXTENT[0], EXTENT[3] - EXTENT[1]
    s = min(box_w * fill / gw, box_h * fill / gh)
    ox = (box_w - gw * s) / 2 - EXTENT[0] * s
    oy = (box_h - gh * s) / 2 - EXTENT[1] * s
    return s, ox, oy


def mark_svg(w, h, color, bg=None, width_attr=True):
    s, ox, oy = fit(w, h, 0.8 if bg is None else 0.62)
    size = f' width="{w:g}" height="{h:g}"' if width_attr else ""
    bgel = f'<circle cx="{w / 2:g}" cy="{h / 2:g}" r="{min(w, h) / 2:g}" fill="{bg}"/>' if bg else ""
    return (
        f'<svg{size} viewBox="0 0 {w:g} {h:g}" fill="none" xmlns="http://www.w3.org/2000/svg">'
        f'{bgel}<path transform="translate({ox:.3f} {oy:.3f}) scale({s:.4f})" d="{PATH}" '
        f'stroke="{color}" stroke-width="{STROKE:g}" stroke-linecap="round" stroke-linejoin="round"/></svg>\n'
    )


def text_path(font_path, text, height):
    """SVG path for `text`, cap height ~= height, baseline at y=height. Returns (d, width)."""
    font = TTFont(font_path)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    cap = font["OS/2"].sCapHeight or font["head"].unitsPerEm * 0.7
    s = height / cap
    pen = SVGPathPen(gs)
    x = 0
    for ch in text:
        g = cmap[ord(ch)]
        tp = TransformPen(pen, (s, 0, 0, -s, x * s, height))
        gs[g].draw(tp)
        x += gs[g].width
    return pen.getCommands(), x * s


def wordmark_svg(font_path, w, h, mark_color, text_color):
    s, _, _ = fit(h, h, 0.9)
    mark = f'<path transform="translate({-EXTENT[0] * s:.3f} {(h - (EXTENT[3] - EXTENT[1]) * s) / 2 - EXTENT[1] * s:.3f}) scale({s:.4f})" d="{PATH}" stroke="{mark_color}" stroke-width="{STROKE:g}" stroke-linecap="round" stroke-linejoin="round"/>'
    cap = h * 0.6
    d, tw = text_path(font_path, "Bunnit", cap)
    tx = (EXTENT[2] - EXTENT[0]) * s + h * 0.45
    scale = min(1.0, (w - tx) / tw)
    text = f'<path transform="translate({tx:.3f} {(h - cap * scale) / 2:.3f}) scale({scale:.4f})" d="{d}" fill="{text_color}"/>'
    return f'<svg width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}" fill="none" xmlns="http://www.w3.org/2000/svg">{mark}{text}</svg>\n'


def wordmark_png(font_path, size, bbox, mark_color, text_color):
    W, H = size
    x0, y0, x1, y1 = bbox
    bh = y1 - y0
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s, ox, oy = fit(bh, bh, 1.0)
    draw_b(d, s * SS, (x0 + ox) * SS, (y0 + oy) * SS, hex_rgba(mark_color))
    font = ImageFont.truetype(font_path, int(bh * 0.95 * SS))
    tx = (x0 + bh * 1.1) * SS
    asc_box = d.textbbox((0, 0), "Bunnit", font=font)
    ty = y0 * SS + (bh * SS - (asc_box[3] - asc_box[1])) / 2 - asc_box[1]
    d.text((tx, ty), "Bunnit", font=font, fill=hex_rgba(text_color))
    return im.resize((W, H), Image.LANCZOS)


def main():
    font_path, out = sys.argv[1], sys.argv[2]
    res = os.path.join(out, "android-res")
    js = os.path.join(out, "js-assets")

    def save(im, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im.save(path, optimize=True)

    def write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    # Adaptive icon layers (minSdk 26: these are what launchers show).
    write(f"{res}/drawable-v24/ic_launcher_foreground.xml", vector_xml(WHITE))
    write(f"{res}/drawable-v24/monochrome.xml", vector_xml(WHITE))

    # Legacy raster icons: the 72-unit visible area of the 108 grid fills the icon.
    for dpi, px in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}.items():
        g = px / 72.0
        off = (-18 * g, -18 * g)
        save(render((px, px), GREEN, "square", WHITE, g, off), f"{res}/mipmap-{dpi}/ic_launcher.png")
        save(render((px, px), GREEN, "circle", WHITE, g, off), f"{res}/mipmap-{dpi}/ic_launcher_round.png")

    # Native splash logo (same canvas sizes as upstream).
    for dpi, px in {"mdpi": 288, "hdpi": 432, "xhdpi": 576, "xxhdpi": 864, "xxxhdpi": 1152}.items():
        s, ox, oy = fit(px, px, 0.4)
        save(render((px, px), None, None, GREEN, s, (ox, oy)), f"{res}/drawable-{dpi}/bootsplash_logo.png")
        save(render((px, px), None, None, GREEN_LIGHT, s, (ox, oy)), f"{res}/drawable-night-{dpi}/bootsplash_logo.png")

    # In-app logos (same viewBox/size as the upstream files they replace).
    write(f"{js}/icons/common/logo.svg", mark_svg(160, 148, GREEN))
    write(f"{js}/icons/common/logo-blue.svg", mark_svg(86, 76, GREEN, width_attr=False))
    write(f"{js}/icons/common/logo-blue-autosize.svg", mark_svg(67, 67, GREEN, width_attr=False))
    write(f"{js}/icons/common/rabby-wallet-logo.svg", wordmark_svg(font_path, 123, 35, GREEN, NAVY))
    write(f"{js}/icons/feedback/rabby-avatar.svg", mark_svg(36, 36, WHITE, bg=GREEN))
    write(f"{js}/icons/feedback/rabby-avatar-dark.svg", mark_svg(36, 36, WHITE, bg=GREEN))
    save(wordmark_png(font_path, (535, 111), (28, 13, 493, 82), GREEN_LIGHT, OFFWHITE), f"{js}/images/get-started/logo-dark.png")
    save(wordmark_png(font_path, (535, 111), (28, 13, 493, 82), GREEN, NAVY), f"{js}/images/get-started/logo-light.png")


if __name__ == "__main__":
    main()
