#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown — make.fun entry.

Renders a single 1024x1024 PNG of a small orange tabby kitten sitting in a
sunlit wicker basket, using only the Python standard library (zlib + struct).
Fully deterministic: same bytes on every run. No network, no external assets.

Scene: warm pastel morning, a sleepy-but-bright-eyed tabby kitten peeking out
of a wicker basket on a soft blanket, a ball of yarn beside it, a butterfly
drifting past, little hearts floating in the air. Charm first, craft second.
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette ---
CREAM_TOP = (255, 233, 214)      # warm morning sky, top
CREAM_BOT = (255, 214, 186)      # warm morning sky, bottom
SUN = (255, 240, 178)            # soft sun glow
SUN_CORE = (255, 247, 205)
DOT = (255, 226, 196)            # faint polka dots
BLANKET = (232, 197, 188)        # dusty-rose blanket
BLANKET_DARK = (214, 172, 164)
BLANKET_STITCH = (190, 143, 138)
BASKET = (176, 124, 74)          # wicker brown
BASKET_DARK = (139, 94, 52)
BASKET_LIGHT = (205, 155, 98)
BASKET_RIM = (122, 80, 42)
FUR = (246, 168, 92)             # tabby orange
FUR_DARK = (217, 123, 41)        # tabby stripes
FUR_LIGHT = (252, 196, 130)      # pale fur highlights
CREAM_FUR = (255, 243, 224)      # chest / muzzle cream
EAR_PINK = (255, 158, 187)
NOSE_PINK = (233, 110, 138)
BLUSH = (255, 170, 180)
EYE_DARK = (74, 44, 26)
EYE_BROWN = (122, 72, 38)
WHITE = (255, 255, 255)
INK = (96, 58, 32)               # whiskers / outlines
YARN = (235, 120, 140)           # rose yarn ball
YARN_DARK = (203, 88, 110)
LEAF = (150, 190, 140)
WING = (255, 205, 225)
HEART = (255, 140, 160)

buf = bytearray(W * H * 3)


def _span(y, x0, x1, color):
    """Fill a horizontal run on row y (clipped)."""
    if y < 0 or y >= H:
        return
    a = int(math.ceil(x0))
    b = int(math.floor(x1))
    if b < 0 or a >= W:
        return
    a = max(a, 0)
    b = min(b, W - 1)
    if b < a:
        return
    r, g, bl = color
    base = (y * W + a) * 3
    n = b - a + 1
    buf[base:base + n * 3] = bytes((r, g, bl)) * n


def _blend_span(y, x0, x1, color, alpha):
    """Fill a horizontal run blending over what is already there."""
    if y < 0 or y >= H or alpha <= 0:
        return
    a = int(math.ceil(x0))
    b = int(math.floor(x1))
    if b < 0 or a >= W:
        return
    a = max(a, 0)
    b = min(b, W - 1)
    if b < a:
        return
    r, g, bl = color
    inv = 1.0 - alpha
    for x in range(a, b + 1):
        i = (y * W + x) * 3
        buf[i] = int(r * alpha + buf[i] * inv)
        buf[i + 1] = int(g * alpha + buf[i + 1] * inv)
        buf[i + 2] = int(bl * alpha + buf[i + 2] * inv)


def ellipse(cx, cy, rx, ry, color):
    for y in range(max(0, int(cy - ry)), min(H, int(cy + ry) + 1)):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, cx - dx, cx + dx, color)


def ellipse_blend(cx, cy, rx, ry, color, alpha):
    for y in range(max(0, int(cy - ry)), min(H, int(cy + ry) + 1)):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _blend_span(y, cx - dx, cx + dx, color, alpha)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    """Scanline fill of a simple polygon (list of (x, y))."""
    ys = [p[1] for p in points]
    y0 = max(0, int(math.ceil(min(ys))))
    y1 = min(H - 1, int(math.floor(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], color)


def thick_line(x0, y0, x1, y1, color, width=3):
    """Draw a thick line by stamping small circles along it."""
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)
    steps = max(1, int(dist / max(1.0, width * 0.45)))
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + dx * t, y0 + dy * t, r, color)


def arc(cx, cy, r, a0, a1, color, width=4):
    """Draw an arc (angles in radians) as a polyline of thick segments."""
    steps = 24
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev is not None:
            thick_line(prev[0], prev[1], p[0], p[1], color, width)
        prev = p


def heart(cx, cy, s, color):
    """A small heart: two circles + a triangle."""
    circle(cx - s * 0.38, cy - s * 0.25, s * 0.42, color)
    circle(cx + s * 0.38, cy - s * 0.25, s * 0.42, color)
    polygon([(cx - s * 0.78, cy - s * 0.05), (cx + s * 0.78, cy - s * 0.05),
             (cx, cy + s * 0.85)], color)


