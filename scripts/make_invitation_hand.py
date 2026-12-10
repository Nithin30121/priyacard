"""Radha's hand on the invitation, made clearer, and the glow of the lotus she touches.

In the picture her forearm and hand, reaching down to the lotus, are pale and sit in a broad,
opaque pink glow (her layer keeps it whole), so on a phone's screen the hand hardly stands out.
This takes her layer as it was first cut from the picture (src/assets/invitation-radha.webp in
commit FIRST) and, over her forearm and hand only (fading out towards her elbow):

- thins the pink glow round them (pinker than skin: its blue as strong as its green), leaving a
  narrow soft rim against the skin, so the evening sky behind shows through and the arm and the
  fingers stand out against it,
- sharpens the fingers, the knuckles and the bangles a little, and warms the skin a touch,
- brings back the tips of her fingers where the layer was cut straight across just above the
  lotus (from the picture as first drawn),
- and smooths away the thin seam the backdrop's sky kept along the old edge of the glow beside
  her arm (now that the glow is thinner it would show).

All of it is worked out on the layer as it is seen, over the backdrop, so nothing shows at its
edges.

Where her hand meets the lotus in Krishna's: the page's layers pop up into place as it arrives and
part a little as it is swiped away, and there her layer had been cut straight across just above
the lotus, his straight across at the same row, with an opaque pink halo round the flower, so as
they parted a strip of the backdrop's sky opened between two straight edges, and bits of the
flower's tip went off with her hand. There her layer now holds just her hand and his just the
lotus (all of it, its tip too) and his fist, each cut round its own outline, and the light round
them is in the backdrop, which keeps still: as they part, the glow is seen behind them.

The backdrop behind the bushes, the vines down the balcony and Krishna was the evening sky carried
down over the whole picture, so wherever they parted the sky showed through in purple holes among
the leaves. Hidden there (all the backdrop under them, from GARDEN_FROM down) it is now the garden
behind, out of focus: the colours of the bushes and of the sky that show round them, softly
blended (and coming in softly from the sky where it shows round them), so as they part the garden
is seen beyond them. Where the backdrop shows with everything
at rest it is as it was.

The lotus in Krishna's hand glows softly, swelling and fading like a breath (light added over the
picture). That glow was a flat oval of pinkish light with a bright rim: at its height it whitened
the flower and its oval showed past the petals, a disc laid over the lotus. It is made afresh here
from the lotus's own shape (its petals, found in the picture as first drawn): light close round
the petals, a wider, fainter warmth beyond, and less of it on the petals themselves so they keep
their colour, in a box (invitation-layers.json's "lotus") fitted round it.

Usage: python3 scripts/make_invitation_hand.py
"""
import io
import json
import os
import subprocess

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

FIRST = "d7ddb08"
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "src", "assets")
LAYER = "invitation-radha.webp"

