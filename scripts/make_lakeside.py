"""Builds the lakeside page (the sixth, after the venue) in layers, from the hand-made layers for
it, so each part of it can move on its own.

Run from the project root:  python3 scripts/make_lakeside.py <folder>   (needs numpy, scipy +
Pillow), where <folder> holds reference.webp (the picture the page follows), sky.webp (the sky
alone, over the far hills and the water), lake.webp (the palace across the lake, the hills and
the water, with transparency), terrace.webp (the pillar, the railing, the steps, the floor and
the golden bowl, on a checkerboard) and flowers.webp (the flowering vines framing it all, with
transparency). Set LAKESIDE_PREVIEW to a .png path for the reference beside the page put
together from its layers, and LAKESIDE_MOTION to a .png path for what moves (the water tinted
blue, the flowers green, the lotus in the bowl red).

Back to front the page is: the sky; the lake; the terrace; the sun, low in the top left behind
the leaves; the flowers; and the glow of that sun, with its rays, falling over the leaves.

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
from PIL import Image
from scipy import ndimage as ndi
from scipy.optimize import curve_fit

from make_textures import ASSETS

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


def living(page, lake, stone, flowers):
    """The page as it rests without the glow (what the shader draws from) and the map of what
    moves on it (H x W x 3, 0-1: r the lake, g the flowers, b the lotus in the bowl)."""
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
    return np.dstack([lake_moves, sway, np.clip(bowl, 0, 1)])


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
    page = sky
    for _, layer in layers:
        page = over(page, layer)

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
    moves = living(rest, lake, stone, flowers)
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
