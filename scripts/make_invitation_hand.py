"""Radha's hand on the invitation, made clearer.

In the picture her forearm and hand, reaching down to the lotus, are pale and sit in a broad,
opaque pink glow (her layer keeps it whole), so on a phone's screen the hand hardly stands out.
This takes her layer as it was first cut from the picture (src/assets/invitation-radha.webp in
commit FIRST) and, over her forearm and hand only (fading out towards her elbow):

- thins the pink glow round them (pinker than skin: its blue as strong as its green), leaving a
  narrow soft rim against the skin, so the evening sky behind shows through and the arm and the
  fingers stand out against it,
- sharpens the fingers, the knuckles and the bangles a little, and warms the skin a touch,
- brings back the tips of her fingers where the layer was cut straight across just above the
  lotus, and carries the layer on a few rows below that cut, fading out, so it no longer ends in
  a line (from the picture as first drawn: under the cut the backdrop kept the picture's own
  light round the lotus, which the glow just above the cut is left as it was to meet),
- and smooths away the thin seam the backdrop's sky kept along the old edge of the glow beside
  her arm (now that the glow is thinner it would show).

All of it is worked out on the layer as it is seen, over the backdrop, so nothing shows at its
edges. Usage: python3 scripts/make_invitation_hand.py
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
# below it the fingertips are brought back, over how many rows below it the rest of the layer
# fades out, and how far above it the glow is left whole (thinned less and less from twice that)
TIPS = 22
BLEND = 12
LOTUS_LIGHT = 22
# the backdrop's seam, along the glow's old edge: the sky this far either side of that edge
# (pixels) filled in afresh, from this row of the layer down
SEAM = 7
SEAM_FROM = 300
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
    # (the rest of the layer, wherever it reached the cut, carried on below it and fading out)
    on = np.repeat(ndi.gaussian_filter((old_alpha[cut - 1] > 0.5).astype(np.float32), 1.5)[None], tip.shape[0], 0)
    rest = on * np.clip(1 - below / BLEND, 0, 1) ** 1.5
    rgb[rows] = picture[rows]
    alpha[rows] = np.maximum(rest, ndi.gaussian_filter(tip.astype(np.float32), 0.7) * ramp)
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


if __name__ == "__main__":
    main()