# her forearm and hand in the layer's own pixels (left, top, right, bottom), and how softly the
# change fades out beyond them (towards her elbow above)
ARM = (0, 380, 190, 644)
FEATHER = 30
# the glow: how much of it goes (1 = all), and the rim of it kept against the skin (pixels: kept
# whole up to the first, gone from the second)
THIN = 0.8
RIM = (1.5, 7.0)
# where the layer was cut across above the lotus (its last row with anything in it, found): how far
# below it the fingertips are brought back, and how far above it the glow is left whole (thinned
# less and less from twice that)
TIPS = 22
LOTUS_LIGHT = 22
# where her hand meets the lotus (the picture's pixels: left, top, right, bottom): her layer there
# holds just her hand and his just the lotus and his fist, and the glow round them the backdrop;
# the box's top is where her layer starts to give up its glow, over the rows to MEETING_EASE below
# it, and his layer below the box's bottom is as it was, over the rows from MEETING_EASE above it
MEETING = (640, 1460, 880, 1600)
MEETING_EASE = 20
# her fingers there: skin is peach (its blue weaker than its green by more than this), down to this
# row of the picture (below it the bud's top, lit peach where her fingertip touches it, is the
# lotus's), with the bright rim along her fingers' edges
FINGERS = (-3, 1531)
# how far (pixels) the light round her hand, and round the lotus and his fist, goes with them
MEETING_RINGS = (6, 12)
# (each as see-through as its colour allows, times this, so its colours keep clear of black and white)
MEETING_ROOM = 1.6
# the backdrop under the layers from this row of the picture down is the garden behind them, from
# the colours round them blurred this much (pixels: the widest first, finer where there is more
# to go on)
GARDEN_FROM = 1350
GARDEN_BLUR = (48, 20, 9)
# (where the layers hide it at least this much, and fully from this many pixels in from where they
# hide it less, coming in softly from the sky that shows round them)
GARDEN_UNDER = 0.45
GARDEN_FEATHER = 12
# the backdrop's seam, along the glow's old edge: the sky this far either side of that edge
# (pixels) filled in afresh, from this row of the layer down
SEAM = 7
SEAM_FROM = 300
# the lotus in Krishna's hand, in the picture (left, top, right, bottom); its petals are what is
# brighter there than this, and not the blue of his hand (the fingertips above it are Radha's)
LOTUS = (680, 1522, 840, 1600)
PETALS = 165
# its glow: the light's spread (pixels) and share for each of three widths, its colour, how strong
# at most, how much less on the petals themselves, and the room left round it in its box
GLOW_SPREAD = ((3, 0.5), (8, 0.35), (18, 0.3))
GLOW_COLOUR = (255, 218, 206)
GLOW_MOST = 0.62
GLOW_ON_PETALS = 0.45
GLOW_ROOM = 48
# fine detail (radius in pixels, strength) and the skin's warmth (its colour pushed this much
# further from grey)
DETAIL = (1.1, 0.6)
WARMTH = 0.12


