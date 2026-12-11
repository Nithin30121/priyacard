"""Builds the lakeside page (the sixth, after the venue) in layers, from the hand-made layers for
it, so each part of it can move on its own.

Run from the project root:  python3 scripts/make_lakeside.py <folder>   (needs numpy, scipy +
Pillow), where <folder> holds reference.webp (the picture the page follows), rsvp.webp (the same
with the RSVP lettered on it), sky.webp (the sky
alone, over the far hills and the water), lake.webp (the palace across the lake, the hills and
the water, with transparency), terrace.webp (the pillar, the railing, the steps, the floor and
the golden bowl, on a checkerboard) and flowers.webp (the flowering vines framing it all, with
transparency). Set LAKESIDE_PREVIEW to a .png path for the reference beside the page put
together from its layers, and LAKESIDE_MOTION to a .png path for what moves (the water tinted
blue, the flowers green, the lotus in the bowl red).

Back to front the page is: the sky, with the RSVP lettered on it; the lake; the terrace; the sun,
low in the top left behind the leaves; the flowers; the glow of that sun, with its rays, falling
over the leaves; and over it all the "RSVP NOW" button.

The RSVP is lettered as the client's picture of the page has it (rsvp.webp in the folder; see
RSVP_PIECES): its gold lifted off the picture, its capitals set again, painted on the sky, and the
button the picture's plum in its gold frame round "RSVP NOW". Saved as lakeside-text-1.webp
onwards (top to bottom), lakeside-rsvp.webp (the button) with
lakeside-rsvp-shine.webp and lakeside-rsvp-shine-glow.webp (its gold rim and letters, for the
glint that sweeps across it), and where each sits in lakeside-text.json.

What moves at rest is drawn over the page by the NIGHT_BREEZE shader (see src/gl/pictureShaders.js)
from lakeside-living.webp (the page without the sun's glow, which is the one layer over it) and
its map, lakeside-living-map.png (half size): r = the lake, rippling; g = the flowers, swaying in
the breeze, the freer the farther they hang from what holds them (the edges of the page, and the
ledge for the flowers along it); b = the lotus and petals floating in the golden bowl.
"""
import json
import os
import sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.optimize import curve_fit

from make_textures import ASSETS
from make_wording import Paint, coverage, extent

W, H = 1125, 2000
# The terrace's picture has a checkerboard baked in where it should be clear. The checkerboard is
# grey, every square exactly so (its colours differ by at most 1 between red, green and blue),
# while all of the terrace is warmly lit, so how coloured a point is tells the two apart: no more
# than this is the checkerboard...
TERRACE_GREY = 2
# ...and the terrace is solid this far in (pixels) from the checkerboard; nearer, along its edges
# (which melt into the board over a few pixels), it is part checkerboard, by as much as it is less
# coloured than the solid terrace beside it: below the first share of that colour it is clear,
# from the second on solid, and in between the edge sharpens from one to the other
TERRACE_EDGE = 6
TERRACE_SHARE = (0.12, 0.85)
# specks of terrace smaller than this (pixels) on the checkerboard are dropped, and specks of grey
# this small inside the terrace are the stone's own
TERRACE_SPECK = 400
CHECKER_SPECK = 24
# The sun low behind the leaves in the top left of the reference, and the glow around it: where it
# is (pixels), its colour at the heart and out in its glow, and how far the glow reaches
SUN = (132, 227)
SUN_HEART = (255, 242, 205)
SUN_GLOW = (255, 196, 168)
SUN_REACH = 520
# how much of the glow falls in front of the flowers (the rest is the sun on the sky, behind them),
# and the blaze at its heart, shining through the leaves: its size (pixels) and strength
SUN_OVER_LEAVES = 0.6
SUN_BLAZE = (45, 0.85)
# its rays, fanning out down to the right: each one's direction (degrees below the horizontal),
# width (degrees) and strength
SUN_RAYS = ((18, 2.5, 0.55), (27, 3.5, 0.8), (35, 2.2, 0.6), (43, 4.0, 1.0), (52, 2.6, 0.7),
            (60, 3.2, 0.75), (69, 2.4, 0.5))
SUN_RAY_STRENGTH = 0.55
SUN_RAY_REACH = (40, 470)   # pixels from the sun where the rays begin to show, and fade out by

# What moves (pixels of the page). The water begins at the shore, and ripples fully this far below
# it; it stays still this near the terrace and the flowers in front of it (a ripple moves the
# water a few pixels, so it never draws them out), rippling fully this far away
LAKE_SHORE = 1550
LAKE_SHORE_CALM = 22
LAKE_CLEAR = (3, 12)
# the flowers: each part sways as freely as it is far from what holds it, fully from this far;
# the tips of the nearest least of all. They take this much of the sky around them with them
# (and only this much of the stone behind them, which otherwise stays still)
FLOWERS_REACH = 230
FLOWERS_LEAST = 0.2
FLOWERS_HALO = (12, 3)
LEDGE_TOP = 1700           # the ledge and floor (below this), which the low flowers grow along
# the golden bowl's water, where the lotus and its petals float (left, top, right, bottom)
BOWL_WATER = (870, 1778, 1125, 1836)