# ------------------------------------------------------------- background ---
def draw_background():
    # Vertical warm gradient, row by row.
    for y in range(H):
        t = y / (H - 1)
        r = int(CREAM_TOP[0] + (CREAM_BOT[0] - CREAM_TOP[0]) * t)
        g = int(CREAM_TOP[1] + (CREAM_BOT[1] - CREAM_TOP[1]) * t)
        b = int(CREAM_TOP[2] + (CREAM_BOT[2] - CREAM_TOP[2]) * t)
        _span(y, 0, W - 1, (r, g, b))
    # Soft sun glow, top right.
    ellipse_blend(868, 128, 210, 210, SUN, 0.55)
    ellipse_blend(868, 128, 150, 150, SUN, 0.45)
    circle(868, 128, 92, SUN_CORE)
    # Faint polka dots scattered in the sky.
    for (x, y, r) in [(120, 150, 16), (250, 90, 11), (60, 330, 13),
                      (180, 470, 9), (940, 330, 14), (700, 70, 10),
                      (60, 620, 11), (960, 560, 9), (330, 200, 8),
                      (790, 210, 8), (420, 90, 9), (120, 760, 8)]:
        ellipse_blend(x, y, r, r, DOT, 0.6)
    # Soft blanket the basket sits on.
    ellipse(512, 1010, 560, 190, BLANKET)
    ellipse(512, 985, 520, 150, BLANKET)
    # Stitched dashed border on the blanket.
    for x in range(90, 935, 46):
        _span(880, x, x + 24, BLANKET_STITCH)
    for x in range(110, 915, 46):
        _span(1120 - 180, x, x + 24, BLANKET_STITCH)


def draw_yarn():
    """Rose yarn ball with a loose thread, left of the basket."""
    cx, cy, r = 205, 905, 62
    circle(cx, cy, r, YARN)
    # Curved strands across the ball.
    arc(cx, cy, r - 14, math.pi * 0.15, math.pi * 0.85, YARN_DARK, 5)
    arc(cx, cy, r - 30, math.pi * 1.1, math.pi * 1.8, YARN_DARK, 5)
    arc(cx, cy, r - 6, math.pi * 1.25, math.pi * 1.95, YARN_DARK, 5)
    # Loose thread curling toward the basket.
    thick_line(255, 880, 300, 905, YARN_DARK, 5)
    arc(315, 895, 16, math.pi * 1.4, math.pi * 0.4, YARN_DARK, 5)
    # Tiny leaf sprig behind the ball.
    ellipse(150, 850, 26, 10, LEAF)
    ellipse(168, 838, 20, 8, LEAF)


def draw_basket_back():
    """Back rim of the basket (the opening the kitten peeks out of)."""
    ellipse(512, 640, 300, 74, BASKET_RIM)
    ellipse(512, 640, 272, 58, (94, 60, 32))


def draw_tail():
    """Striped tail curling up on the right, behind the basket."""
    pts = []
    for i in range(41):
        t = i / 40
        x = 700 + 95 * t
        y = 700 - 260 * t - 55 * math.sin(t * math.pi * 0.9)
        pts.append((x, y))
    for i in range(len(pts) - 1):
        thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                   FUR, 34)
    # Stripe bands along the tail.
    for k in (0.25, 0.5, 0.75):
        i = int(k * 40)
        x, y = pts[i]
        circle(x, y, 19, FUR_DARK)
        circle(x, y, 19, FUR)  # re-cover centre so bands read as rings
        thick_line(pts[max(0, i - 2)][0], pts[max(0, i - 2)][1],
                   pts[min(40, i + 2)][0], pts[min(40, i + 2)][1],
                   FUR_DARK, 36)
    # Fluffy tail tip.
    circle(pts[-1][0], pts[-1][1], 26, FUR_LIGHT)
    circle(pts[-1][0], pts[-1][1], 18, FUR)