def first(name):
    raw = subprocess.run(["git", "show", f"{FIRST}:src/assets/{name}"], capture_output=True, cwd=HERE, check=True).stdout
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def main():
    layer = np.asarray(first(LAYER)).astype(np.float32)
    rgb, alpha = layer[..., :3].copy(), layer[..., 3] / 255
    place = next(e for e in json.load(open(os.path.join(ASSETS, "invitation-layers.json")))["layers"] if e["name"] == "radha")
    backdrop = np.asarray(first("invitation-backdrop.webp").convert("RGB")).astype(np.float32)
    H, W = backdrop.shape[:2]
    x, y = round(place["x"] * W), round(place["y"] * H)
    h, w = rgb.shape[:2]
    old_alpha = alpha.copy()

    where = np.zeros(alpha.shape, np.float32)
    l, t, r, b = ARM
    where[t:b, l:r] = 1
    where = np.clip(ndi.gaussian_filter(where, FEATHER / 2.5) * 2 - 0.5, 0, 1) * (np.arange(alpha.shape[0])[:, None] >= t - FEATHER)

    # the fingertips under the straight cut, from the picture as first drawn: skin (peach, unlike
    # the sky, the glow and the lotus) in the rows just below it, fading out downwards
    picture = np.asarray(Image.open(os.path.join(ASSETS, "invitation-plain.webp")).convert("RGB")).astype(np.float32)
    picture = picture[y:y + h, x:x + w]
    cut = int(np.nonzero((alpha[:, l:r] > 0).any(1))[0].max()) + 1
    rows = slice(cut, min(cut + TIPS, h))
    tip = (ndi.gaussian_filter(picture[..., 2] - picture[..., 1], 1.0) < -14)[rows] & (where[rows] > 0.5)
    tip &= ndi.binary_dilation(old_alpha[cut - 1:cut] > 0.9, structure=np.ones((1, 5)), iterations=1).repeat(tip.shape[0], 0)
    tip = ndi.binary_opening(tip, iterations=1)
    below = np.arange(tip.shape[0])[:, None]
    ramp = np.clip(1 - (below - TIPS * 0.6) / (TIPS * 0.4), 0, 1)
    rgb[rows] = picture[rows]
    alpha[rows] = ndi.gaussian_filter(tip.astype(np.float32), 0.7) * ramp
    sky = backdrop[y:y + h, x:x + w]
    seen = rgb * alpha[..., None] + sky * (1 - alpha[..., None])

    # skin and glow: the glow is pink (its blue as strong as its green, or more), the skin peach
    pink = ndi.gaussian_filter(rgb[..., 2] - rgb[..., 1], 1.2)
    glow = np.clip((pink + 8) / 18, 0, 1) * (alpha > 0)
    # (and the glow's own outer edge, whatever its colour: a few pixels fading out, orange there)
    glow = np.maximum(glow, (ndi.distance_transform_edt(old_alpha > 0.02) <= 6) * (alpha > 0))
    skin = (pink < -12) & (alpha > 0.9)
    skin = ndi.binary_opening(skin, iterations=1)
    off = ndi.distance_transform_edt(~skin)
    keep = np.clip((off - RIM[0]) / (RIM[1] - RIM[0]), 0, 1)
    above = np.clip((cut - np.arange(h) - LOTUS_LIGHT) / LOTUS_LIGHT, 0, 1)[:, None]
    thin = THIN * glow * keep * where * above
    alpha_new = alpha * (1 - thin)

    # detail and warmth on the skin, as seen
    blur = np.stack([ndi.gaussian_filter(seen[..., c], DETAIL[0]) for c in range(3)], -1)
    sharp = seen + (seen - blur) * DETAIL[1]
    peach = np.clip(-pink / 25, 0, 1)[..., None]
    grey = sharp.mean(-1, keepdims=True)
    sharp = sharp + (sharp - grey) * WARMTH * peach
    lift = (sharp - seen) * (where * (alpha > 0.9) * (np.arange(h)[:, None] < cut))[..., None]
    rgb = np.clip(rgb + lift, 0, 255)

    result = np.dstack([rgb, alpha_new * 255]).round().astype(np.uint8)
    Image.fromarray(result, "RGBA").save(os.path.join(ASSETS, LAYER), "WEBP", quality=94, method=6, exact=True)
    print(LAYER, result.shape[1], result.shape[0], "glow thinned over", int((thin > 0.3).sum()), "pixels,",
          int(tip.sum()), "pixels of fingertips brought back below row", cut)

    # the backdrop's seam beside her arm: a thin line, darker or lighter than the sky either side,
    # along the glow's old edge, where the sky now shows: the sky along that edge filled in
    # afresh from the sky either side of it, smoothly
    inside = old_alpha > 0.02
    edge = ndi.binary_dilation(inside, iterations=SEAM) & ~ndi.binary_erosion(inside, iterations=SEAM)
    edge[:SEAM_FROM] = False
    edge[cut:] = False
    edge &= where > 0.05
    band = np.zeros((H, W), bool)
    band[y:y + h, x:x + w] = edge
    known = ~band
    smooth = np.stack([ndi.gaussian_filter(backdrop[..., c] * known, 5) for c in range(3)], -1)
    smooth /= np.maximum(ndi.gaussian_filter(known.astype(np.float32), 5), 1e-3)[..., None]
    soft = ndi.gaussian_filter(band.astype(np.float32), 1.5)[..., None]
    backdrop = backdrop * (1 - soft) + smooth * soft
    line = band
    Image.fromarray(np.clip(backdrop, 0, 255).round().astype(np.uint8)).save(
        os.path.join(ASSETS, "invitation-backdrop.webp"), "WEBP", quality=92, method=6)
    print("invitation-backdrop.webp: the seam smoothed over", int(line.sum()), "pixels")


def layers():
    """The page's layers as placed on the picture, back to front: name, file, left, top."""
    layout = json.load(open(os.path.join(ASSETS, "invitation-layers.json")))["layers"]
    return [(e["name"], e["file"], round(e["x"] * 1125), round(e["y"] * 2000)) for e in layout]


def on_picture(img, left, top, H, W):
    """An RGBA layer's colour and alpha laid out over the whole picture."""
    rgb = np.zeros((H, W, 3), np.float32)
    alpha = np.zeros((H, W), np.float32)
    h, w = min(img.shape[0], H - top), min(img.shape[1], W - left)
    rgb[top:top + h, left:left + w] = img[:h, :w, :3]
    alpha[top:top + h, left:left + w] = img[:h, :w, 3] / 255
    return rgb, alpha