# The RSVP, as the client's picture of this page has it (RSVP_PICTURE in the folder: the page, at
# another size, with the RSVP lettered on it). Its gold (the lotus over it all, the lines either
# side of "KINDLY REPLY", "RSVP" itself, the dividers, and the button's frame with the sprigs inside
# it) is lifted off the picture, and each piece but "RSVP" made exactly symmetric, from the half of
# it the picture draws best; its capitals are set again in the ceremony's typeface (Palatino), each
# line as tall, as wide and where the picture's own is; all in the picture's own colours, painted on
# the sky with the faint shadow the festivities page's lettering has, and centred across the page as
# the picture has them. Each piece, top to bottom: gold (where it is on the page: left, top, right,
# bottom, in pixels; and which half of it to keep, if symmetric), one of the ornaments (drawn: see
# ORNAMENTS; where the picture's is, for its colours), or a line of capitals (where it is, and for
# "KINDLY REPLY" its lines either side: how far down, and from and to how far either side of the
# middle).
RSVP_PICTURE = "rsvp.webp"
RSVP_CENTRE = 562
RSVP_PIECES = (
    ("ornament", "lotus", (379, 256, 746, 348)),                  # the lotus, with its lines
    ("capitals", "KINDLY REPLY", (345, 340, 780, 395), (368.5, 219, 324)),
    ("script", (211, 423, 882, 619)),                              # "RSVP"
    ("ornament", "divider", (355, 619, 770, 703)),                # the divider beneath it
    ("capitals", "PLEASE LET US KNOW", (280, 718, 850, 766)),
    ("capitals", "IF YOU WILL BE JOINING", (260, 770, 866, 826)),
    ("capitals", "OUR CELEBRATION", (320, 822, 806, 874)),
    ("ornament", "closing", (379, 1064, 746, 1152)),              # the closing divider
)
# the button: where it is, its words and where they are. Its frame is the picture's, smoothed and
# made symmetric from its right half (clouds lie behind its left end in the picture), its gold rim
# this wide (pixels), filled with the picture's plum; inside, its sprigs either side (see SPRIG),
# and its words, set again
RSVP_BUTTON = ((258, 920, 866, 1056), "RSVP NOW", (392, 955, 745, 1022))
RSVP_RIM = 4.5
# how gold a point of the picture is: its green over its blue (the sky's is about -70, the gold's
# 40 to 90); this much and more is gold through and through (the paler rim of the button, and the
# ornaments when only their colours are wanted, only this much)
GOLD_CORE = 25
GOLD_PALE = 0
# the ornaments, the button's rim and its sprigs take the colour of their gold where it is this
# gold or more; and the ornaments' lines fade out over this share of their length
GOLD_RICH = 35
LINE_FADE = 0.12
# its capitals: this light (0-255) and more is a letter through and through
CREAM_CORE = 212
RSVP_SHADOW = "festivities-text-2.webp"   # whose faint shadow the lettering casts, and how much
RSVP_SHADOW_DEEPER = 1.6                   # deeper (on this light sky, so the cream still reads)
RSVP_SCRIPT_SHADOW = 1.8                   # and under "RSVP", as the picture's own
RSVP_COLOUR_SOFT = 1.5                     # its colours softened this much (pixels)
# under the button, its own soft shadow: how far down, how soft, how dark (pixels; 0-1), its colour
RSVP_BUTTON_SHADOW = (5, 6, 0.4, (64, 22, 74))
PAD = 40   # room round each piece for its shadow (pixels)
# The RSVP is drawn at this many times the page's own pixels, so it stays sharp on a phone (which
# shows the page at 1.2 times its size or more). "RSVP" is traced off the picture at that size:
# its letters are what is gold there (GOLD_CORE and more), in pieces no smaller than SCRIPT_SPECK
# (pixels of the page) and with at least SCRIPT_BLUE of blue (0-255; a leaf beside them has
# less), with every piece of gold within SCRIPT_NEAR of them however small (a hairline, where it
# pales, breaks into short pieces), reaching out along their hairlines wherever the picture is
# still this gold (SCRIPT_HAIRLINE; the sky is about -70). Then drawn clean: softened by
# EDGE_SOFT (pixels of the page) to lose the picture's grain and cut where half covered; every
# stroke the picture has (where it is covered STROKE_WEAK or more, joined to where it is covered
# half or more) drawn at least STROKE_LEAST each side of its middle, so no hairline breaks; and
# the corners where strokes meet filled round to JOIN_FILL (pixels of the page)
UP = 2
SCRIPT_SPECK = 150
SCRIPT_BLUE = 100
SCRIPT_NEAR = 3
SCRIPT_HAIRLINE = -15
SCRIPT_INSIDE = 2          # their colours from this far inside them (pixels of the page)
EDGE_SOFT = 0.6
STROKE_WEAK = 0.3
STROKE_LEAST = 0.6
JOIN_FILL = 0.8
# The ornaments (the lotus, the dividers' flowers, the button's sprigs) are drawn again, after the
# picture's, as fine line art (the picture's own are too small to lift cleanly), in the colours of
# the picture's: each about the middle of the page, on its line (this far down the page), the line
# reaching this far either side, and its diamond this far out (pixels); its strokes, and the finer
# veins within its petals, this thick
ORNAMENTS = {"lotus": (306, 167, 52), "divider": (658, 185, 49), "closing": (1111, 167, 50)}
ORNAMENT_STROKE = 2.3
ORNAMENT_FINE = 1.4
ORNAMENT_LINE = 2.4
# the button's sprigs: where the left one's leaf ends (left; pixels of the page) and the height of
# its stem (the right one the same, mirrored about the frame's middle)
SPRIG = (309, 987.5)


def asset(name):
    """one of the card's pictures, as it is now"""
    return Image.open(os.path.join(ASSETS, name))


SHADOW = Paint(np.asarray(asset(RSVP_SHADOW).convert("RGBA")).astype(float))


def painted(C, colour, deeper=RSVP_SHADOW_DEEPER):
    """a piece covering `C` of each pixel (UP times the page's), in `colour` (one for each pixel),
    with the festivities lettering's faint shadow, `deeper`, as RGBA with PAD round it"""
    C = np.pad(C, PAD * UP)
    colour = np.pad(colour, ((PAD * UP, PAD * UP), (PAD * UP, PAD * UP), (0, 0)), mode="edge")
    shade = np.clip(sum(k * Paint.cast(C, dy * UP, s * UP)
                        for k, (dy, s) in zip(SHADOW.k * deeper, Paint.SHADOWS)), 0, 1)
    a = C + (1 - C) * shade
    rgb = (C[..., None] * colour + ((1 - C) * shade)[..., None] * SHADOW.shade) / np.maximum(a, 1e-4)[..., None]
    return np.dstack([rgb, a * 255])


def resized(a, w, h, how=Image.BILINEAR):
    """`a` (H x W, or H x W x 3) brought to w x h"""
    if a.ndim == 3:
        return np.stack([resized(a[..., c], w, h, how) for c in range(a.shape[2])], -1)
    return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((w, h), how))


def coarser(rgba):
    """an RGBA drawn at UP times the page's pixels, at the page's"""
    h, w = rgba.shape[0] // UP, rgba.shape[1] // UP
    a = rgba[..., 3:] / 255
    pre = np.dstack([rgba[..., :3] * a, a]).reshape(h, UP, w, UP, 4).mean((1, 3))
    return np.dstack([pre[..., :3] / np.maximum(pre[..., 3:], 1e-6), pre[..., 3] * 255])


