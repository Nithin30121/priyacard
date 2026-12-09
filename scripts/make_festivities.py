"""Builds the festivities page (the fourth, "Wedding Festivities") in layers, from its picture
and the hand-made layers for it, so each part of it can move on its own.

Run from the project root:  python3 scripts/make_festivities.py <folder>   (needs numpy, scipy +
Pillow), where <folder> holds reference.webp (the picture), sky.webp (its sky alone) and
couple.webp (Radha and Krishna, with transparency). Set FESTIVITIES_PREVIEW to a .png path for a
strip of the layers, and FESTIVITIES_ERRORS to a .npy path for how far the layers put back
together are from the picture, point by point.
"""
import json
import os
import sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from make_textures import ASSETS, hsv, smooth_fill


# The festivities page in layers (pixels of its picture, 1125 x 2000, by eye). Back to front, over
# the sky and its wording: the pillar with its flowering vines and the steps at its foot; the
# pond; the lotus on the ledge; Krishna; the swan; the lotus on the water; Radha; and, nearest of
# all, the flowers out of focus in the two bottom corners
FESTIVITIES_LAYERS = ("pillar", "water", "ledge", "krishna", "swan", "lotus", "radha", "near")
# where the pond meets the stone: the foot of the courses under the ledge, then of the low step
# Krishna's foot rests on, then of the wall behind the swan
FESTIVITIES_WATERLINE = [(0, 1736), (613, 1736), (615, 1757), (860, 1759), (1000, 1760), (1125, 1764)]
# the steps and the pillar where Radha and Krishna hide them: the ledge (left of the low step its
# top, right of it the top of the step Krishna sits on) and the column behind him
FESTIVITIES_LEDGE_TOP = 1628
FESTIVITIES_STEP_TOP = (680, 1600)  # from this x on, this top
FESTIVITIES_COLUMN = 1066           # the column's left side, below the capital
# how far the steps go on under the water (pixels): unseen at rest, but there when the pond and
# the steps move apart
FESTIVITIES_UNDERWATER = 100
# and how far the vines go on above the top of the picture (pixels), for when the pillar drops
# into place as the page arrives
FESTIVITIES_ABOVE = 110
# the wording on the sky (left, top, right, bottom)
FESTIVITIES_WORDING = ((60, 40, 720, 395), (60, 395, 905, 1095))
# its pieces, top to bottom (rows, in pixels; a mark goes with the one its middle is in): the
# ornament, "Wedding", "Festivities", the ornament; then each event and the divider under it
FESTIVITIES_TEXT_ROWS = ((40, 120), (120, 235), (235, 341), (341, 400), (400, 538), (538, 578), (578, 705),
                         (705, 742), (742, 862), (862, 902), (902, 1040), (1040, 1085))
# the ornaments and the dividers between the events (rows, as above), each with a flower at its
# middle
FESTIVITIES_FLOWERED = (0, 3, 5, 7, 9, 11)
# the events' pictures (the turmeric, the mehendi pattern, the drum, the mandap), each with the
# piece of the wording it goes with: cut whole, as their shadows are darker than the sky (light
# added to the sky can't make them)
FESTIVITIES_ICONS = (((100, 405, 292, 540), 4), ((135, 560, 292, 715), 6), ((120, 730, 308, 885), 8),
                     ((115, 880, 325, 1050), 10))
FESTIVITIES_SWAN = (990, 1640, 1125, 1812)
# a point on each lotus: the three on the ledge; then on the water the one at the ledge's foot
# with its pads, the large one in front of the low step, and the two little flowers
FESTIVITIES_LEDGE_LOTUS = ((437, 1638), (402, 1643), (665, 1635))
FESTIVITIES_LOTUS = ((557, 1722), (525, 1742), (590, 1742), (645, 1785), (866, 1767), (871, 1950))
# the flowers out of focus in the bottom corners (left, top, right, bottom), a point on each, and
# how far down Radha's skirt goes behind those on the left
FESTIVITIES_NEAR = ((0, 1650, 210, 2000), (890, 1840, 1125, 2000))
FESTIVITIES_NEAR_SEEDS = ((40, 1950), (990, 1905), (1100, 1960))
FESTIVITIES_HEM = 1925