def filled(img, known, blurs):
    """`img` where `known`, and elsewhere the colours round it, blurred (widest first, then finer
    wherever there is enough known near)."""
    def spread(s):
        weight = ndi.gaussian_filter(known.astype(np.float32), s)
        colour = np.stack([ndi.gaussian_filter(img[..., c] * known, s) for c in range(3)], -1)
        return colour / np.maximum(weight, 1e-5)[..., None], weight
    out, _ = spread(blurs[0])
    for s in blurs[1:]:
        colour, weight = spread(s)
        sure = np.clip(weight * 3, 0, 1)[..., None]
        out = colour * sure + out * (1 - sure)
    return out


def meeting():
    picture = np.asarray(Image.open(os.path.join(ASSETS, "invitation-plain.webp")).convert("RGB")).astype(np.float32)
    H, W = picture.shape[:2]
    backdrop = np.asarray(Image.open(os.path.join(ASSETS, "invitation-backdrop.webp")).convert("RGB")).astype(np.float32)
    placed = {}
    for name, file, left, top in layers():
        img = first(file) if name == "krishna" else Image.open(os.path.join(ASSETS, file)).convert("RGBA")
        placed[name] = (np.asarray(img).astype(np.float32), left, top)
    seen = {name: on_picture(img, left, top, H, W) for name, (img, left, top) in placed.items()}

    def at_rest(stack, under):
        out = under.copy()
        for name, _, _, _ in layers():
            rgb, alpha = stack[name]
            out = rgb * alpha[..., None] + out * (1 - alpha[..., None])
        return out

    # the page at rest, as it is seen now, which is to stay as it is
    rest = at_rest(seen, backdrop)

    rows = np.arange(H)[:, None]
    cols = np.arange(W)[None, :]
    l, t, r, b = MEETING
    across = (cols >= l) & (cols < r)
    box = across & (rows >= t - MEETING_EASE) & (rows < b + MEETING_EASE)
    lum = picture.mean(-1)
    blue = picture[..., 2] - picture[..., 0]
    warm = ndi.gaussian_filter(picture[..., 2] - picture[..., 1], 1.0)
    peach = warm < -12

    # her hand: skin where her layer has it, the hand's own piece of it, and the rim along it
    radha_rgb, radha_alpha = seen["radha"]
    hand = (radha_alpha > 0.3) & (warm < FINGERS[0]) & box & (rows < FINGERS[1])
    hand = ndi.binary_opening(hand, iterations=1)
    found, n = ndi.label(hand)
    hand = found == 1 + int(np.argmax(ndi.sum(hand, found, range(1, n + 1))))
    hand |= ndi.binary_dilation(hand, iterations=2) & (lum > 160) & (rows < FINGERS[1] - 10) & (radha_alpha > 0.3)
    hand = ndi.binary_fill_holes(hand)

    # the lotus (bright and not blue, nor peach as her fingers are) and his fist (blue), the stem and
    # the shadows between them, and the knuckles' creases, taken in
    krishna_rgb, krishna_alpha = seen["krishna"]
    pl, pt, pr, pb = LOTUS
    lotus = (lum > 150) & (blue < 20) & (~peach | (rows >= FINGERS[1])) & ~hand
    lotus &= (cols >= pl) & (cols < pr) & (rows >= pt - 20) & (rows < pb)
    lotus = ndi.binary_opening(lotus, iterations=1)
    found, n = ndi.label(lotus)
    lotus = found == 1 + int(np.argmax(ndi.sum(lotus, found, range(1, n + 1))))
    held = (krishna_alpha > 0.5) & box & ((blue > -25) | (lum < 115))
    his = ndi.binary_opening(lotus | held, iterations=1)
    found, n = ndi.label(his)
    his = np.isin(found, 1 + np.flatnonzero(ndi.sum(his, found, range(1, n + 1)) >= 60))
    low = box & (rows >= pt + 40)
    his = ndi.binary_fill_holes(his | (ndi.binary_closing(his, iterations=5) & low & (krishna_alpha > 0.5))) & ~hand

    # each carries the light right round it, fading out (so as they part their glow goes with them),
    # her hand a little way in under the lotus, which is in front of it, so no seam opens between them
    def fading(mask, ring):
        return np.clip(1 - ndi.distance_transform_edt(~mask) / (ring + 1), 0, 1) ** 1.3
    hers = np.maximum(fading(hand, MEETING_RINGS[0]), (ndi.binary_dilation(hand, iterations=2) & his).astype(np.float32))
    into = np.clip((rows - (t - MEETING_EASE)) / MEETING_EASE, 0, 1) * across
    radha_new = radha_alpha * (1 - into) + hers * into
    upto = np.clip(((b + MEETING_EASE) - rows) / MEETING_EASE, 0, 1) * across * (rows >= t - MEETING_EASE)
    his_ring = fading(his, MEETING_RINGS[1])
    krishna_new = krishna_alpha * (1 - upto) + his_ring * upto

    # the backdrop there: the page at rest, but under the hand and the lotus and their light the
    # glow round them carried in smoothly
    near = ((hers > 0) | (his_ring > 0)) & box
    glow = filled(rest, ~near & (rows > t - 160), (30, 14, 6))
    inward = np.clip(ndi.distance_transform_edt(near) / 5, 0, 1)[..., None]
    glow = rest * (1 - inward) + glow * inward
    was = ((radha_alpha > 0.004) | (krishna_alpha > 0.004) | near) & box
    share = ndi.gaussian_filter(ndi.binary_dilation(was, iterations=4).astype(np.float32), 2)[..., None]
    share *= np.clip((rows - (t - MEETING_EASE)) / MEETING_EASE, 0, 1)[..., None]
    backdrop = backdrop * (1 - share) + glow * share

    # their colours, worked out so that over what is behind them the page at rest is as it was (each
    # as see-through as it can be, but no more than its colour allows), each within its own light
    # (hers not where the lotus, in front, hides it)
    def fit(alpha, behind, own):
        up = (rest - behind) / np.maximum(255 - behind, 1e-3)
        down = (behind - rest) / np.maximum(behind, 1e-3)
        least = np.clip(np.where(rest > behind, up, down).max(-1) + 0.004, 0, 1)
        least = np.clip(least * MEETING_ROOM, 0, 1)
        a = np.where(box, np.maximum(alpha, least * own), alpha)
        rgb = np.clip((rest - (1 - a[..., None]) * behind) / np.maximum(a, 1e-3)[..., None], 0, 255)
        return rgb, a
    stack = dict(seen)
    behind = backdrop
    for name in ("bushes", "pillar"):
        rgb, a = stack[name]
        behind = rgb * a[..., None] + behind * (1 - a[..., None])
    new_rgb, radha_new = fit(radha_new, behind, (radha_new > 0) & (his_ring * upto < 0.9))
    radha_rgb = np.where((box & (radha_new > 0))[..., None], new_rgb, radha_rgb)
    behind = radha_rgb * radha_new[..., None] + behind * (1 - radha_new[..., None])
    rgb, a = stack["balcony"]
    behind = rgb * a[..., None] + behind * (1 - a[..., None])
    new_rgb, krishna_new = fit(krishna_new, behind, krishna_new > 0)
    krishna_rgb = np.where((box & (krishna_new > 0))[..., None], new_rgb, krishna_rgb)

    # the garden behind, wherever the backdrop is hidden under the layers from GARDEN_FROM down (or
    # nearly: under the leaves' soft edges too, where it shows only faintly), from what shows round
    # the layers there (the bushes, and the sky, as seen at rest)
    now = dict(seen)
    now["radha"] = (radha_rgb, radha_new)
    now["krishna"] = (krishna_rgb, krishna_new)
    cover = np.zeros((H, W), np.float32)
    front = np.zeros((H, W), np.float32)
    for name, _, _, _ in layers():
        a = now[name][1]
        cover = 1 - (1 - cover) * (1 - a)
        if name != "bushes":
            front = 1 - (1 - front) * (1 - a)
    behind = (front < 0.02) & (rows >= GARDEN_FROM - 200)
    garden = filled(at_rest(now, backdrop), behind, GARDEN_BLUR)
    hidden = ndi.gaussian_filter(cover, 1.5) > GARDEN_UNDER
    deep = np.clip(ndi.distance_transform_edt(hidden) / GARDEN_FEATHER, 0, 1)
    deep = deep * deep * (3 - 2 * deep) * np.clip((rows - (GARDEN_FROM - 60)) / 60, 0, 1) * (1 - share[..., 0])
    backdrop = backdrop * (1 - deep[..., None]) + garden * deep[..., None]

    for name, rgb, alpha in (("radha", radha_rgb, radha_new), ("krishna", krishna_rgb, krishna_new)):
        img, left, top = placed[name]
        h, w = img.shape[:2]
        out = np.dstack([rgb[top:top + h, left:left + w], alpha[top:top + h, left:left + w] * 255])
        file = next(f for nm, f, _, _ in layers() if nm == name)
        Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, file), "WEBP", quality=94, method=6, exact=True)
    Image.fromarray(np.clip(backdrop, 0, 255).round().astype(np.uint8)).save(
        os.path.join(ASSETS, "invitation-backdrop.webp"), "WEBP", quality=92, method=6)
    change = np.abs(at_rest(now, backdrop) - rest).mean(-1)
    print("where her hand meets the lotus:", int(hand.sum()), "pixels of her hand,", int(his.sum()), "of the lotus and his fist;",
          "the garden behind over", int((deep > 0.5).sum()), "pixels;",
          "the page at rest changed by", round(float(change.mean()), 3), "on average,", int((change > 8).sum()), "pixels by more than 8")