def on_grid(rgba, X, Y):
    """`rgba` (at UP times the page's pixels, its top left X, Y of them across and down) widened
    to start and end on whole pixels of the page: it, and where it starts (pixels of the page)"""
    left, top = X % UP, Y % UP
    right, foot = (-(left + rgba.shape[1])) % UP, (-(top + rgba.shape[0])) % UP
    return np.pad(rgba, ((top, foot), (left, right), (0, 0))), (X // UP, Y // UP)


class Pen:
    """fine line art, drawn at UP times the page's pixels (four times finer still, then brought
    down): a canvas w x h pixels of the page, every point given from (x0, y0) on it"""
    FINE = 4

    def __init__(self, w, h, x0, y0):
        self.k = UP * self.FINE
        self.img = Image.new("L", (int(round(w * self.k)), int(round(h * self.k))))
        self.pen = ImageDraw.Draw(self.img)
        self.x0, self.y0 = x0, y0

    def at(self, pts):
        return [((self.x0 + x) * self.k, (self.y0 + y) * self.k) for x, y in pts]

    def stroke(self, pts, width, closed=False):
        pts = [tuple(p) for p in pts]
        self.pen.line(self.at(pts + (pts[:2] if closed else [])), fill=255,
                      width=max(1, round(width * self.k)), joint="curve")
        if not closed:
            for x, y in (pts[0], pts[-1]):
                self.dot(x, y, width / 2)

    def fill(self, pts):
        self.pen.polygon(self.at([tuple(p) for p in pts]), fill=255)

    def dot(self, x, y, r):
        (cx, cy), = self.at([(x, y)])
        self.pen.ellipse((cx - r * self.k, cy - r * self.k, cx + r * self.k, cy + r * self.k), fill=255)

    def ring(self, x, y, r, width):
        (cx, cy), = self.at([(x, y)])
        R = r * self.k
        self.pen.ellipse((cx - R, cy - R, cx + R, cy + R), outline=255, width=max(1, round(width * self.k)))

    def coverage(self):
        a = np.asarray(self.img).astype(float) / 255
        h, w = a.shape[0] // self.FINE, a.shape[1] // self.FINE
        return a[:h * self.FINE, :w * self.FINE].reshape(h, self.FINE, w, self.FINE).mean((1, 3))


def polar(r, angle):
    """the point `r` out from the middle at `angle` (degrees, clockwise from straight up)"""
    a = np.radians(angle)
    return np.array([r * np.sin(a), -r * np.cos(a)])


def lens(base, angle, length, width, widest=0.5, n=60):
    """the outline of a petal or leaf: from `base` out at `angle` (degrees, clockwise from straight
    up), pointed at both ends, widest so far along it"""
    along, across = polar(1, angle), polar(1, angle + 90)
    t = np.linspace(0, 1, n)
    half = width / 2 * np.sin(np.pi * t ** (np.log(0.5) / np.log(widest))) ** 0.85
    spine = np.asarray(base, float) + np.outer(t * length, along)
    one, two = spine + half[:, None] * across, spine - half[:, None] * across
    return np.concatenate([one, two[::-1][1:-1]])


def tapered(pen, inner, outer, width):
    """a straight line along the row of the ornament's middle, from `inner` across to `outer`
    (pixels from the middle), drawing to a fine point over its last stretch"""
    x = np.linspace(inner, outer, 200)
    far = np.abs(x - outer) / (abs(outer - inner) * LINE_FADE * 1.5)
    half = width / 2 * np.clip(far, 0.12, 1) ** 0.6
    pen.fill(np.concatenate([np.stack([x, -half], 1), np.stack([x, half], 1)[::-1]]))


def diamond(pen, x):
    """a small diamond on the line, with a dot within"""
    w, h = 4.6, 7.4
    pen.stroke([(x, -h), (x + w, 0), (x, h), (x - w, 0)], ORNAMENT_STROKE * 0.85, closed=True)
    pen.dot(x, 0, 1.3)


def lined(pen, reach, d, inner):
    """the ornament's line either side: out to `reach`, through its diamond `d` out, and in to
    `inner` (pixels from the middle)"""
    for s in (-1, 1):
        tapered(pen, s * (d + 4.0), s * reach, ORNAMENT_LINE)
        pen.stroke([(s * (d - 4.0), 0), (s * inner, 0)], ORNAMENT_LINE)
        diamond(pen, s * d)


def lotus(pen, reach, d):
    """the lotus over it all: three petals, the outer two with a vein each, a small star where
    they meet and a drop beneath"""
    lined(pen, reach, d, 41)
    pen.stroke(lens((0, 4), 0, 44, 20, 0.45), ORNAMENT_STROKE, closed=True)
    for s in (-1, 1):
        pen.stroke(lens((0, 4), s * 57, 41, 21, 0.5), ORNAMENT_STROKE, closed=True)
        pen.stroke([polar(9, s * 57) + (0, 4), polar(27, s * 57) + (0, 4)], ORNAMENT_FINE)
    r = 5.5
    pen.fill([(0, 5 - r), (1.6, 3.4), (r, 5), (1.6, 6.6), (0, 5 + r), (-1.6, 6.6), (-r, 5), (-1.6, 3.4)])
    pen.fill(lens((0, 11), 180, 11, 6.5, 0.4))


def eight(pen, reach, d):
    """the divider's flower: eight petals, each with a slim vein within, round a ringed middle"""
    lined(pen, reach, d, 31)
    for k in range(8):
        angle = k * 45
        length, width = (31, 13.5) if angle % 180 == 0 else ((30, 9.5) if angle % 90 == 0 else (28, 13))
        pen.stroke(lens(polar(5, angle), angle, length - 1, width), ORNAMENT_STROKE, closed=True)
        pen.fill(lens(polar(12, angle), angle, length * 0.45, 3.2))
    pen.ring(0, 0, 4.2, ORNAMENT_FINE)
    pen.dot(0, 0, 1.8)


def six(pen, reach, d):
    """the closing divider's flower: six broad petals, each with a vein, two slim ones along the
    line, and a dot at the middle"""
    lined(pen, reach, d, 30)
    for angle, length, width in ((0, 33, 17), (180, 31, 17), (55, 31, 17), (-55, 31, 17), (125, 29, 16), (-125, 29, 16)):
        pen.stroke(lens(polar(3, angle), angle, length, width), ORNAMENT_STROKE, closed=True)
        pen.stroke([polar(7, angle), polar(3 + length * 0.66, angle)], ORNAMENT_FINE)
    for s in (-1, 1):
        pen.stroke(lens((s * 3, 0), s * 90, 28, 6.5, 0.45), ORNAMENT_STROKE * 0.9, closed=True)
    pen.dot(0, 0, 2.4)


def sprig(pen, s):
    """the button's sprig, its leaf's point at (0, 0) and its stem running in towards the words
    (rightwards if `s` is 1, leftwards if -1): a leaf with a small one within, two more leaves
    off the stem, one up, one down"""
    pen.stroke(lens((s * 22, 0), -90 * s, 22, 11.5), ORNAMENT_STROKE, closed=True)
    pen.fill(lens((s * 15, 0), -90 * s, 8, 3.4))
    pen.stroke([(s * 22, 0), (s * 58, 0)], ORNAMENT_STROKE)
    for up in (-1, 1):
        angle = -25 * s if up < 0 else 180 + 25 * s
        pen.stroke(lens((s * 30, 0), angle, 19, 10.5), ORNAMENT_STROKE, closed=True)


DRAWN = {"lotus": (lotus, 46, 26), "divider": (eight, 40, 40), "closing": (six, 40, 40)}


def ornament(pic, name, box):
    """one of the ornaments, drawn: how much of each pixel (UP times the page's) it covers, its
    colours (the picture's own ornament's, row by row), and where it goes (left, top; pixels of the
    page)"""
    row, reach, d = ORNAMENTS[name]
    draw, above, below = DRAWN[name]
    left, top = RSVP_CENTRE - reach - 4, row - above
    pen = Pen(2 * (reach + 4), above + below, RSVP_CENTRE - left, row - top)
    draw(pen, reach, d)
    C = pen.coverage()
    # (the colours of the picture's own, where its gold is richest)
    l, t, r, b = box
    rgb = pic[t:b, l:r]
    v = rgb[..., 1] - rgb[..., 2]
    lifted = whole(gold_in(rgb, GOLD_PALE))
    rows = colours_of(rgb, ((lifted > 0.5) & (v > GOLD_RICH)).astype(float))[:, 0]
    down = top + (np.arange(C.shape[0]) + 0.5) / UP - t
    grad = np.stack([np.interp(down, np.arange(len(rows)), rows[:, c]) for c in range(3)], -1)
    return C, np.repeat(grad[:, None], C.shape[1], 1), (left, top)


def layered(*layers):
    """RGBA layers, the first at the back"""
    out = layers[0]
    for layer in layers[1:]:
        a, under = layer[..., 3:] / 255, out[..., 3:] / 255
        alpha = a + under * (1 - a)
        rgb = (layer[..., :3] * a + out[..., :3] * under * (1 - a)) / np.maximum(alpha, 1e-4)
        out = np.dstack([rgb, alpha[..., 0] * 255])
    return out


def keyed(v, core, sigma=6):
    """how much of each point is the piece, from `v` (how much like it each point is), the points
    `core` that are it through and through, and the rest, well clear of them, its background"""
    near = ndi.binary_dilation(core, iterations=4)
    back, _ = spread(v, ~near, sigma)
    own, _ = spread(v, core, 3)
    C = np.clip((v - back) / np.maximum(own - back, 1), 0, 1)
    return C * ndi.binary_dilation(core, iterations=2)


def gold_in(rgb, core=GOLD_CORE):
    """how much of each point of `rgb` (some of the picture) is gold"""
    v = rgb[..., 1] - rgb[..., 2]
    return keyed(v, v > core)


def whole(C, speck=12):
    """`C` without what reaches its edges (a cloud or leaf beside the piece) or is only a speck"""
    lab, n = ndi.label(C > 0.25)
    edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    sizes = ndi.sum(np.ones_like(C), lab, range(1, n + 1))
    keep = [i for i in range(1, n + 1) if i not in edge and sizes[i - 1] >= speck]
    return C * ndi.binary_dilation(np.isin(lab, keep), iterations=2)


def mirror(C, centre):
    """`C` (H x W, or H x W x 3) mirrored about column `centre`"""
    x = np.arange(C.shape[1])
    flat = C.reshape(C.shape[0], C.shape[1], -1)
    out = np.stack([[np.interp(2 * centre - x, x, row[:, c], left=0, right=0) for c in range(flat.shape[2])]
                    for row in flat]).transpose(0, 2, 1)
    return out.reshape(C.shape)


def symmetric(C, centre, keep):
    """`C`, its `keep` half ("left" or "right" of `centre`) and that half mirrored"""
    x = np.arange(C.shape[1])
    mine = (x <= centre) if keep == "left" else (x >= centre)
    if C.ndim == 3:
        mine = mine[:, None]
    return np.where(mine, C, mirror(C, centre))


def colours_of(rgb, C, core=0.8):
    """the colour of the piece covering `C` of `rgb`, row by row (where it covers it all; carried
    over the rows where it never does), for each pixel"""
    full = C > core
    seen = [y for y in range(C.shape[0]) if full[y].sum() >= 2]
    med = np.array([np.median(rgb[y][full[y]], 0) for y in seen])
    grad = np.stack([np.interp(np.arange(C.shape[0]), seen, med[:, c]) for c in range(3)], -1)
    grad = ndi.gaussian_filter1d(grad, 2, axis=0)
    return np.repeat(grad[:, None], C.shape[1], 1)


def flower_of(C, pad=PAD):
    """where the flower at the middle of a divider (or lotus) is across it, `pad` round it and all
    (the share of its width either side): where it stands taller than its line and diamonds"""
    tall = (C > 0.3).sum(0)
    flower = np.flatnonzero(tall > 0.6 * tall.max())
    w = C.shape[1] + 2 * pad
    return [round((flower.min() + pad) / w, 3), round((flower.max() + 1 + pad) / w, 3)]


def cream_in(pic, box):
    """how much of each point within `box` of the picture its capitals cover"""
    l, t, r, b = box
    lum = pic[t:b, l:r].mean(-1)
    return whole(keyed(lum, lum > CREAM_CORE, 5), speck=4)


def capitals(pic, text, box, centre, size=None):
    """`text` set as the picture has it within `box` (as tall as its capitals there, or at `size`):
    how much of each pixel (UP times the page's) the letters cover, their colour, where they go
    (left, top, in those pixels), its letters' span across it, and the size it is set at"""
    l, t, r, b = box
    seen = cream_in(pic, box)
    rows = seen.sum(1)
    tall = np.flatnonzero(rows > 0.3 * rows.max())
    cols = np.flatnonzero((seen > 0.5).any(0))
    top, base, wide = t + tall.min(), t + tall.max() + 1, cols.max() + 1 - cols.min()
    # as tall (its capitals, top to foot), then as wide (spaced so), as the picture's
    H_, _ = coverage([("H", "figures", 100)])
    ht, hb, _, _ = extent(H_)
    size = size or (base - top) / ((hb - ht) / 100)
    C, _ = coverage([(text, "figures", size)])
    _, _, cl, cr = extent(C)
    tracking = (wide - (cr - cl)) / (len(text) - 1)
    # (set at UP times the size, for UP times the page's pixels)
    C, baseline = coverage([(text, "figures", size * UP)], tracking=tracking * UP)
    ct, cb, cl, cr = extent(C, 0.02)
    C = C[ct:cb, cl:cr]
    # in the picture's colours
    colour = np.zeros(C.shape + (3,)) + np.median(pic[t:b, l:r][seen > 0.9], 0)
    _, _, el, er = extent(C)
    x = int(round(centre * UP - (el + er) / 2))
    y = int(round(base * UP - (baseline - ct)))
    print("  %-24s %.1f px type, spaced %.1f, letters %d to %d down" % (text, size, tracking, top, base))
    return C, colour, (x, y), (el, er), size


def thinned(mask):
    """`mask` worn down to lines a pixel wide along the middles of its strokes, each still joined
    as it was (Zhang and Suen's thinning)"""
    img = mask.astype(np.uint8)
    while True:
        changed = False
        for step in (0, 1):
            p = np.pad(img, 1)
            p2, p3, p4, p5 = p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:]
            p6, p7, p8, p9 = p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]
            ring = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            around = sum(q.astype(int) for q in ring[:8])
            crossings = sum(((ring[i] == 0) & (ring[i + 1] == 1)).astype(int) for i in range(8))
            if step == 0:
                side = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                side = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            gone = (img == 1) & (around >= 2) & (around <= 6) & (crossings == 1) & side
            if gone.any():
                img = img.copy()
                img[gone] = 0
                changed = True
        if not changed:
            return img.astype(bool)


