"""The lotus page (the families' invitation) in layers, so each can move on its own.

    python3 scripts/make_families_layers.py <folder>

<folder> holds reference.webp, the picture (the same as families-plain.webp, without its
wording), and the hand-made layers laid over it (each 1125 x 2000): water.webp, the pond alone;
lotus.webp, the lily pads, clover and lotus flowers along the left; stones.webp, the stones along
the bottom; feather.webp, the peacock feather. FAMILIES_PREVIEW=<png> also saves each layer on
grey beside the rebuilt picture.

Every colour is the picture's own. The hand-made layers only say which part is which (the
lotus is grown a little where it falls short of the picture's flowers and pads; the feather and
the stones are drawn differently from the picture's, so only their outline is taken), and the
petals floating on the pond, in none of them, are a layer of their own. Stacked, the layers are
exactly the picture: each one's soft edges are worked out against what is behind it, so nothing
behind is mixed into them. What they hide of the pond is the hand-made pond's own, in the
picture's colours, unseen until they move.
  families-backdrop.webp    the pond alone
  families-petal-N.webp     the petals floating on it, one by one, so each can drift
  families-pad-N.webp       the lily pads, pad by pad (clump by clump where they overlap), so each
                            can float; under a flower, a pad goes on in its own colours
  families-flower-N.webp    the two lotus flowers, each resting on its pad, so each can rock on it
  families-clover.webp      the clover left between the pads, which stays put
  families-stones.webp      the stones
  families-feather.webp     the peacock feather
                            each trimmed to what it shows; where each sits in families-layers.json
                            (the pads going on a little above the top and past the left edge, the
                            stones below the foot, as if mirrored there: unseen at rest)
  families-pond.png         where the page's water may move (all of the pond: everything on it is
                            a layer of its own above it)
The wording stays as it was (families-text-N.webp, light added over the picture)."""

import json
import os
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from make_textures import ASSETS, hsv, smooth_fill


# back to front, over the pond: the petals floating on it, the lily pads and lotus flowers, the
# stones, the peacock feather
FAMILIES_LAYERS = ("petals", "lotus", "stones", "feather")
# a point on each petal floating on the pond (pixels of the picture, 1125 x 2000, by eye)
FAMILIES_PETALS = ((640, 182), (579, 308), (60, 342), (75, 419), (240, 442), (284, 518), (58, 813), (251, 880),
                   (1000, 963), (49, 1009), (205, 1138), (892, 1528), (284, 1715), (876, 1878))
# how far the lily pads go on above the top of the picture, and the stones below its foot
# (pixels, as if mirrored there): unseen at rest, but there as they come and go
FAMILIES_ABOVE = 180
FAMILIES_BELOW = 100
# …and past the page's left edge, so the pads cut by it can drift a little without showing the cut
FAMILIES_LEFT = 24
# how far the lotus may be grown into the picture's own flowers, pads and clover just past it,
# and how far into a lily pad it stops short of (pixels)
FAMILIES_LOTUS_GROW = 24
FAMILIES_PAD_GROW = 160