def lotus_glow():
    picture = np.asarray(Image.open(os.path.join(ASSETS, "invitation-plain.webp")).convert("RGB")).astype(np.float32)
    H, W = picture.shape[:2]
    l, t, r, b = LOTUS
    part = picture[t:b, l:r]
    petals = (part.mean(-1) > PETALS) & (part[..., 2] - part[..., 0] < 15)
    petals = ndi.binary_fill_holes(ndi.binary_opening(petals, iterations=1))
    found, n = ndi.label(petals)
    petals = found == 1 + int(np.argmax(ndi.sum(petals, found, range(1, n + 1))))
    whole = np.zeros((H, W), np.float32)
    whole[t:b, l:r] = petals
    whole = ndi.gaussian_filter(whole, 0.8)

    light = sum(share * ndi.gaussian_filter(whole, spread) for spread, share in GLOW_SPREAD)
    light /= light.max()
    light *= 1 - GLOW_ON_PETALS * whole
    light = light / light.max() * GLOW_MOST
    ys, xs = np.nonzero(whole > 0.5)
    box = (max(xs.min() - GLOW_ROOM, 0), max(ys.min() - GLOW_ROOM, 0), min(xs.max() + GLOW_ROOM, W), min(ys.max() + GLOW_ROOM, H))
    x0, y0, x1, y1 = box
    a = light[y0:y1, x0:x1]
    glow = np.dstack([np.broadcast_to(np.array(GLOW_COLOUR, np.float32), a.shape + (3,)), a * 255])
    Image.fromarray(np.clip(glow, 0, 255).round().astype(np.uint8), "RGBA").save(
        os.path.join(ASSETS, "invitation-lotus-glow.webp"), "WEBP", quality=92, method=6, exact=True)
    path = os.path.join(ASSETS, "invitation-layers.json")
    layout = json.load(open(path))
    layout["lotus"] = {"x": round(x0 / W, 5), "y": round(y0 / H, 5), "w": round((x1 - x0) / W, 5), "h": round((y1 - y0) / H, 5)}
    json.dump(layout, open(path, "w"), indent=1)
    print("invitation-lotus-glow.webp", x1 - x0, y1 - y0, "at", x0, y0, "round", int(petals.sum()), "pixels of petals")


if __name__ == "__main__":
    main()
    meeting()
    lotus_glow()