def disk(r):
    """a round brush reaching this many pixels from its middle"""
    n = int(np.ceil(r))
    yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
    return yy * yy + xx * xx <= r * r


def script(raw, box):
    """"RSVP", traced off the picture (`raw`, at its own size) where `box` is on the page: how much
    of each pixel (UP times the page's) its letters cover, their colours (the picture's own), and
    where they go (left, top; pixels of the page)"""
    l, t, r, b = box
    sx, sy = raw.width / W, raw.height / H
    w, h = (r - l) * UP, (b - t) * UP
    rgb = np.asarray(raw.resize((w, h), Image.BICUBIC, box=(l * sx, t * sy, r * sx, b * sy))).astype(float)
    v = rgb[..., 1] - rgb[..., 2]
    # its letters through and through: what is gold, whole within the box, and gold as the letters
    # are (not the deep yellow of a leaf beside them, with hardly any blue), in pieces of some
    # size; and every such piece of gold beside them, however small
    gold = v > GOLD_CORE
    lab, n = ndi.label(gold)
    ids = np.arange(1, n + 1)
    size, blue = ndi.sum(gold, lab, ids), ndi.mean(rgb[..., 2], lab, ids)
    edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]).tolist())
    letter = np.array([i not in edge and blue[i - 1] >= SCRIPT_BLUE for i in ids], bool)
    core = np.isin(lab, ids[letter & (size >= SCRIPT_SPECK * UP * UP)])
    while True:
        beside = np.unique(lab[ndi.binary_dilation(core, iterations=SCRIPT_NEAR * UP) & gold & ~core])
        beside = [i for i in beside if i and letter[i - 1]]
        if not beside:
            break
        core |= np.isin(lab, beside)
    # and out from them, along whatever is still more gold than sky (their hairlines, to their tips)
    reach = ndi.binary_propagation(core, mask=(v > SCRIPT_HAIRLINE) & ndi.binary_dilation(core, iterations=7 * UP))
    # how much of each point is letter: how far it is from the sky behind it towards the letters'
    # own colour (the nearest point well inside them: their edges in the picture are paler)
    sky, _ = spread(rgb, ~ndi.binary_dilation(reach, iterations=4 * UP), 5 * UP)
    inside = ndi.binary_erosion(core, iterations=SCRIPT_INSIDE * UP)
    _, (iy, ix) = ndi.distance_transform_edt(~inside, return_indices=True)
    soft = RSVP_COLOUR_SOFT * UP
    own = np.stack([ndi.gaussian_filter(rgb[iy, ix][..., c], soft) for c in range(3)], -1)
    d = own - sky
    A = np.clip(((rgb - sky) * d).sum(-1) / np.maximum((d * d).sum(-1), 1), 0, 1)
    A *= ndi.binary_dilation(reach, iterations=2 * UP)
    # drawn clean, four times finer (and brought down again, for smooth edges): softened, cut
    # where half covered, every stroke at least so wide along its middle, the corners where
    # strokes meet filled round
    k = 4
    a = ndi.gaussian_filter(A, EDGE_SOFT * UP)
    strokes = ndi.binary_propagation(a > 0.5, mask=a > STROKE_WEAK)
    middles = np.zeros((h * k, w * k), bool)
    ys, xs = np.nonzero(thinned(strokes))
    middles[ys * k + k // 2, xs * k + k // 2] = True
    drawn = ndi.gaussian_filter(resized(A, w * k, h * k, Image.BICUBIC), EDGE_SOFT * UP * k) > 0.5
    drawn |= ndi.binary_dilation(middles, structure=disk(STROKE_LEAST * UP * k))
    pad = int(np.ceil(JOIN_FILL * UP * k)) + 2
    drawn = ndi.binary_closing(np.pad(drawn, pad), structure=disk(JOIN_FILL * UP * k))[pad:-pad, pad:-pad]
    C = drawn.reshape(h, k, w, k).mean((1, 3))
    # (each stroke of the picture's is drawn as one whole piece: none broken, none run together)
    theirs, n_theirs = ndi.label(strokes)
    ours, n_ours = ndi.label(C > 0.5)
    both = (theirs > 0) & (ours > 0)
    pairs = set(zip(theirs[both].tolist(), ours[both].tolist()))
    if not (len(pairs) == n_theirs == n_ours == len({p for p, _ in pairs}) == len({q for _, q in pairs})):
        raise SystemExit("RSVP: drawn in %d pieces where the picture has %d strokes (%d meet): a stroke "
                         "is broken or two run together" % (n_ours, n_theirs, len(pairs)))
    print("  %-24s %d strokes, each whole, as the picture's" % ("RSVP", n_ours))
    return C, own, (l, t)


def button(pic):
    """the RSVP button (RGBA, UP times the page's pixels, PAD round it), where it goes (left, top,
    of the RGBA, in pixels of the page), the shape of its gold (its rim, sprigs and words, for the
    glint), and its frame's box on the page"""
    (l, t, r, b), words, band = RSVP_BUTTON
    rgb = pic[t:b, l:r]
    v = rgb[..., 1] - rgb[..., 2]
    C = keyed(v, v > GOLD_PALE)
    # its frame: the outline of its rim, smoothed, and made symmetric from its right half
    lab, n = ndi.label(C > 0.5)
    rim = lab == 1 + np.argmax(ndi.sum(np.ones_like(C), lab, range(1, n + 1)))
    shape = ndi.binary_fill_holes(ndi.binary_closing(rim, iterations=2))
    # (nothing above its top line or below its foot: no glow of the picture's beside them)
    lines = np.flatnonzero(shape.sum(1) > 0.6 * shape.sum(1).max())
    shape[:lines.min()], shape[lines.max() + 1:] = False, False
    # (and those two lines straight: wherever it is all but solid from one to the other, it is)
    span = slice(lines.min(), lines.max() + 1)
    shape[span, shape[span].mean(0) > 0.8] = True
    xs = np.flatnonzero(shape.any(0))
    centre = (xs.min() + xs.max()) / 2
    S = symmetric(ndi.gaussian_filter(shape.astype(float), 1.5), centre, "right")
    # (its rim and the plum within it, worked at four times the size it is drawn at, and brought
    # down: UP times the page's pixels)
    h, w = S.shape
    k = UP * 4
    big = resized(S, w * k, h * k) > 0.5
    inside = ndi.distance_transform_edt(big)
    down = lambda m: m.reshape(h * UP, 4, w * UP, 4).mean((1, 3))
    edge, fill = down(big & (inside <= RSVP_RIM * k)), down(big & (inside > RSVP_RIM * k))
    whole_ = edge + fill
    fill1 = fill.reshape(h, UP, w, UP).mean((1, 3))
    # the sprigs, drawn, the right one the left mirrored about the frame's middle
    tip, stem = SPRIG
    sprigs = 0
    for s, x0 in ((1, tip - l), (-1, 2 * (l + centre) - tip - l)):
        pen = Pen(w, h, x0, stem - t)
        sprig(pen, s)
        sprigs = np.maximum(sprigs, pen.coverage())
    # colours: the plum (row by row, clear of the rim, the sprigs and the words) and the gold
    plain = ndi.binary_erosion(fill1 > 0.99, iterations=6) & ~ndi.binary_dilation((C > 0.2), iterations=4)
    plum = resized(colours_of(rgb, plain.astype(float)), w * UP, h * UP)
    near = ndi.binary_dilation(rim, iterations=1) | (sprigs.reshape(h, UP, w, UP).max((1, 3)) > 0)
    gold_ = resized(colours_of(rgb, (near & (v > GOLD_RICH)).astype(float)), w * UP, h * UP)
    # its words, as the picture has them, centred in it
    bl, bt, br, bb = band
    W_, colour, (x, y), _, _ = capitals(pic, words, band, l + centre)
    word = np.zeros_like(edge)
    wc = np.zeros(edge.shape + (3,))
    x, y = x - l * UP, y - t * UP
    word[y:y + W_.shape[0], x:x + W_.shape[1]] = W_
    wc[y:y + W_.shape[0], x:x + W_.shape[1]] = colour
    # all together: its shadow, the plum, the rim, the sprigs, the words
    dy, soft, dark, tint = RSVP_BUTTON_SHADOW
    pad = lambda m: np.pad(m, PAD * UP)
    shadow = np.dstack([np.zeros(pad(whole_).shape + (3,)) + tint,
                        ndi.gaussian_filter(np.roll(pad(whole_), dy * UP, 0), soft * UP) * dark * 255])
    base = np.dstack([np.pad(plum, ((PAD * UP, PAD * UP), (PAD * UP, PAD * UP), (0, 0)), mode="edge"),
                      pad(whole_) * 255])
    rgba = layered(shadow, base, painted(edge, gold_, 0.6), painted(sprigs, gold_, 0.6), painted(word, wc, 1.0))
    ys = np.flatnonzero(shape.any(1))
    return rgba, (l - PAD, t - PAD), pad(np.clip(edge + sprigs + word, 0, 1)), \
        (l + xs.min(), t + ys.min(), xs.max() + 1 - xs.min(), ys.max() + 1 - ys.min())


def wording(folder):
    """the RSVP's pieces, top to bottom (each a dict of its RGBA, where it goes, the span its
    flower or words take across it, if it draws out from them, and whether it is swept in), and
    the button (RGBA, left, top, the shape of its gold, and its frame's box)"""
    raw = Image.open(os.path.join(folder, RSVP_PICTURE)).convert("RGB")
    pic = np.asarray(raw.resize((W, H), Image.LANCZOS)).astype(float)
    pieces, body = [], None
    for piece in RSVP_PIECES:
        if piece[0] == "ornament":
            _, name, box = piece
            C, colour, (x, y) = ornament(pic, name, box)
            if name == "lotus":
                line_gold = colour[DRAWN[name][1] * UP, 0]
            pieces.append({"rgba": painted(C, colour), "x": x - PAD, "y": y - PAD, "sweep": False,
                           "flower": flower_of(C, PAD * UP)})
            continue
        if piece[0] == "script":
            C, colour, (x, y) = script(raw, piece[1])
            pieces.append({"rgba": painted(C, colour, RSVP_SCRIPT_SHADOW), "x": x - PAD, "y": y - PAD,
                           "sweep": True, "flower": None})
            continue
        _, text, box, *lines = piece
        # (the lines of the invitation to reply all at the size of its first)
        C, colour, (x, y), (el, er), size = capitals(pic, text, box, RSVP_CENTRE, None if lines else body)
        body = body or (None if lines else size)
        rgba = painted(C, colour)
        flower = None
        X, Y = x - PAD * UP, y - PAD * UP
        if lines:
            # its lines either side, drawn as the ornaments' are, in the lotus's gold
            row, inner, outer = lines[0]
            top_ = int(row) - 6
            pen = Pen(2 * (outer + 4), 12, outer + 4, row - top_)
            for side in (-1, 1):
                mid = side * (inner + outer) / 2
                tapered(pen, mid, side * outer, ORNAMENT_LINE)
                tapered(pen, mid, side * inner, ORNAMENT_LINE)
            G = pen.coverage()
            gold_ = line_gold
            gx, gy = (RSVP_CENTRE - outer - 4) * UP, top_ * UP
            # both on one canvas (UP times the page's pixels), lines behind the letters
            left, top = min(gx, x), min(gy, y)
            right, foot = max(gx + G.shape[1], x + C.shape[1]), max(gy + G.shape[0], y + C.shape[0])
            both = np.zeros((foot - top, right - left))
            Cb = both.copy()
            Cb[y - top:y - top + C.shape[0], x - left:x - left + C.shape[1]] = C
            Gb = both.copy()
            Gb[gy - top:gy - top + G.shape[0], gx - left:gx - left + G.shape[1]] = G
            gc = np.zeros(both.shape + (3,)) + gold_
            cc = np.zeros(both.shape + (3,)) + colour[0, 0]
            rgba = layered(painted(Gb, gc), painted(Cb, cc))
            X, Y = left - PAD * UP, top - PAD * UP
            flower = (x - left + el + PAD * UP, x - left + er + PAD * UP)
        rgba, (x, y) = on_grid(rgba, X, Y)
        if flower:
            flower = [round((flower[0] + X % UP) / rgba.shape[1], 3), round((flower[1] + X % UP) / rgba.shape[1], 3)]
        pieces.append({"rgba": rgba, "x": x, "y": y, "sweep": False, "flower": flower})
    knob, (bx, by), shine, frame_box = button(pic)
    return pieces, (knob, bx, by, shine, frame_box)


def placed_over(back, rgba, x, y):
    """`rgba` laid over `back` (RGB, the whole page) with its top left at x, y"""
    h, w = rgba.shape[:2]
    out = back.copy()
    out[y:y + h, x:x + w] = over(back[y:y + h, x:x + w], rgba)
    return out


def load(folder, name):
    """A layer, at the page's size (any transparency kept clean as it is resized)."""
    im = Image.open(os.path.join(folder, name + ".webp")).convert("RGBA")
    return np.asarray(im.convert("RGBa").resize((W, H), Image.LANCZOS).convert("RGBA")).astype(float)


def spread(values, known, sigma):
    """`values` (H x W or H x W x C) where `known`, carried smoothly to the points around them."""
    k = known.astype(float)
    weight = ndi.gaussian_filter(k, sigma)
    if values.ndim == 2:
        return ndi.gaussian_filter(values * k, sigma) / np.maximum(weight, 1e-6), weight
    out = np.stack([ndi.gaussian_filter(values[..., c] * k, sigma) for c in range(values.shape[2])], -1)
    return out / np.maximum(weight, 1e-6)[..., None], weight


def terrace(folder):
    """The terrace lifted off its checkerboard, with clean edges (at its own size, then the page's)."""
    rgb = np.asarray(Image.open(os.path.join(folder, "terrace.webp")).convert("RGB")).astype(float)
    sat = rgb.max(2) - rgb.min(2)
    grey = sat <= TERRACE_GREY
    # grey specks inside the stone are the stone's
    lab, n = ndi.label(grey)
    sizes = ndi.sum(grey, lab, range(1, n + 1))
    grey &= np.isin(lab, 1 + np.flatnonzero(sizes >= CHECKER_SPECK))
    inside = ndi.distance_transform_edt(~grey)
    solid = inside > TERRACE_EDGE
    # along the edges: as coloured as the terrace beside it → solid; as grey as the board → clear
    own_sat, weight = spread(sat, solid, 6)
    own_sat = np.where(weight > 1e-4, own_sat, np.median(sat[solid]))
    share = np.where(solid, 1.0, np.clip(sat / np.maximum(own_sat, 8), 0, 1))
    share[grey] = 0
    lo, hi = TERRACE_SHARE
    alpha = np.where(solid, 1.0, np.clip((share - lo) / (hi - lo), 0, 1))
    # drop specks on the board
    lab, n = ndi.label(alpha > 0.05)
    sizes = ndi.sum(alpha > 0.05, lab, range(1, n + 1))
    alpha *= np.isin(lab, 1 + np.flatnonzero(sizes >= TERRACE_SPECK))
    # the edges' own colour: what is left once the board's share is taken away
    board, _ = spread(rgb, grey, 2)
    own, _ = spread(rgb, solid, 2)
    a = share[..., None]
    lifted = np.where(a > 0.15, (rgb - (1 - a) * board) / np.maximum(a, 1e-6), own)
    colour = np.where(solid[..., None], rgb, np.clip(lifted, 0, 255))
    out = np.dstack([colour, alpha * 255])
    im = Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBA")
    return np.asarray(im.convert("RGBa").resize((W, H), Image.LANCZOS).convert("RGBA")).astype(float)


def over(back, layer):
    """`layer` (RGBA) laid over `back` (RGB)."""
    a = layer[..., 3:] / 255
    return back * (1 - a) + layer[..., :3] * a


def sun(reference, below, flowers):
    """The sun behind the leaves and its glow over them (two RGBA layers), shaped after the
    reference: how much the glow lightens the sky there, ring by ring out from the sun, fitted."""
    yy, xx = np.mgrid[:H, :W]
    r = np.hypot(xx - SUN[0], yy - SUN[1])
    tint = np.clip(r / 160, 0, 1)
    tint = tint * tint * (3 - 2 * tint)
    colour = np.array(SUN_HEART) * (1 - tint[..., None]) + np.array(SUN_GLOW) * tint[..., None]
    clear = (flowers[..., 3] < 5) & (yy < 900)
    rings, shares = [], []
    for r0 in range(0, SUN_REACH, 20):
        m = clear & (r >= r0) & (r < r0 + 20)
        if m.sum() < 40:
            continue
        c, b, t = colour[m], below[m], reference[m]
        share = np.sum((t - b) * (c - b)) / max(np.sum((c - b) ** 2), 1e-6)
        rings.append(r0 + 10)
        shares.append(np.clip(share, 0, 1))
    glow = lambda r, a, s, p: a * np.exp(-((r / s) ** p))
    (a, s, p), _ = curve_fit(glow, rings, shares, p0=(0.9, 150, 1.5), bounds=((0, 20, 0.5), (1, 600, 4)))
    print("sun glow: %.2f at its heart, falling to a third by %.0f px" % (a, s * (np.log(3) ** (1 / p))))
    share = glow(r, a, s, p) * np.clip(1 - (r - SUN_REACH * 0.8) / (SUN_REACH * 0.2), 0, 1)
    # the rays (over the leaves only)
    angle = np.degrees(np.arctan2(yy - SUN[1], xx - SUN[0]))
    rays = sum(k * np.exp(-0.5 * ((angle - d) / w) ** 2) for d, w, k in SUN_RAYS)
    near, far = SUN_RAY_REACH
    reach = np.clip((r - near) / near, 0, 1) * np.clip(1 - (r - near) / (far - near), 0, 1) ** 1.5
    rays = SUN_RAY_STRENGTH * rays * reach
    front = SUN_OVER_LEAVES * share
    behind = (share - front) / np.maximum(1 - front, 1e-6)
    size, strength = SUN_BLAZE
    blaze = strength * np.exp(-0.5 * (r / size) ** 2)
    front = 1 - (1 - front) * (1 - rays) * (1 - blaze)
    to_layer = lambda share: np.dstack([colour, np.clip(share, 0, 1) * 255])
    return to_layer(behind), to_layer(front)


# nothing moves this near the wording (pixels), so the moving page, which is drawn without it,
# never covers it
WORDING_CLEAR = 30


def living(page, lake, stone, flowers, words):
    """The page as it rests without the glow (what the shader draws from) and the map of what
    moves on it (H x W x 3, 0-1: r the lake, g the flowers, b the lotus in the bowl), kept clear
    of the wording (`words`, where it is)."""
    yy, xx = np.mgrid[:H, :W]
    solid = lambda layer: layer[..., 3] > 127
    in_front = solid(stone) | solid(flowers)
    # the lake: below its shore, not behind the terrace or the flowers, and calm right beside them
    water = solid(lake) & (yy >= LAKE_SHORE)
    near, far = LAKE_CLEAR
    clear = np.clip((ndi.distance_transform_edt(~in_front) - near) / (far - near), 0, 1)
    calm = np.clip((yy - LAKE_SHORE) / LAKE_SHORE_CALM, 0, 1)
    lake_moves = ndi.gaussian_filter((water & ~in_front) * clear * calm, 1.5)
    # the flowers: swaying the more the farther from what holds them
    bloom = ndi.binary_opening(solid(flowers), iterations=1)
    held = np.zeros((H, W), bool)
    held[:6], held[-6:], held[:, :6], held[:, -6:] = True, True, True, True
    held |= solid(stone) & (yy > LEDGE_TOP)
    reach = np.clip(ndi.distance_transform_edt(~held) / FLOWERS_REACH, FLOWERS_LEAST, 1)
    over_sky, over_stone = FLOWERS_HALO
    halo = (ndi.binary_dilation(bloom, iterations=over_sky) & ~solid(stone)) | ndi.binary_dilation(bloom, iterations=over_stone)
    halo = ndi.gaussian_filter(halo.astype(float), 3)
    _, (iy, ix) = ndi.distance_transform_edt(~bloom, return_indices=True)
    sway = np.clip(halo * reach[iy, ix], 0, 1)
    # the lotus and the petals floating in the bowl (pink, on its water)
    l, t, r, b = BOWL_WATER
    rgb = page
    pink = (rgb[..., 0] > rgb[..., 1] + 40) & (rgb[..., 2] > rgb[..., 1] + 10)
    bowl = np.zeros((H, W), bool)
    bowl[t:b, l:r] = pink[t:b, l:r]
    bowl = ndi.gaussian_filter(ndi.binary_dilation(ndi.binary_opening(bowl), iterations=2).astype(float), 1.5)
    clear = ndi.binary_dilation(words, iterations=WORDING_CLEAR)
    still = np.clip(ndi.gaussian_filter(clear.astype(float), 4) * 2, 0, 1)
    still[clear] = 1
    return np.dstack([lake_moves, sway, np.clip(bowl, 0, 1)]) * (1 - still[..., None])


def main(folder):
    reference = np.asarray(Image.open(os.path.join(folder, "reference.webp")).convert("RGB")
                           .resize((W, H), Image.LANCZOS)).astype(float)
    sky = load(folder, "sky")[..., :3]
    lake = load(folder, "lake")
    stone = terrace(folder)
    flowers = load(folder, "flowers")
    below = over(over(sky, lake), stone)
    behind, front = sun(reference, below, flowers)
    layers = (("lake", lake), ("terrace", stone), ("sun", behind), ("flowers", flowers), ("glow", front))
    # the RSVP on the sky, and its button over it all
    pieces, (knob, bx, by, gold, (fx, fy, fw, fh)) = wording(folder)
    words = np.zeros((H, W), bool)
    page = sky.copy()
    # (each drawn at UP times the page's pixels, laid on it at its own)
    for piece in pieces:
        rgba, x, y = coarser(piece["rgba"]), piece["x"], piece["y"]
        page = placed_over(page, rgba, x, y)
        words[y:y + rgba.shape[0], x:x + rgba.shape[1]] |= rgba[..., 3] > 5
    for _, layer in layers:
        page = over(page, layer)
    small = coarser(knob)
    page = placed_over(page, small, bx, by)
    words[by:by + small.shape[0], bx:bx + small.shape[1]] |= small[..., 3] > 5
    covered = (flowers[..., 3] > 25) & words
    print("the RSVP %s the flowers" % ("is clear of" if not covered.any() else "touches (%d px)" % covered.sum()))

    frac = lambda x, y, w, h: {"x": round(x / W, 5), "y": round(y / H, 5), "w": round(w / W, 5), "h": round(h / H, 5)}
    for f in os.listdir(ASSETS):
        if f.startswith("lakeside-text-"):
            os.remove(os.path.join(ASSETS, f))
    lines = []
    for i, piece in enumerate(pieces):
        rgba, x, y = piece["rgba"], piece["x"], piece["y"]
        fn = "lakeside-text-%d.webp" % (i + 1)
        Image.fromarray(np.clip(rgba + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, fn), "WEBP", quality=94, method=6)
        lines.append({"file": fn, **frac(x, y, rgba.shape[1] / UP, rgba.shape[0] / UP),
                      **({"flower": piece["flower"]} if piece["flower"] else {}), **({"sweep": True} if piece["sweep"] else {})})
    Image.fromarray(np.clip(knob + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
        os.path.join(ASSETS, "lakeside-rsvp.webp"), "WEBP", quality=94, method=6)
    for fn, soft, more in (("lakeside-rsvp-shine.webp", 0.6, 1), ("lakeside-rsvp-shine-glow.webp", 5, 1.7)):
        shine = np.full(knob.shape, 255.0)
        shine[..., 3] = np.clip(ndi.gaussian_filter(gold, soft * UP) * more, 0, 1) * 255
        Image.fromarray(shine.astype(np.uint8), "RGBA").save(os.path.join(ASSETS, fn), "WEBP", quality=88, method=6)
    json.dump({"lines": lines,
               "button": {"file": "lakeside-rsvp.webp", **frac(bx, by, knob.shape[1] / UP, knob.shape[0] / UP)},
               "link": frac(fx, fy, fw, fh)},
              open(os.path.join(ASSETS, "lakeside-text.json"), "w"), indent=1)

    Image.fromarray(np.clip(sky + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "lakeside-backdrop.webp"), "WEBP", quality=90, method=6)
    Image.fromarray(np.clip(page + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "lakeside.webp"), "WEBP", quality=90, method=6)
    layout = []
    for name, layer in layers:
        layer[..., 3][layer[..., 3] < 2] = 0   # not even a trace
        seen = np.argwhere(layer[..., 3] > 0)
        (t, l), (b, r) = seen.min(0), seen.max(0) + 1
        fn = "lakeside-%s.webp" % name
        Image.fromarray(np.clip(layer[t:b, l:r] + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, fn), "WEBP", quality=92, method=6)
        layout.append({"name": name, "file": fn, "x": round(l / W, 5), "y": round(t / H, 5),
                       "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)})
        print(fn, "at", (l, t), "size", (r - l, b - t))
    # what moves at rest, drawn over all but the glow
    rest = sky
    for name, layer in layers:
        if name != "glow":
            rest = over(rest, layer)
    moves = living(rest, lake, stone, flowers, words)
    Image.fromarray(np.clip(rest + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "lakeside-living.webp"), "WEBP", quality=92, method=6)
    Image.fromarray(np.clip(moves * 255 + 0.5, 0, 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS).save(
        os.path.join(ASSETS, "lakeside-living-map.png"), optimize=True)
    print("moving: the lake %.0f%%, the flowers %.0f%%, the bowl %.1f%% of the page" % tuple(
        100 * (moves[..., c] > 0.05).mean() for c in range(3)))
    json.dump({"layers": layout,
               "living": {"file": "lakeside-living.webp", "map": "lakeside-living-map.png", "x": 0, "y": 0, "w": 1, "h": 1},
               "sun": {"x": round(SUN[0] / W, 5), "y": round(SUN[1] / H, 5)}},
              open(os.path.join(ASSETS, "lakeside-layers.json"), "w"), indent=1)
    motion = os.environ.get("LAKESIDE_MOTION")
    if motion:
        tint = np.array([[80, 140, 255], [60, 255, 90], [255, 40, 40]], float)
        show = rest * (1 - 0.65 * moves.max(-1, keepdims=True)) + 0.65 * (moves @ tint) / np.maximum(moves.sum(-1, keepdims=True), 1e-6) * moves.max(-1, keepdims=True)
        Image.fromarray(np.clip(show, 0, 255).astype(np.uint8)).resize((W // 2, H // 2)).save(motion)

    preview = os.environ.get("LAKESIDE_PREVIEW")
    if preview:
        both = np.concatenate([reference, np.full((H, 20, 3), 255.0), page], 1)
        Image.fromarray(np.clip(both, 0, 255).astype(np.uint8)).resize(((2 * W + 20) // 2, H // 2)).save(preview)


if __name__ == "__main__":
    main(sys.argv[1])