def make_families_layers(src, preview=None):
    P = np.asarray(Image.open(os.path.join(src, "reference.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = P.shape
    g = ndi.gaussian_filter
    h, s_, v = hsv(P / 255)

    def hand(name):
        im = np.asarray(Image.open(os.path.join(src, name + ".webp")).convert("RGBA").resize((W, H))).astype(np.float32)
        return im, np.where(im[..., 3] < 8, 0, im[..., 3] / 255)

    water_made, _ = hand("water")
    water_made = water_made[..., :3]
    _, lotus_hand = hand("lotus")
    _, stones_hand = hand("stones")
    _, feather_hand = hand("feather")

    # the petals floating on the pond: each what stands out from the water round it as pink,
    # from its point outwards (found first, so the lotus doesn't take them in)
    still = ndi.median_filter(P, size=(51, 51, 1))
    apart = np.sqrt(((P - still) ** 2).sum(-1))
    pinkish = ((h > 310) | (h < 25)) & (s_ > 0.22) & (v > 0.3)
    petals = np.zeros((H, W), bool)
    for x, y in FAMILIES_PETALS:
        box = (slice(max(y - 50, 0), y + 50), slice(max(x - 60, 0), x + 60))
        lab, _ = ndi.label((apart[box] > 24) & pinkish[box])
        py, px = y - box[0].start, x - box[1].start
        if not lab[py, px]:                          # (its point a little off: the nearest piece)
            _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
            py, px = iy[py, px], ix[py, px]
        one = lab == lab[py, px]
        # (just its body: what stands out most, not the glow round it nor its reflection)
        body = one & (apart[box] > 0.45 * np.percentile(apart[box][one], 95))
        lab, _ = ndi.label(ndi.binary_closing(body, iterations=2))
        sizes = ndi.sum(lab > 0, lab, range(1, lab.max() + 1))
        petals[box] |= ndi.binary_fill_holes(lab == np.argmax(sizes) + 1)
    petals = ndi.binary_dilation(petals, iterations=1)

    # the lotus: the hand-made one (not its soft glow), grown into the picture's own petals of
    # its flowers and its pads and clover just past it, and on across a lily pad it stops short
    # of (connected to it; not the floating petals, nor the water's golden glints)
    flower = ((h > 315) | (h < 20)) & (s_ > 0.3) & (v > 0.5)
    leaf = (h > 40) & (h < 150) & (s_ > 0.25) & (v > 0.12)
    pad = (h > 36) & (h < 140) & (s_ > 0.4) & (v > 0.25)       # (in the sun, golden)
    held = lotus_hand > 0.5
    # (not the specks of golden light on the water it has: bright gold, hardly green)
    gold = (h > 20) & (h < 52) & (v > 0.7)
    lab, n = ndi.label(held)
    idx = range(1, n + 1)
    glint = ndi.mean(gold.astype(np.float32), lab, idx)
    green = ndi.mean(leaf.astype(np.float32), lab, idx)
    held &= ~np.isin(lab, np.flatnonzero((glint > 0.25) & (green < 0.4)) + 1)
    away = ~ndi.binary_dilation(petals, iterations=3)
    dist = ndi.distance_transform_edt(~held)
    # (its flowers only into their own pink; the rest into green and gold)
    lab, n = ndi.label(held & flower)
    seeds = np.isin(lab, np.flatnonzero(ndi.sum(lab > 0, lab, range(1, n + 1)) >= 1500) + 1)   # (the flowers themselves)
    blooms = ndi.binary_propagation(seeds, mask=seeds | (flower & (dist <= FAMILIES_LOTUS_GROW) & away))
    leaves = ndi.binary_propagation(held, mask=held | (leaf & (dist <= FAMILIES_LOTUS_GROW) & away)
                                    | (pad & (dist <= FAMILIES_PAD_GROW) & away))
    grown = ndi.binary_fill_holes(ndi.binary_closing(blooms | leaves, iterations=1))
    lotus_a = np.clip(g(grown.astype(np.float32), 0.6), 0, 1)

    # the feather: the hand-made one's outline, kept to what in the picture is not the purple
    # water just round it
    region = ndi.binary_dilation(feather_hand > 0.3, iterations=8)
    core = ndi.binary_erosion(feather_hand > 0.5, iterations=3)
    pond_like = (h > 265) & (h < 350) & (s_ < 0.8) & (v < 0.8)
    fea = ndi.binary_fill_holes(core | (region & ~pond_like & (feather_hand > 0.1)))
    fea = ndi.binary_opening(fea, iterations=1) | core
    feather_a = np.clip(g(fea.astype(np.float32), 0.7), 0, 1)

    # the stones: the hand-made outline
    stones_a = stones_hand.copy()

    petals_a = np.clip(g((petals & ~grown).astype(np.float32), 0.6), 0, 1)

    layers = {
        "petals": [P.copy(), petals_a],
        "lotus": [P.copy(), lotus_a],
        "stones": [P.copy(), stones_a],
        "feather": [P.copy(), feather_a],
    }

    # the pond: the picture where nothing is on it; where something is, the hand-made pond in the
    # picture's colours (their difference carried in from the open water and smoothed broadly)
    cover = 1 - np.prod([1 - a for _, a in layers.values()], 0)
    seen = ~ndi.binary_dilation(cover > 0.02, iterations=4)
    shift = g(smooth_fill(P - water_made, seen.astype(np.float32)), (24, 24, 0))
    under = np.clip(water_made + shift, 0, 255)
    # (blended in softly, but no further out than each layer's edge is worked out below, so the
    # pond's busy glints never show past it)
    reach = ndi.binary_dilation(cover > 0.02, iterations=3)
    hide = (np.clip(g(reach.astype(np.float32), 1.5), 0, 1) * reach)[..., None]
    back = P * (1 - hide) + under * hide
    B = back.copy()

    def needed(over, grain=1.5):
        """how little of something over `over` is needed to make the picture (none where they
        differ by no more than `grain`)"""
        diff = P - over
        need = np.where(diff > 0, diff / np.maximum(255 - over, 1), -diff / np.maximum(over, 1)).max(-1)
        return need * np.clip((np.abs(diff).max(-1) - grain) / (2 * grain), 0, 1)

    # each layer, back to front: where nothing is in front of it, the colours that make the
    # picture over what is behind it, and just round it as much of it as that needs
    names = list(FAMILIES_LAYERS)
    for i, name in enumerate(names):
        rgb, a = layers[name]
        later = 1 - np.prod([1 - layers[m][1] for m in names[i + 1:]], 0) if i + 1 < len(names) else np.zeros_like(a)
        mine = (later < 0.02) & ndi.binary_dilation(a > 0.02, iterations=4)
        a[mine] = np.maximum(a, needed(B))[mine]
        a[a < 0.01] = 0
        a3 = a[..., None]
        un = np.clip((P - (1 - a3) * B) / np.maximum(a3, 0.01), 0, 255)
        mine &= a > 0
        rgb[mine] = un[mine]
        B = B * (1 - a3) + rgb * a3
    d = np.abs(B - P).max(-1)
    if os.environ.get("FAMILIES_ERRORS"):
        np.save(os.environ["FAMILIES_ERRORS"], d)
    print("rebuilt vs the picture: mean", round(float(d.mean()), 3), "99%", round(float(np.percentile(d, 99)), 2),
          "max", round(float(d.max()), 1))

    # save
    Image.fromarray(np.clip(back + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "families-backdrop.webp"), "WEBP", quality=90, method=6)
    print("families-backdrop.webp", os.path.getsize(os.path.join(ASSETS, "families-backdrop.webp")))

    for f in [f for f in os.listdir(ASSETS) if f.startswith(("families-petal", "families-pad-", "families-flower-"))
              or f == "families-lotus.webp"]:
        os.remove(os.path.join(ASSETS, f))

    def save(rgba, fn, quality=92, top=0, left=0, quiet=False):
        ys, xs = np.nonzero(rgba[..., 3] > 2)
        l, t, r, b = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        Image.fromarray(np.clip(rgba[t:b, l:r] + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, fn), "WEBP", quality=quality, method=6)
        if not quiet:
            print(fn, r - l, "x", b - t, os.path.getsize(os.path.join(ASSETS, fn)))
        return {"file": fn, "x": round((l - left) / W, 5), "y": round((t - top) / H, 5), "w": round((r - l) / W, 5),
                "h": round((b - t) / H, 5)}

    # (the lily pads going on above the top and past the left edge, the stones below the foot, as
    # if mirrored there)
    rgba = {name: np.dstack([layers[name][0], layers[name][1] * 255]) for name in FAMILIES_LAYERS}
    lotus = np.concatenate([rgba["lotus"][FAMILIES_ABOVE - 1::-1], rgba["lotus"]])
    rgba["lotus"] = np.concatenate([lotus[:, FAMILIES_LEFT - 1::-1], lotus], 1)
    rgba["stones"] = np.concatenate([rgba["stones"], rgba["stones"][H - 1:H - 1 - FAMILIES_BELOW:-1]])
    layout = [{"name": name, **save(rgba[name], f"families-{name}.webp")} for name in ("stones", "feather")]
    at = {"top": FAMILIES_ABOVE, "left": FAMILIES_LEFT}

    # the petals, each on its own, so each can drift
    C, A = layers["petals"]
    lab, n = ndi.label(ndi.binary_dilation(A > 0.02, iterations=2))
    petals = [save(np.dstack([C, A * (lab == k) * 255]), f"families-petal-{k}.webp", quiet=True) for k in range(1, n + 1)]
    print("petals", len(petals), sum(os.path.getsize(os.path.join(ASSETS, p["file"])) for p in petals))

    # the lotus, pad by pad (where pads are only joined by a thread of clover they come apart;
    # the clover left over on its own stays where it is), and its two flowers on their own over
    # the pad each rests on, so each pad can float and each flower rock on it. Under a flower,
    # the pads go on as their own colours carried in from round it. Stacked, they are exactly
    # the layer.
    C, A = rgba["lotus"][..., :3], rgba["lotus"][..., 3] / 255
    hh, ss, vv = hsv(C / 255)
    bloom = ((hh > 315) | (hh < 20)) & (ss > 0.3) & (vv > 0.5) & (A > 0.5)
    lab, n = ndi.label(bloom)
    bloom = np.isin(lab, np.flatnonzero(ndi.sum(bloom, lab, range(1, n + 1)) >= 1500) + 1)
    bloom = ndi.binary_fill_holes(ndi.binary_closing(bloom, iterations=3))
    m = np.clip(g(ndi.binary_dilation(bloom, iterations=1).astype(np.float32), 0.8), 0, 1) * (A > 0.02)
    hidden = A * m > 0.98
    Ap = np.where(hidden, 0, A * (1 - m) / np.maximum(1 - A * m, 1e-3))
    pad_seen = (Ap > 0.02) & ~hidden
    Ap = np.where(hidden, smooth_fill(np.repeat(Ap[..., None], 3, -1), pad_seen.astype(np.float32))[..., 0], Ap)
    Cp = np.where(hidden[..., None], smooth_fill(C, ((Ap > 0.9) & (m < 0.02)).astype(np.float32)), C)
    solid = (A > 0.5) & ~ndi.binary_dilation(bloom, iterations=2)
    core = ndi.binary_erosion(solid, iterations=7)
    lab, n = ndi.label(core)
    seeds = np.where(np.isin(lab, np.flatnonzero(ndi.sum(core, lab, range(1, n + 1)) >= 400) + 1), lab, 0)
    dist, (iy, ix) = ndi.distance_transform_edt(seeds == 0, return_indices=True)
    owner = seeds[iy, ix] * ((Ap > 0.02) & (dist <= 40))
    clover = save(np.dstack([Cp, Ap * (owner == 0) * 255]), "families-clover.webp", **at)
    blooms, _ = ndi.label(bloom)
    pads = []
    for k in np.unique(owner[owner > 0]):
        pads.append({**save(np.dstack([Cp, Ap * (owner == k) * 255]), f"families-pad-{len(pads) + 1}.webp",
                            quiet=True, **at), "id": int(k)})
    for f in range(1, blooms.max() + 1):
        mine = blooms == f
        ring = ndi.binary_dilation(mine, iterations=14) & ~mine
        under = np.bincount(owner[ring], minlength=owner.max() + 1)
        under[0] = 0
        pad = next(p for p in pads if p["id"] == int(np.argmax(under)))
        part = np.clip(g(ndi.binary_dilation(mine, iterations=3).astype(np.float32), 0.8), 0, 1)
        flower = save(np.dstack([C, A * m * part * 255]), f"families-flower-{f}.webp", **at)
        # (and the middle of it, where it turns as it rocks: a share of its own size)
        ys, xs = np.nonzero(mine)
        flower["ox"] = round(((xs.mean() - FAMILIES_LEFT) / W - flower["x"]) / flower["w"], 3)
        flower["oy"] = round(((ys.mean() - FAMILIES_ABOVE) / H - flower["y"]) / flower["h"], 3)
        pad["flower"] = flower
    for p in pads:
        del p["id"]
    print("pads", len(pads), sum(os.path.getsize(os.path.join(ASSETS, p["file"])) for p in pads))
    json.dump({"layers": layout, "petals": petals, "lotus": {"clover": clover, "pads": pads}},
              open(os.path.join(ASSETS, "families-layers.json"), "w"), indent=1)

    # the water may move everywhere on the pond (red), nothing on it floats with it (green, and
    # blue its timing, are none): small, as it is the same all over
    pond = np.zeros((8, 8, 3), np.uint8)
    pond[..., 0] = 255
    Image.fromarray(pond, "RGB").save(os.path.join(ASSETS, "families-pond.png"))

    if preview:  # the pond, each layer on grey, the rebuilt picture and the picture
        tiles = [back] + [np.full_like(P, 70) * (1 - layers[m][1][..., None]) + layers[m][0] * layers[m][1][..., None]
                          for m in FAMILIES_LAYERS] + [B, P]
        Image.fromarray(np.clip(np.concatenate(tiles, 1), 0, 255).astype(np.uint8)).resize((len(tiles) * 338, 600)).save(preview)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 scripts/make_families_layers.py <folder of layers>")
    make_families_layers(sys.argv[1], os.environ.get("FAMILIES_PREVIEW"))