def make_festivities(src, preview=None):
    """Makes the festivities page's layers from the folder `src`: reference.webp, the picture;
    sky.webp, its sky alone; couple.webp, Radha and Krishna with transparency (each 1125 x 2000,
    laid over the picture). Every colour is the picture's own. The couple fits the picture exactly;
    the hand-made pillar, pond and lotus are a different drawing from it, so those are cut from the
    picture instead.
      festivities.webp              the picture (the page's blurred surround)
      festivities-backdrop.webp     the sky alone: where things hide it the sky layer's own, in the
                                    picture's colours (behind the wording, smooth)
      festivities-<layer>.webp      each layer, trimmed to what it shows; where each sits, back to
                                    front, in festivities-layers.json
      festivities-text-N.webp       the wording, piece by piece (with the faint shadow under its
                                    letters), and festivities-icon-N.webp, the events' pictures;
                                    where each sits, and the piece each picture goes with, in
                                    festivities-text.json
    What each layer hides is there behind it, carried on smoothly from what is seen of it (the
    ledge behind Radha repeated along, the column behind Krishna carried straight down), unseen
    until they move apart."""
    P = np.asarray(Image.open(os.path.join(src, "reference.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = P.shape
    g = ndi.gaussian_filter
    yy, xx = np.mgrid[0:H, 0:W]
    h, s_, v = hsv(P / 255)
    lum = P.mean(-1)
    sky_layer = np.asarray(Image.open(os.path.join(src, "sky.webp")).convert("RGB").resize((W, H))).astype(np.float32)
    cou = np.asarray(Image.open(os.path.join(src, "couple.webp")).convert("RGBA").resize((W, H))).astype(np.float32)
    Ac = np.where(cou[..., 3] < 8, 0, cou[..., 3] / 255)

    # Radha (on the left) and Krishna
    lab, _ = ndi.label(Ac > 0.02)
    left = [i + 1 for i, sl in enumerate(ndi.find_objects(lab)) if (sl[1].start + sl[1].stop) / 2 < W / 2]
    hers = np.isin(lab, left)

    # the sky: where it surely is (smooth, like the sky layer, in large stretches); the sky layer
    # in the picture's colours (their difference carried in from the open sky and smoothed
    # broadly), and the sky without its stars; and what stands in front of it
    mu = ndi.uniform_filter(lum, 9)
    grain = np.sqrt(np.maximum(ndi.uniform_filter(lum ** 2, 9) - mu ** 2, 0))
    sure = (grain < 4) & (np.abs(P - sky_layer).mean(-1) < 14) & ~ndi.binary_dilation(Ac > 0.02, iterations=6)
    sure = ndi.binary_erosion(sure, iterations=2)
    lab, n = ndi.label(sure)
    sure = np.isin(lab, np.flatnonzero(ndi.sum(sure, lab, range(1, n + 1)) >= 3000) + 1)
    sky = np.clip(sky_layer + g(smooth_fill(P - sky_layer, sure.astype(np.float32)), (30, 30, 0)), 0, 255)
    plain = smooth_fill(P, sure.astype(np.float32))
    obj = np.clip((g(np.sqrt(((P - sky) ** 2).sum(-1)), 0.7) - 12) / 26, 0, 1)

    # the wording's letters: brighter than the sky just around them, cream and gold (not the
    # flowers' leaves and petals reaching in), and not the specks of starlight on their own
    box = np.zeros((H, W), bool)
    for l, t, r, b in FESTIVITIES_WORDING:
        box[t:b, l:r] = True
    lift = lum - ndi.median_filter(lum, size=41)
    letter = ndi.binary_opening(lift > 14, iterations=1) & box
    lab, n = ndi.label(letter)
    letter &= np.isin(lab, np.flatnonzero(ndi.sum(letter, lab, range(1, n + 1)) >= 8) + 1)
    letter = ndi.binary_propagation(letter, mask=((lift > 5) | (obj > 0.3)) & box)
    # (judged by their bright parts: thin strokes' edges take on the sky's purple)
    lab, n = ndi.label(letter)
    vine = (s_ > 0.3) & (((h > 65) & (h < 200)) | (h > 300) | (h < 10))
    bright = v > 0.45
    share = ndi.sum(vine & bright, lab, range(1, n + 1)) / np.maximum(ndi.sum(bright, lab, range(1, n + 1)), 1)
    letter &= ~np.isin(lab, np.flatnonzero(share > 0.3) + 1)
    lab, n = ndi.label(ndi.binary_dilation(letter, iterations=12))
    letter &= ~np.isin(lab, np.flatnonzero(ndi.sum(letter, lab, range(1, n + 1)) < 60) + 1)
    # the events' pictures, each whole (holes and all filled), softly at its edges
    over_plain = np.clip((g(np.sqrt(((P - plain) ** 2).sum(-1)), 0.7) - 12) / 26, 0, 1)
    icon_a = np.zeros((H, W), np.float32)
    for (l, t, r, b), _ in FESTIVITIES_ICONS:
        sub = over_plain[t:b, l:r]
        solid = ndi.binary_fill_holes(ndi.binary_closing(sub > 0.5, iterations=3))
        lab, n = ndi.label(solid)
        solid = np.isin(lab, np.flatnonzero(ndi.sum(solid, lab, range(1, n + 1)) >= 200) + 1)
        icon_a[t:b, l:r] = np.maximum(sub * ndi.binary_dilation(solid, iterations=4), solid)
    letter &= ~(icon_a > 0.02)
    mark = (ndi.distance_transform_edt(~letter) < 18) & box & ~(icon_a > 0.5)

    # the pond: everything below the waterline
    line = Image.new("L", (W, H), 0)
    ImageDraw.Draw(line).polygon(FESTIVITIES_WATERLINE + [(W, H), (0, H)], fill=255)
    water_a = np.clip(g(np.asarray(line).astype(np.float32) / 255, 0.6), 0, 1)
    water = water_a > 0.5

    # the swan: white, in its corner, down to where it sits on the water (its reflection stays in
    # the pond), with its orange beak; holes (its eye) filled
    l, t, r, b = FESTIVITIES_SWAN
    inbox = np.zeros((H, W), bool)
    inbox[t:b, l:r] = True
    white = (v > 0.55) & (s_ < 0.3)
    beak = ((h < 45) | (h > 345)) & (s_ > 0.45) & (v > 0.35)
    swan = ndi.binary_opening((white | beak) & inbox & (Ac < 0.5), iterations=1)
    lab, n = ndi.label(ndi.binary_closing(swan, iterations=3))
    swan = lab == np.argmax(ndi.sum(swan, lab, range(1, n + 1))) + 1
    swan = ndi.binary_fill_holes(ndi.binary_closing(swan, iterations=4))

    # the lotus: pink petals and olive pads, each flower with its pads, found from a point on it
    petal = ((h > 300) | (h < 12)) & (s_ > 0.3) & (v > 0.45)
    pad = (h > 35) & (h < 120) & (s_ > 0.18) & (v > 0.22)
    lot = ndi.binary_closing(ndi.binary_opening((petal | pad) & (Ac < 0.5) & ~swan, iterations=1), iterations=2)
    lab, _ = ndi.label(lot)
    on_ledge = ndi.binary_fill_holes(np.isin(lab, [lab[y, x] for x, y in FESTIVITIES_LEDGE_LOTUS if lab[y, x]]))
    lot = ndi.binary_fill_holes(np.isin(lab, [lab[y, x] for x, y in FESTIVITIES_LOTUS if lab[y, x]]))
    lot |= on_ledge   # (all of them, until the layers are made)

    # the water as it would be without anything on it (from what is seen of it), and the flowers
    # out of focus in the corners: what differs from it there, found from a point on each. On the
    # left above the hem of Radha's skirt, they are what was cut out of her
    seen_water = water & (Ac < 0.02) & ~ndi.binary_dilation(lot | swan, iterations=3)
    zone = np.zeros((H, W), bool)
    for l, t, r, b in FESTIVITIES_NEAR:
        zone[t:b, l:r] = True
    seen_water &= ~zone
    still = smooth_fill(P, seen_water.astype(np.float32))
    a_w = np.clip((g(np.sqrt(((P - still) ** 2).sum(-1)), 1) - 8) / 40, 0, 1)
    behind_her = zone & (xx < W / 2) & (yy < FESTIVITIES_HEM)
    blob = (a_w > 0.25) & zone & ~behind_her & (Ac < 0.5)
    lab, _ = ndi.label(blob)
    blob = np.isin(lab, [lab[y, x] for x, y in FESTIVITIES_NEAR_SEEDS if lab[y, x]])
    near_a = np.maximum(a_w * ndi.binary_dilation(blob, iterations=6), ndi.binary_fill_holes(blob)) * zone * ~behind_her
    near_a = np.maximum(near_a, (1 - Ac) * behind_her)
    near_a[near_a < 0.02] = 0

    # the pillar, its vines and the steps: whatever else stands in front of the sky, above the pond
    # (but not starlight); and where the others hide them, the steps and the column behind
    lab, n = ndi.label(obj > 0.3)
    speck = np.isin(lab, np.flatnonzero(ndi.sum(obj > 0.3, lab, range(1, n + 1)) < 80) + 1)
    speck &= ~ndi.binary_dilation((obj > 0.3) & ~speck, iterations=10)
    front = (Ac > 0.02) | swan | lot | (near_a > 0)
    words = ndi.binary_dilation(mark | (icon_a > 0.02), iterations=2)
    loose = obj * (~water & ~words & ~ndi.binary_dilation(speck, iterations=2) & ~front)
    step_top = np.where(xx < FESTIVITIES_STEP_TOP[0], FESTIVITIES_LEDGE_TOP, FESTIVITIES_STEP_TOP[1])
    structure = (~water & (yy >= step_top)) | ((xx >= FESTIVITIES_COLUMN) & (yy < step_top))
    # (the light along Radha's and Krishna's outlines, just past where they were cut, goes with
    # them: by Radha all of it off the steps, by Krishna what is not the vines' leaves and petals)
    vine = (s_ > 0.3) & (((h > 65) & (h < 200)) | (h > 300) | (h < 10))
    by_her = ndi.distance_transform_edt(~(Ac * hers > 0.02)) < 40
    by_him = ndi.distance_transform_edt(~(Ac * ~hers > 0.02)) < 14
    rim_her = (loose > 0) & ~structure & by_her & (xx < W / 2)
    rim_him = (loose > 0) & ~structure & ~vine & by_him & (xx >= W / 2)
    pil_seen = loose * ~(rim_her | rim_him)
    # (and not what is left on its own, well apart from it: right by Radha or Krishna, that is
    # theirs; elsewhere, such as a speck by the wording, it stays in the sky)
    lab, n = ndi.label(ndi.binary_dilation(pil_seen > 0.02, iterations=3))
    apart = np.isin(lab, np.flatnonzero(ndi.sum(pil_seen, lab, range(1, n + 1)) < 400) + 1) & (pil_seen > 0)
    rim_her |= apart & by_her & (xx < W / 2)
    rim_him |= apart & by_him & (xx >= W / 2)
    pil_seen = pil_seen * ~apart
    pil_a = np.maximum(pil_seen, (front & structure).astype(np.float32))
    pil_rgb = smooth_fill(P, (pil_seen > 0.9).astype(np.float32))
    # (the column carried straight down from where it is last seen above Krishna; the ledge behind
    # Radha repeated along from what is seen of it, back and forth)
    hidden = front & structure
    for x in range(FESTIVITIES_COLUMN, W):
        ys = np.flatnonzero(hidden[:FESTIVITIES_STEP_TOP[1], x])
        if not len(ys):
            continue
        top = ys[0]
        pil_rgb[ys, x] = P[max(top - 12, 0):top, x].mean(0)
    # (the steps' courses run across: where something hides a stretch of a row of them, that row
    # goes on from the longer of the stretches seen beside it, back and forth, so the courses and
    # their joints carry on behind)
    seen = (pil_seen > 0.9) & ~front
    for y in range(FESTIVITIES_STEP_TOP[1], int(np.max(np.argmax(water, 0)))):
        hid, vis = hidden[y], seen[y]
        x = 0
        while x < W:
            if not hid[x]:
                x += 1
                continue
            a = x
            while x < W and hid[x]:
                x += 1
            b = x
            c = a
            while c > 0 and vis[c - 1]:
                c -= 1
            e = b
            while e < W and vis[e]:
                e += 1
            L, R = a - c, e - b
            if max(L, R) < 6:
                continue
            run = np.arange(a, b)
            if L >= R:
                t = (run - a) % (2 * L)
                src = np.where(t < L, a - 1 - t, c + t - L)
            else:
                t = (b - 1 - run) % (2 * R)
                src = np.where(t < R, b + t, e - 1 - (t - R))
            pil_rgb[y, a:b] = P[y, src]
    ledge = (yy >= FESTIVITIES_LEDGE_TOP - 30) & ~water & (xx < 400)
    t_ = (400 - xx) % 420
    src_x = np.where(ledge, 400 + np.where(t_ <= 210, t_, 420 - t_), xx)
    pil_rgb[ledge] = pil_rgb[yy[ledge], src_x[ledge]]
    pil_a[ledge] = np.maximum(pil_a, pil_a[yy, src_x])[ledge]
    pil_a[ledge & (yy >= FESTIVITIES_LEDGE_TOP)] = 1
    # (and the steps going on under the water, as if seen through it: what is just above the
    # waterline, upside down and darker)
    top_of_water = np.argmax(water, 0)
    below = yy - top_of_water[None, :]
    under = water & (below < FESTIVITIES_UNDERWATER)
    src_y = np.clip(2 * top_of_water[None, :] - 1 - yy, 0, H - 1)
    pil_rgb[under] = pil_rgb[src_y[under], xx[under]] * 0.55
    pil_a[under] = 1

    # Radha's skirt behind the flowers on the left, carried on from what is seen of her
    radha_a = np.maximum(Ac * hers, loose * rim_her)
    radha_rgb = smooth_fill(P, ((radha_a > 0.98) & ~behind_her).astype(np.float32))
    soft_her = np.clip(g(behind_her.astype(np.float32), 0.7), 0, 1)
    radha_a = np.maximum(radha_a, soft_her)

    # the pond where things hide it, carried on from what is seen of it; behind Radha only its dark
    # water (not the gold of her hem caught in it)
    pond = smooth_fill(P, seen_water.astype(np.float32))
    dark = smooth_fill(P, (seen_water & (lum < 60)).astype(np.float32))
    by_left = np.clip((560 - xx) / 60, 0, 1)[..., None]
    pond = pond * (1 - by_left) + dark * by_left

    layers = {
        "pillar": [pil_rgb, pil_a],
        "water": [pond, water_a],
        "krishna": [P.copy(), np.maximum(Ac * ~hers, loose * rim_him)],
        "swan": [P.copy(), np.clip(g(swan.astype(np.float32), 0.6), 0, 1)],
        "ledge": [P.copy(), np.clip(g(on_ledge.astype(np.float32), 0.6), 0, 1)],
        "lotus": [P.copy(), np.clip(g((lot & ~on_ledge).astype(np.float32), 0.6), 0, 1)],
        "radha": [radha_rgb, radha_a],
        "near": [P.copy(), near_a],
    }

    # the backdrop: the picture where nothing is in front of the sky; behind things the sky
    # layer's own, and behind the wording the sky without its stars
    cover = 1 - np.prod([1 - a for _, a in layers.values()], 0)
    hide = np.clip(g(ndi.binary_dilation(cover > 0.02, iterations=3).astype(np.float32), 1.5), 0, 1)[..., None]
    back = P * (1 - hide) + sky * hide
    hush = np.clip(g(ndi.binary_dilation(mark | (icon_a > 0.02), iterations=2).astype(np.float32), 1.5), 0, 1)[..., None]
    back = back * (1 - hush) + plain * hush
    def needed(over, grain=1.5):
        """how little of something over `over` is needed to make the picture (none where they
        differ by no more than `grain`)"""
        diff = P - over
        need = np.where(diff > 0, diff / np.maximum(255 - over, 1), -diff / np.maximum(over, 1)).max(-1)
        return need * np.clip((np.abs(diff).max(-1) - grain) / (2 * grain), 0, 1)

    # the wording over it, as it is (the faint shadow under its letters too, which light added to
    # the sky couldn't make): as much of it as is needed over the sky, the events' pictures whole
    word_a = np.maximum(needed(back, 3) * mark, icon_a)
    word_a[word_a < 0.01] = 0
    wa = word_a[..., None]
    word_rgb = np.clip(np.where(wa > 0, (P - (1 - wa) * back) / np.maximum(wa, 1e-3), back), 0, 255)
    B = back * (1 - wa) + word_rgb * wa

    # each layer, back to front: where nothing is in front of it, the colours that make the
    # picture over what is behind it (so the sky, or whatever, isn't mixed into its soft edges),
    # and just round it as much of it as that needs; where something is in front, what it would
    # be (carried on from what is seen of it)
    names = list(FESTIVITIES_LAYERS)
    for i, name in enumerate(names):
        rgb, a = layers[name]
        later = 1 - np.prod([1 - layers[m][1] for m in names[i + 1:]], 0) if i + 1 < len(names) else np.zeros_like(a)
        mine = (later < 0.02) & ndi.binary_dilation(a > 0.02, iterations=3)
        a[mine] = np.maximum(a, needed(B))[mine]
        a[a < 0.01] = 0
        a3 = a[..., None]
        un = np.clip((P - (1 - a3) * B) / np.maximum(a3, 0.01), 0, 255)
        mine &= a > 0
        rgb[mine] = un[mine]
        B = B * (1 - a3) + rgb * a3
    d = np.abs(B - P).max(-1)
    if os.environ.get("FESTIVITIES_ERRORS"):
        np.save(os.environ["FESTIVITIES_ERRORS"], d)
    print("rebuilt vs the picture: mean", round(float(d.mean()), 3), "99%", round(float(np.percentile(d, 99)), 2),
          "max", round(float(d.max()), 1))

    # save: the picture, the backdrop, the layers, the wording
    Image.fromarray(np.clip(P + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "festivities.webp"), "WEBP", quality=90, method=6)
    Image.fromarray(np.clip(back + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "festivities-backdrop.webp"), "WEBP", quality=90, method=6)
    for fn in ("festivities.webp", "festivities-backdrop.webp"):
        print(fn, os.path.getsize(os.path.join(ASSETS, fn)))
    for f in [f for f in os.listdir(ASSETS) if f.startswith(("festivities-text-", "festivities-icon-", "festivities-lotus-"))]:
        os.remove(os.path.join(ASSETS, f))

    def place(l, t, r, b, fn):
        return {"file": fn, "x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)}

    def save(rgba, fn, quality=92, above=0):
        ys, xs = np.nonzero(rgba[..., 3] > 2)
        l, t, r, b = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        Image.fromarray(np.clip(rgba[t:b, l:r] + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, fn), "WEBP", quality=quality, method=6)
        print(fn, r - l, "x", b - t, os.path.getsize(os.path.join(ASSETS, fn)))
        return place(l, t - above, r, b - above, fn)

    def stacked(name):
        rgba = np.dstack([layers[name][0], layers[name][1] * 255])
        if name != "pillar":
            return save(rgba, f"festivities-{name}.webp")
        # (the pillar's vines going on above the top of the picture, as if mirrored there: unseen
        # at rest, but there when the pillar drops into place)
        return save(np.concatenate([rgba[FESTIVITIES_ABOVE - 1::-1], rgba]), "festivities-pillar.webp", above=FESTIVITIES_ABOVE)

    layout = [{"name": name, **stacked(name)} for name in FESTIVITIES_LAYERS]
    # and the lotus on the water flower by flower, each with its pads, so each can float on its own
    rgb, a = layers["lotus"]
    lab, n = ndi.label(ndi.binary_dilation(a > 8 / 255, iterations=4))
    flowers = [save(np.dstack([rgb, a * (lab == k) * 255]), f"festivities-lotus-{k}.webp") for k in range(1, n + 1)]
    path = os.path.join(ASSETS, "festivities-layers.json")
    kept = json.load(open(path)) if os.path.exists(path) else {}   # (keeping anything else in it)
    json.dump({**kept, "layers": layout, "lotus": flowers}, open(path, "w"), indent=1)

    # the wording in pieces: each mark with the piece its middle is in, what is round it with the
    # nearest mark; the events' pictures each a piece of its own
    lab, n = ndi.label(letter)
    piece_of = np.full(n + 1, -1)
    for i, sl in enumerate(ndi.find_objects(lab)):
        mid = (sl[0].start + sl[0].stop) / 2
        piece_of[i + 1] = next(k for k, (t, b) in enumerate(FESTIVITIES_TEXT_ROWS) if t <= mid < b or k == len(FESTIVITIES_TEXT_ROWS) - 1)
    _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
    which = np.where(icon_a > 0, -1, piece_of[lab[iy, ix]])
    # (their see-through edges in steps of 4 out of 255: a tenth smaller, and no different to see)
    lines = []
    for k in range(len(FESTIVITIES_TEXT_ROWS)):
        a = word_a * (which == k)
        if a.max() > 2 / 255:
            lines.append({**save(np.dstack([word_rgb, np.round(a * 255 / 4) * 4]),
                                 f"festivities-text-{len(lines) + 1}.webp", 94), "row": k})
            # (an ornament or a divider: where the flower at its middle is, as shares of its width,
            # for it to draw out to either side from there)
            if k in FESTIVITIES_FLOWERED:
                l, r = round(lines[-1]["x"] * W), round((lines[-1]["x"] + lines[-1]["w"]) * W)
                cols = (a * (word_rgb.mean(-1) > 150)).sum(0)[l:r]
                wide = np.flatnonzero(cols > 0.45 * cols.max())
                lines[-1]["flower"] = [round(max(wide.min() / (r - l) - 0.01, 0), 3),
                                       round(min((wide.max() + 1) / (r - l) + 0.01, 1), 3)]
    icons = []
    for j, ((l, t, r, b), row) in enumerate(FESTIVITIES_ICONS):
        a = np.zeros((H, W), np.float32)
        a[t:b, l:r] = (word_a * (icon_a > 0))[t:b, l:r]
        icons.append({**save(np.dstack([word_rgb, a * 255]), f"festivities-icon-{j + 1}.webp", 94), "row": row})
    json.dump({"lines": lines, "icons": icons}, open(os.path.join(ASSETS, "festivities-text.json"), "w"), indent=1)

    # the gold of the turmeric's picture (its copper bowl and the turmeric heaped in it; not the
    # leaves or the white flower), white with its shape in the alpha, for a glint of light that
    # sweeps across it now and then, and its soft halo for the bloom that travels with it (as for
    # the plaque on the venue page)
    im = np.asarray(Image.open(os.path.join(ASSETS, "festivities-icon-1.webp")).convert("RGBA")).astype(np.float32) / 255
    h, s_, v = hsv(im[..., :3])
    warm = ndi.gaussian_filter(((h > 12) & (h < 62)).astype(np.float32), 0.8)
    gold = np.clip((v - 0.45) / 0.2, 0, 1) * np.clip((s_ - 0.3) / 0.15, 0, 1) * warm * im[..., 3]
    gold = np.clip(ndi.gaussian_filter(gold, 0.6), 0, 1)
    shine = np.zeros(gold.shape + (4,), np.uint8)
    shine[..., :3] = 255
    for fn, alpha, q in (("festivities-icon-1-shine.webp", gold, 90),
                         ("festivities-icon-1-shine-glow.webp", np.clip(ndi.gaussian_filter(gold, 5) * 1.7, 0, 1), 85)):
        shine[..., 3] = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
        Image.fromarray(shine, "RGBA").save(os.path.join(ASSETS, fn), "WEBP", quality=q, method=6)
        print(fn, os.path.getsize(os.path.join(ASSETS, fn)))
    print("wording pieces", len(lines), [(round(p["y"] * H), round((p["y"] + p["h"]) * H)) for p in lines])

    if preview:  # the backdrop with its wording, each layer on grey, and all of them together
        tiles = [back * (1 - wa) + word_rgb * wa]
        tiles += [np.full_like(P, 70) * (1 - layers[m][1][..., None]) + layers[m][0] * layers[m][1][..., None]
                  for m in FESTIVITIES_LAYERS]
        tiles += [B, P]
        Image.fromarray(np.clip(np.concatenate(tiles, 1), 0, 255).astype(np.uint8)).resize((len(tiles) * 281, 500)).save(preview)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 scripts/make_festivities.py <folder of layers>")
    make_festivities(sys.argv[1], os.environ.get("FESTIVITIES_PREVIEW"))