def draw_kitten():
    # Body: plump little chest rising out of the basket.
    ellipse(512, 660, 185, 165, FUR)
    # Cream chest patch.
    ellipse(512, 700, 105, 95, CREAM_FUR)
    # Side fur tufts.
    polygon([(330, 620), (300, 660), (335, 665)], FUR)
    polygon([(694, 620), (724, 660), (689, 665)], FUR)
    # Head: one big round face.
    circle(512, 430, 178, FUR)
    # Pale muzzle / cheek fluff.
    ellipse(512, 500, 118, 62, CREAM_FUR)
    # Ears.
    polygon([(368, 330), (352, 208), (462, 288)], FUR)
    polygon([(656, 330), (672, 208), (562, 288)], FUR)
    polygon([(384, 312), (378, 240), (442, 292)], EAR_PINK)
    polygon([(640, 312), (646, 240), (582, 292)], EAR_PINK)
    # Forehead tabby stripes.
    for (x, w) in [(462, 15), (512, 17), (562, 15)]:
        ellipse(x, 300, w, 34, FUR_DARK)
    # Cheek stripes.
    ellipse(352, 470, 9, 26, FUR_DARK)
    ellipse(672, 470, 9, 26, FUR_DARK)
    # Big melt-your-heart eyes.
    for cx in (436, 588):
        circle(cx, 408, 46, EYE_DARK)
        circle(cx, 408, 34, EYE_BROWN)
        circle(cx, 408, 24, (30, 18, 10))
        circle(cx - 14, 392, 13, WHITE)   # main glint
        circle(cx + 12, 420, 6, WHITE)    # tiny second glint
    # Blush.
    ellipse_blend(372, 486, 34, 20, BLUSH, 0.85)
    ellipse_blend(652, 486, 34, 20, BLUSH, 0.85)
    # Little pink nose.
    polygon([(498, 462), (526, 462), (512, 480)], NOSE_PINK)
    # Mouth: a tiny "w" under the nose.
    arc(500, 482, 13, math.pi * 0.15, math.pi * 0.95, INK, 4)
    arc(524, 482, 13, math.pi * 0.05, math.pi * 0.85, INK, 4)
    # Whiskers.
    for (x0, y0, x1, y1) in [
            (392, 478, 292, 452), (394, 494, 296, 496), (396, 508, 306, 538),
            (632, 478, 732, 452), (630, 494, 728, 496), (628, 508, 718, 538)]:
        thick_line(x0, y0, x1, y1, INK, 3)


def draw_basket_front():
    """Wicker basket front, hiding the kitten's lower body."""
    # Tapered basket body.
    polygon([(228, 640), (796, 640), (736, 936), (288, 936)], BASKET)
    # Weave: horizontal bands.
    for y, half_w in [(700, 268), (760, 250), (820, 232), (880, 214)]:
        _span(y, 512 - half_w, 512 + half_w, BASKET_DARK)
        _span(y + 8, 512 - half_w, 512 + half_w, BASKET_LIGHT)
    # Weave: short vertical dashes.
    for y in (668, 728, 788, 848, 908):
        half_w = 282 - (y - 640) * 0.21
        x = 512 - half_w + 26
        while x < 512 + half_w - 26:
            _span(y, x, x + 16, BASKET_DARK)
            x += 52
    # Thick rim band along the top edge.
    polygon([(228, 640), (796, 640), (788, 668), (236, 668)], BASKET_RIM)
    _span(668, 236, 788, BASKET_LIGHT)


def draw_paws():
    """Two little paws draped over the basket rim."""
    for cx in (428, 596):
        ellipse(cx, 652, 46, 30, FUR)
        ellipse(cx, 640, 40, 20, CREAM_FUR)
        # Toe lines.
        thick_line(cx - 14, 646, cx - 14, 668, FUR_DARK, 3)
        thick_line(cx + 14, 646, cx + 14, 668, FUR_DARK, 3)


def draw_extras():
    """Butterfly, floating hearts, and a sprig of grass."""
    # Butterfly drifting past the kitten's left ear.
    bx, by = 218, 250
    ellipse(bx - 26, by - 12, 30, 20, WING)
    ellipse(bx - 26, by + 16, 22, 14, WING)
    ellipse(bx + 26, by - 12, 30, 20, WING)
    ellipse(bx + 26, by + 16, 22, 14, WING)
    ellipse(bx, by, 7, 22, INK)
    thick_line(bx - 4, by - 20, bx - 14, by - 40, INK, 3)
    thick_line(bx + 4, by - 20, bx + 14, by - 40, INK, 3)
    # Floating hearts.
    heart(812, 300, 26, HEART)
    heart(148, 420, 18, HEART)
    heart(880, 470, 15, HEART)
    # Grass tufts at the blanket's edge.
    for (x, y) in [(860, 940), (880, 946), (150, 950)]:
        thick_line(x, y, x - 8, y - 26, LEAF, 4)
        thick_line(x + 6, y, x + 12, y - 24, LEAF, 4)


# ------------------------------------------------------------------- PNG ---
def chunk(kind, data):
    c = struct.pack(">I", len(data)) + kind + data
    c += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return c


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if not out_dir:
        sys.stderr.write("MAKEFUN_OUTPUT_DIR is not set\n")
        return 2
    os.makedirs(out_dir, exist_ok=True)
    draw_background()
    draw_yarn()
    draw_basket_back()
    draw_tail()
    draw_kitten()
    draw_basket_front()
    draw_paws()
    draw_extras()
    size = write_png(os.path.join(out_dir, "entry.png"))
    sys.stdout.write(f"wrote entry.png: {size} bytes, {W}x{H}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
