"""Builds the helper textures the WebGL sky needs from src/assets/sky.webp.

  sky-color.png  softly blurred sky colour (tints the mist and distant haze)
  sky-depth.png  r = depth map, white = near (2.5D parallax); g = lit cloud edges (where clouds churn)
  noise.png      tileable fractal noise: r = large shapes, g = medium, b = fine detail
  clouds.json    the painting split into individual clouds, so each can move on its own

and, from src/assets/invitation.webp (which itself is never modified):
  invitation-depth.webp   the artwork with gentle depth of field: background and foliage softened,
                          the couple, the typography and the golden architecture left sharp
  flowers-left.webp / flowers-right.webp   out-of-focus blossoms for the foreground corners

Run from the project root:  python3 scripts/make_textures.py   (needs numpy, scipy + Pillow)
"""
import json
import os
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ASSETS = os.path.join(ROOT, "src", "assets")


def blur(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255


def make_aux():
    rgb = np.asarray(Image.open(os.path.join(ASSETS, "sky.webp")).convert("RGB")).astype(np.float32) / 255
    h, w = rgb.shape[:2]
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)

    # Lit cloud tops: brighter than their surroundings.
    tops = np.clip((lum - blur(lum, 45) + 0.015) / 0.07, 0, 1) * np.clip((lum - 0.45) / 0.18, 0, 1)
    tops = blur(tops, 10)
    # Extend each lit top down over the shadowed body of the same cloud bank.
    mass = tops.copy()
    for _ in range(90):
        mass = np.maximum(mass, np.roll(mass, 1, axis=0) * 0.988)
    mass[:2] = tops[:2]
    mass = blur(mass, 18)
    mass = (mass - mass.min()) / (mass.max() - mass.min() + 1e-6)

    vertical = np.linspace(0, 1, h, dtype=np.float32)[:, None] * np.ones((1, w), np.float32)
    depth = 0.15 + 0.4 * vertical + 0.55 * mass
    depth = blur(np.clip(depth, 0, 1), 22)
    depth = (depth - depth.min()) / (depth.max() - depth.min())

    small = (160, 284)
    col = Image.fromarray((rgb * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(14)).resize(small, Image.LANCZOS)
    dep = Image.fromarray((depth * 255).astype(np.uint8)).resize(small, Image.LANCZOS)
    edge = blur(np.clip(tops * 1.6, 0, 1), 6)
    edge = Image.fromarray((edge * 255).astype(np.uint8)).resize(small, Image.LANCZOS)
    zero = Image.new("L", small, 0)
    col.save(os.path.join(ASSETS, "sky-color.png"), optimize=True)
    Image.merge("RGB", (dep, edge, zero)).save(os.path.join(ASSETS, "sky-depth.png"), optimize=True)
    return depth


def segment_clouds(depth, grid=(96, 170)):
    """Split the painting into individual clouds: one per lit cumulus heap, plus the
    shadowed body hanging beneath it. Boundaries fall in the darker gaps between clouds."""
    im = Image.open(os.path.join(ASSETS, "sky.webp")).convert("RGB")
    W, H = im.size
    q = 4
    w, h = W // q, H // q
    rgb = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    g = ndi.gaussian_filter
    tops = g(np.clip((lum - g(lum, 11) + 0.015) / 0.07, 0, 1) * np.clip((lum - 0.45) / 0.18, 0, 1), 1.5)

    # One seed per heap of lit cloud tops.
    st = g(tops, 6)
    peaks = (st == ndi.maximum_filter(st, size=(34, 64))) & (st > 0.16)
    sy, sx = np.nonzero(peaks)
    n = len(sy)

    # Each lit pixel belongs to its nearest seed (rows are wide and short, so weight vertical distance).
    yy, xx = np.mgrid[0:h, 0:w]
    near = np.stack([((yy - y) * 1.8) ** 2 + (xx - x) ** 2 for y, x in zip(sy, sx)]).argmin(0)
    lit = tops > 0.28

    # Ownership cost: a cloud reaches far down over its own shadowed body, only a little upward.
    costs = []
    for k in range(n):
        m = lit & (near == k)
        m[max(0, sy[k] - 1):sy[k] + 2, max(0, sx[k] - 1):sx[k] + 2] = True
        best = np.full((h, w), 1e9, np.float32)
        for s in range(-6, 33, 2):
            sh = np.zeros_like(m)
            if s >= 0:
                sh[s:] = m[:h - s]
            else:
                sh[:h + s] = m[-s:]
            if sh.any():
                pen = 0.3 * s if s >= 0 else 1.6 * -s
                best = np.minimum(best, ndi.distance_transform_edt(~sh) + pen)
        costs.append(best)
    labels = np.stack(costs).argmin(0)

    dsmall = np.asarray(Image.fromarray((depth * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)) / 255
    clouds = []
    for k in range(n):
        region = labels == k
        wts = tops * region + 1e-4 * region
        cy, cx = ndi.center_of_mass(wts)
        litk = region & lit
        dk = float(np.median(dsmall[litk])) if litk.any() else float(np.median(dsmall[region]))
        clouds.append({
            "x": round(float(cx + 0.5) / w, 4),
            "y": round(float(cy + 0.5) / h, 4),
            "depth": round(dk, 3),
            "size": round(float(np.sqrt(region.mean())), 3),
        })

    gw, gh = grid
    lab = np.asarray(Image.fromarray(labels.astype(np.uint8)).resize((gw, gh), Image.NEAREST))
    data = {
        "w": gw,
        "h": gh,
        "labels": "".join(chr(65 + int(v)) for v in lab.ravel()),
        "clouds": clouds,
    }
    with open(os.path.join(ASSETS, "clouds.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
    return n


def fbm_tile(n, base, octaves, seed, gain=0.5, billow=False):
    """Periodic fractal noise via band-limited FFT synthesis, so the tile repeats seamlessly."""
    rng = np.random.default_rng(seed)
    fx = np.fft.fftfreq(n)[:, None]
    fy = np.fft.fftfreq(n)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2)
    out = np.zeros((n, n))
    amp = 1.0
    for i in range(octaves):
        fc = base / n * (2 ** i)
        band = np.exp(-((np.log2(np.maximum(f, 1e-9)) - np.log2(fc)) ** 2) / (2 * 0.5 ** 2))
        o = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * band))
        o /= o.std()
        out += amp * ((0.8 - np.abs(o)) if billow else o)
        amp *= gain
    out = (out - out.mean()) / out.std()
    return np.clip(0.5 + out * 0.17, 0, 1)


def make_noise():
    n = 256
    r = fbm_tile(n, 3, 5, 3)
    g = fbm_tile(n, 6, 5, 5, gain=0.55)
    b = 0.6 * fbm_tile(n, 10, 4, 9, gain=0.55) + 0.4 * fbm_tile(n, 10, 4, 13, billow=True)
    b = np.clip(0.5 + (b - b.mean()) / b.std() * 0.17, 0, 1)
    img = np.dstack([r, g, b])
    Image.fromarray((img * 255).astype(np.uint8), "RGB").save(os.path.join(ASSETS, "noise.png"), optimize=True)


def invitation_masks(W, H):
    """Masks over the invitation (the 1125 x 2000 phone-shaped version), measured in its own
    pixels: what must stay sharp."""
    from PIL import ImageDraw

    def poly(polys):
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        for pts in polys:
            d.polygon([(x * W / 1125, y * H / 2000) for x, y in pts], fill=255)
        return np.asarray(m) > 0

    text = poly([[(160, 320), (960, 320), (960, 980), (160, 980)]])
    couple = poly([
        [(690, 1000), (800, 985), (900, 1010), (1000, 1060), (1125, 1090), (1125, 1385), (990, 1390),
         (900, 1365), (820, 1405), (795, 1565), (715, 1575), (730, 1430), (765, 1320), (755, 1185),
         (695, 1115)],                                                               # Radha
        [(410, 1490), (520, 1455), (620, 1495), (700, 1515), (795, 1495), (810, 1600), (785, 1700),
         (805, 2000), (370, 2000), (245, 1960), (295, 1850), (395, 1700), (415, 1600)],  # Krishna
    ])
    return text, couple


def make_invitation_text(preview=None):
    """Lifts the lettering off the invitation, so the card can animate it:
      invitation-plain.webp      the picture with the lettering, and the dark haze painted behind
                                 it, taken away and plain sky painted back (all else untouched)
      invitation-text-N.webp     the lettering's light, line by line (ornaments, "The Wedding of",
                                 each name, "and"), glow included, on black: the card adds it to
                                 the sky with a "screen" blend
      invitation-text.json       where each line sits, as fractions of the picture, and which
                                 lines are the names
    Added (screen) over invitation-plain, the lines give back the lettering just as it was, on
    plain sky instead of the dark haze."""
    from scipy.ndimage import gaussian_filter, median_filter, zoom
    src = Image.open(os.path.join(ASSETS, "invitation.webp")).convert("RGB")
    W, H = src.size
    im = np.asarray(src).astype(np.float32)
    sx, sy = W / 1125, H / 2000
    x0, y0, x1, y1 = int(105 * sx), int(300 * sy), int(962 * sx), int(1005 * sy)   # the lettering
    reg = im[y0:y1, x0:x1]
    h, w = reg.shape[:2]
    lum = reg.mean(-1)

    # the sky behind: a wide median (the lettering is too thin to sway it), at quarter size
    small = lum[::4, ::4]
    sky = zoom(median_filter(small, size=15), (h / small.shape[0], w / small.shape[1]), order=1)[:h, :w]
    lift = lum - sky
    hue, sat, val = hsv(reg / 255)
    # the lettering: cream and gold strokes standing out from the sky. The pink flowers and green
    # leaves on the pillar beside it are bright too, so they are left out by their colour.
    letter = (lift > 3.5) & (sat < 0.6) & ((hue < 65) | (hue > 325)) & (val > 0.55)
    col = np.arange(w)[None, :] + x0                      # in the picture's own pixels
    # the pillar's flowers: green leaves, and the pink blossoms right among them (the sky is pink
    # too, so only pink near leaves counts), only at the right
    leaves = (hue > 65) & (hue < 175) & (sat > 0.22) & (col > 860 * sx)
    leaves = ndi.binary_opening(leaves, iterations=1)
    blossom = (sat > 0.35) & ((hue > 300) | (hue < 15)) & (val > 0.8) & ndi.binary_dilation(leaves, iterations=22)
    flower = ndi.binary_dilation(leaves | blossom, iterations=4)
    letter = ndi.binary_opening(letter & ~flower, iterations=1)
    # and the fine gold lines beside "and", too thin for the opening above: anything clearly
    # brighter than the sky
    letter |= (lift > 8) & ~flower
    # the gilded pillar is gold too: drop any tall piece joined to the right edge (no letter is
    # taller than 200 px)
    lab, n = ndi.label(letter)
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        if sl[1].stop >= w - 2 and sl[0].stop - sl[0].start > 200 * sy:
            letter[lab == i] = False
    # and stray specks of noise (a few pixels on their own)
    lab, n = ndi.label(letter)
    sizes = ndi.sum(letter, lab, range(1, n + 1))
    letter &= np.isin(lab, np.flatnonzero(sizes >= 6) + 1)
    # with its glow: the light around each stroke
    mark = ndi.distance_transform_edt(~letter) < 24 * sx
    mark = ndi.binary_closing(mark, iterations=4) & ~flower
    # and the dark smoky haze painted behind the titles, which is taken away too: everything
    # within a generous margin of the lettering
    haze = ndi.distance_transform_edt(~letter) < 60 * sx
    haze = ndi.binary_fill_holes(ndi.binary_closing(haze, iterations=12)) & ~flower
    # by the pillar the only lettering is the end of "Krishna": leave its flowers above and below
    row = np.arange(h)[:, None] + y0
    pillar = (col > 860 * sx) & ((row < 735 * sy) | (row > 885 * sy))
    mark &= ~pillar
    haze &= ~pillar
    # the plain sky, without the lettering or its haze: the open sky around it, spread smoothly
    # inwards (from near to far: where little open sky is near, reach further out for it), with
    # the picture's own fine grain so it doesn't look too clean
    keep = (~haze).astype(np.float32)
    fill = None
    for sigma in (320, 160, 80, 40):
        den = gaussian_filter(keep, sigma, mode="nearest")
        est = np.stack([gaussian_filter(reg[..., c] * keep, sigma, mode="nearest") for c in range(3)], -1) \
            / np.maximum(den, 1e-6)[..., None]
        trust = np.clip(den / 0.2, 0, 1)[..., None]
        fill = est if fill is None else trust * est + (1 - trust) * fill
    grain = reg - np.stack([gaussian_filter(reg[..., c], 1.5) for c in range(3)], -1)
    noise_sd = float(grain[~haze].std())
    rng = np.random.default_rng(3)
    fill += gaussian_filter(rng.standard_normal((h, w)), 0.6)[..., None] * noise_sd * 1.2
    inside = np.clip(ndi.distance_transform_edt(haze) / 28.0, 0, 1)
    inside = (inside * inside * (3 - 2 * inside))[..., None]
    clean = reg * (1 - inside) + fill * inside

    # the lettering's light, on black, added to the plain sky with a "screen" blend
    # (255 - (255 - sky) * (1 - L)): it can only ever brighten, so the titles glow straight out of
    # the sky with nothing dark around them, while they fade in and at rest
    light = np.where(reg > clean, np.clip(1 - (255 - reg) / np.maximum(255 - clean, 1), 0, 1), 0)
    light[~mark] = 0
    a = light.max(-1)

    plain = im.copy()
    plain[y0:y1, x0:x1] = clean
    Image.fromarray(np.clip(plain, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "invitation-plain.webp"), "WEBP", quality=94, method=6)

    # split into lines at the gaps between their bright strokes (not their glow or shadow)
    strokes = ((val > 0.86) & (sat < 0.35) & ((hue < 65) | (hue > 330)) & mark).sum(1)
    rows = np.flatnonzero(strokes > 1)
    breaks = np.flatnonzero(np.diff(rows) > 3)
    starts = [rows[0]] + [rows[b + 1] for b in breaks]
    ends = [rows[b] for b in breaks] + [rows[-1]]
    bands = []
    for s0, e0 in zip(starts, ends):
        if bands and e0 - s0 < 15 * sy:                  # a sliver: part of the line above
            bands[-1] = (bands[-1][0], e0)
        else:
            bands.append((s0, e0))
    cuts = [0] + [int((bands[i][1] + bands[i + 1][0]) // 2) for i in range(len(bands) - 1)] + [h]
    heights = [b[1] - b[0] for b in bands]
    names = set(np.argsort(heights)[-2:].tolist())                          # the two tallest lines
    layout, old = [], [f for f in os.listdir(ASSETS) if f.startswith("invitation-text-")]
    for f in old:
        os.remove(os.path.join(ASSETS, f))
    for i in range(len(bands)):
        t, b = cuts[i], cuts[i + 1]
        ys, xs = np.nonzero(a[t:b] > 1 / 255)
        if not len(ys):
            continue
        l, r = xs.min(), xs.max() + 1
        name = f"invitation-text-{i + 1}.webp"
        Image.fromarray(np.clip(light[t:b, l:r] * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(
            os.path.join(ASSETS, name), "WEBP", quality=94, method=6)
        layout.append({"file": name, "name": i in names,
                       "x": round((x0 + l) / W, 5), "y": round((y0 + t) / H, 5),
                       "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)})
    json.dump({"lines": layout}, open(os.path.join(ASSETS, "invitation-text.json"), "w"), indent=1)

    if preview:  # the plain sky | the lettering's light | the two together | the original
        back = 255 - (255 - clean) * (1 - light)
        err = np.abs(back - reg)[(light.max(-1) > 0)].max() if light.max() > 0 else 0
        Image.fromarray(np.clip(np.concatenate([clean, light * 255, back, reg], 1), 0, 255).astype(np.uint8)).save(preview)
        print("lines", len(layout), [(l["file"], l["name"]) for l in layout], "strokes rebuilt, max error", round(float(err), 2))
    return layout


def make_invitation_layers():
    im = Image.open(os.path.join(ASSETS, "invitation.webp")).convert("RGB")
    W, H = im.size
    rgb = np.asarray(im).astype(np.float32) / 255
    # the page shows the lettering as separate, animated layers (make_invitation_text), so the
    # softened picture is made from the picture without it
    plain_path = os.path.join(ASSETS, "invitation-plain.webp")
    plain = np.asarray(Image.open(plain_path).convert("RGB")).astype(np.float32) / 255 \
        if os.path.exists(plain_path) else rgb
    hsv = np.asarray(im.convert("HSV")).astype(np.float32) / 255
    hue, sat, val = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
    g = ndi.gaussian_filter
    text, couple = invitation_masks(W, H)
    xx = np.mgrid[0:H, 0:W][1]

    # ---- palace depth: soften what lies behind, keep the subjects and the gilded stone crisp
    stone = (hue > 16) & (hue < 48) & (sat > 0.45) & (val > 0.66) & (xx > 0.7 * W)
    stone = ndi.binary_opening(stone, iterations=1)
    stone = ndi.binary_dilation(stone, iterations=3)
    sharp = text | ndi.binary_dilation(couple, iterations=8) | stone
    soften = 1.0 - g(sharp.astype(np.float32), 9)
    soften = np.clip(soften, 0, 1)[..., None]
    blurred = np.stack([g(plain[..., c], 2.4) for c in range(3)], -1)
    depth = plain * (1 - soften) + blurred * soften
    Image.fromarray((np.clip(depth, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
        os.path.join(ASSETS, "invitation-depth.webp"), "WEBP", quality=92, method=6)

    # ---- foreground blossoms, out of focus: cut from the artwork's own flowers
    texture = np.sqrt(np.maximum(g(rgb.mean(-1) ** 2, 3) - g(rgb.mean(-1), 3) ** 2, 0))
    bloom = ((hue > 285) | (hue < 25)) & (sat > 0.16) & (val > 0.5) & (texture > 0.03)
    leaf = (hue > 12) & (hue < 175) & (sat > 0.2) & (val > 0.12) & (val < 0.7)
    plant = (bloom | leaf) & ~ndi.binary_dilation(couple | text, iterations=4)
    plant = ndi.binary_closing(plant, iterations=3)

    def sprite(name, box, blur, flip=False):
        """Blossoms cut organically (with the leaves right around them), fading away from the
        bottom corner they sit in, then thrown out of focus."""
        x0, y0, x1, y1 = [int(v) for v in (box[0] * W / 1125, box[1] * H / 2000, box[2] * W / 1125, box[3] * H / 2000)]
        crop = rgb[y0:y1, x0:x1]
        b = bloom[y0:y1, x0:x1]
        near_bloom = ndi.binary_dilation(b, iterations=10)
        a = np.maximum(g(ndi.binary_dilation(b, iterations=3).astype(np.float32), 2.5),
                       g((leaf[y0:y1, x0:x1] & near_bloom).astype(np.float32), 3) * 0.75)
        a = a * ~ndi.binary_dilation(couple | text, iterations=4)[y0:y1, x0:x1]
        hh, ww = a.shape
        # strongest in the corner (bottom-left of the crop), fading towards the inside
        yy, xx2 = np.mgrid[0:hh, 0:ww]
        r = np.hypot(xx2 / ww, (hh - 1 - yy) / hh)
        a = a * np.clip((1.05 - r) / 0.45, 0, 1)
        if flip:
            crop, a = crop[:, ::-1], a[:, ::-1]
        pad = int(blur * 3)
        rgba = np.zeros((hh + 2 * pad, ww + 2 * pad, 4), np.float32)
        rgba[pad:pad + hh, pad:pad + ww, :3] = crop * a[..., None]   # premultiplied while blurring
        rgba[pad:pad + hh, pad:pad + ww, 3] = a
        for c in range(4):
            rgba[..., c] = g(rgba[..., c], blur)
        out = np.zeros_like(rgba)
        out[..., 3] = np.clip(rgba[..., 3] * 1.25, 0, 1)
        out[..., :3] = rgba[..., :3] / np.maximum(rgba[..., 3:], 1e-4)
        out[..., :3] = np.clip(out[..., :3] * 1.06, 0, 1)            # a touch brighter, nearer the light
        Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, f"{name}.webp"), "WEBP", quality=88, method=6)

    # both from the flowering bush in the bottom-left corner (the right one mirrored)
    sprite("flowers-left", (0, 1600, 420, 2000), blur=7)
    sprite("flowers-right", (20, 1560, 340, 1900), blur=7, flip=True)


def make_families_text(preview=None):
    """The lotus page's wording, lifted off as light, line by line, so the card can place it on
    the plain background (families-plain.webp) and animate it. families.webp is the same picture
    with the wording on it; the two differ only by the wording and a faint grain, so the wording
    is exactly what the worded picture adds to the plain one near the letters:
      families-text-N.webp   each line's light, on black (the card adds it with a "screen" blend)
      families-text.json     where each line sits, as fractions of the picture, top to bottom"""
    plain = np.asarray(Image.open(os.path.join(ASSETS, "families-plain.webp")).convert("RGB")).astype(np.float32)
    worded = np.asarray(Image.open(os.path.join(ASSETS, "families.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = plain.shape  # 1125 x 2000
    sx, sy = W / 1125, H / 2000
    x0, y0, x1, y1 = int(230 * sx), int(400 * sy), int(975 * sx), int(1490 * sy)   # the wording
    bg, tx = plain[y0:y1, x0:x1], worded[y0:y1, x0:x1]
    h, w = bg.shape[:2]
    lift = tx.mean(-1) - bg.mean(-1)
    letter = ndi.binary_opening(lift > 18, iterations=1)
    lab, n = ndi.label(letter)
    sizes = ndi.sum(letter, lab, range(1, n + 1))
    letter &= np.isin(lab, np.flatnonzero(sizes >= 8) + 1)            # not stray grain
    mark = ndi.distance_transform_edt(~letter) < 24 * sx                # the letters and their glow
    light = np.where(tx > bg, np.clip(1 - (255 - tx) / np.maximum(255 - bg, 1), 0, 1), 0)
    light[~mark] = 0

    # lines, at the gaps between their bright strokes
    strokes = (lift > 40).sum(1)
    rows = np.flatnonzero(strokes > 1)
    breaks = np.flatnonzero(np.diff(rows) > 3)
    starts = [rows[0]] + [rows[b + 1] for b in breaks]
    ends = [rows[b] for b in breaks] + [rows[-1]]
    bands = []
    for s0, e0 in zip(starts, ends):
        if bands and e0 - s0 < 12 * sy:
            bands[-1] = (bands[-1][0], e0)
        else:
            bands.append((s0, e0))
    cuts = [0] + [int((bands[i][1] + bands[i + 1][0]) // 2) for i in range(len(bands) - 1)] + [h]
    for f in [f for f in os.listdir(ASSETS) if f.startswith("families-text-")]:
        os.remove(os.path.join(ASSETS, f))
    layout = []
    for i in range(len(bands)):
        t, b = cuts[i], cuts[i + 1]
        ys, xs = np.nonzero(light[t:b].max(-1) > 1 / 255)
        if not len(ys):
            continue
        l, r = xs.min(), xs.max() + 1
        name = f"families-text-{len(layout) + 1}.webp"
        Image.fromarray(np.clip(light[t:b, l:r] * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(
            os.path.join(ASSETS, name), "WEBP", quality=94, method=6)
        layout.append({"file": name, "x": round((x0 + l) / W, 5), "y": round((y0 + t) / H, 5),
                       "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)})
    json.dump({"lines": layout}, open(os.path.join(ASSETS, "families-text.json"), "w"), indent=1)
    if preview:  # the plain water | the wording's light | the two together | the worded picture
        back = 255 - (255 - bg) * (1 - light)
        print("lines", len(layout), [round(l["y"] * 2000) for l in layout],
              "rebuilt vs worded picture, mean difference", round(float(np.abs(back - tx).mean()), 2))
        Image.fromarray(np.clip(np.concatenate([bg, light * 255, back, tx], 1), 0, 255).astype(np.uint8)).save(preview)
    return layout


def make_families_shine(preview=None):
    """families-shine.webp: the strokes of "Wedding" on the lotus page (white, their shape in the
    alpha), for the gold light that sweeps across the word, and families-shine-glow.webp, their
    soft halo, for the bloom that travels with it. Made from its lettering layer
    (families-text-8.webp, which also holds the ornament beneath the word: the shine stops above
    it); it sits exactly over the top of that layer."""
    light = np.asarray(Image.open(os.path.join(ASSETS, "families-text-8.webp")).convert("RGB")).astype(np.float32) / 255
    lum = light @ np.array([0.299, 0.587, 0.114], np.float32)
    cut = int(round(lum.shape[0] * 236 / 346))
    alpha = np.clip((lum[:cut] - 0.3) / 0.4, 0, 1)
    alpha = alpha * alpha * (3 - 2 * alpha)
    alpha *= np.clip((cut - np.arange(cut)) / 14, 0, 1)[:, None]  # easing off above the cut
    rgba = np.zeros(alpha.shape + (4,), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(ASSETS, "families-shine.webp"), "WEBP", quality=90, method=6)
    print("families-shine.webp", rgba.shape[1], "x", rgba.shape[0], "of", light.shape[1], "x", light.shape[0],
          os.path.getsize(os.path.join(ASSETS, "families-shine.webp")))
    # and families-shine-glow.webp: the same letters softened into a halo, for the bloom of light
    # that travels with the shine
    rgba[..., 3] = np.clip(blur(alpha, 7) * 1.7 * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(ASSETS, "families-shine-glow.webp"), "WEBP", quality=85, method=6)
    print("families-shine-glow.webp", os.path.getsize(os.path.join(ASSETS, "families-shine-glow.webp")))
    if preview:
        Image.fromarray(rgba[..., 3]).save(preview)


def make_families_water(preview=None):
    """families-water.png, the lotus page's motion map (half resolution):
        r = where the water may move (white), fading to black around everything that must not
            ripple: the lotus flowers, lily pads and petals, the peacock feather and the stones
        g = what floats and bobs on the water (the lily pads, the lotus flowers, the peacock
            feather), each with a band of water around it that moves with it
        b = each floating piece's own timing (a random phase), so they bob out of step; the
            feather's is 1, so the shader can rock it about its middle
    Made from families-plain.webp, the picture without its wording (the wording is its own
    layer, so the water moves beneath it). Positions were measured on the earlier 941 x 1671
    version of the same picture, and are scaled to this one."""
    from PIL import ImageDraw
    src = Image.open(os.path.join(ASSETS, "families-plain.webp")).convert("RGB")
    W, H = src.size  # 1125 x 2000
    fx, fy = W / 941, H / 1671
    K = (fx + fy) / 2
    im = np.asarray(src).astype(np.float32) / 255
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    mx, mn = im.max(2), im.min(2)
    d = np.maximum(mx - mn, 1e-6)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    v = mx
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    yy, xx = np.mgrid[0:H, 0:W]
    xx = xx / fx                                         # in the measured version's pixels
    yy = yy / fy

    # lily pads, clover and stems, all along the left (the golden glints on the water are a
    # similar yellow, so position tells them apart)
    pads = ((xx < 545) & (yy < 425)) | ((xx < 340) & (yy < 1060))
    leaves = pads & (h > 44) & (h < 185) & (s > 0.28) & (v > 0.18)
    feather = (h > 150) & (h < 268) & (s > 0.25)                       # teal, blue, green barbs
    # lotus flowers and floating petals: solid bright pink shapes (the pink glow around the
    # golden glints is the same colour, but only in specks)
    blossom = (h > 320) & (h < 357) & (s > 0.33) & (v > 0.82)
    lab, n = ndi.label(blossom)
    sizes = ndi.sum(blossom, lab, range(1, n + 1))
    blossom = np.isin(lab, np.flatnonzero(sizes >= 80 * K * K) + 1)
    blossom = ndi.binary_fill_holes(ndi.binary_closing(blossom, iterations=3))

    # the feather's warm eye and gold quill sit inside the teal: close up its whole shape
    feather_box = (xx > 190) & (xx < 830) & (yy > 1215) & (yy < 1540)
    feather = ndi.binary_closing(feather & feather_box, structure=np.ones((3, 3)), iterations=12)
    feather = ndi.binary_fill_holes(feather)
    quill = Image.new("L", (W, H), 0)
    ImageDraw.Draw(quill).line([(420 * fx, 1330 * fy), (812 * fx, 1520 * fy)], fill=255, width=14)   # the quill tip
    feather |= np.asarray(quill) > 0

    # the stones, which are close in colour to the water: marked by hand
    stones = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(stones)
    for box in [(-10, 1358, 138, 1462), (-30, 1420, 92, 1535), (96, 1446, 280, 1565),
                (-20, 1505, 168, 1690), (152, 1552, 365, 1690), (335, 1605, 448, 1690),
                (435, 1612, 665, 1690), (795, 1578, 960, 1690)]:
        sd.ellipse((box[0] * fx, box[1] * fy, box[2] * fx, box[3] * fy), fill=255)

    still = (ndi.binary_dilation(leaves | blossom, iterations=2) | feather
             | (np.asarray(stones) > 0))
    still = ndi.binary_opening(still, iterations=1) | feather   # drop stray single pixels
    # moving water fades in over ~14px away from anything still, so nothing still is ever pulled
    # into the ripples
    dist = ndi.distance_transform_edt(~still) / K
    water = np.clip((dist - 4) / 14, 0, 1)
    water = water * water * (3 - 2 * water)
    out = Image.fromarray((water * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS)
    out = out.filter(ImageFilter.GaussianBlur(1))

    # the floating pieces: each lily pad (and its clover) on its own, a lotus joined to the pads
    # it rests on so the two never part
    floaters = ndi.binary_dilation(leaves | (blossom & pads), iterations=2)
    lab, n = ndi.label(ndi.binary_dilation(floaters, iterations=3)
                       | ndi.binary_dilation(blossom & pads, iterations=10))
    lab = np.asarray(Image.fromarray((lab * floaters).astype(np.int32)).resize((W // 2, H // 2), Image.NEAREST)).copy()
    # the feather floats too, as one piece
    feather_h = np.asarray(Image.fromarray(feather.astype(np.uint8) * 255).resize((W // 2, H // 2), Image.NEAREST)) > 0
    n += 1
    lab[feather_h] = n
    fy_, fx_ = np.nonzero(feather_h)
    print("feather middle (square units):", round((fx_.min() + fx_.max()) / 2 / (W // 2), 4),
          round((fy_.min() + fy_.max()) / 2 / (W // 2), 4))
    # how far each point is from the nearest piece, and from the next nearest (half-res pixels)
    d1 = np.full(lab.shape, 1e9, np.float32)
    d2 = np.full(lab.shape, 1e9, np.float32)
    near = np.zeros(lab.shape, np.int32)
    for i in range(1, n + 1):
        if not (lab == i).any():
            continue
        d = ndi.distance_transform_edt(lab != i).astype(np.float32)
        closer = d < d1
        d2 = np.where(closer, d1, np.minimum(d2, d))
        near = np.where(closer, i, near)
        d1 = np.where(closer, d, d1)
    # a piece carries the water within ~12px (full resolution) along with it, easing off by
    # ~30px, and never where it meets the band of a neighbour (so the water never tears)
    t1 = np.clip((d1 - 6) / 9, 0, 1)
    t2 = np.clip((d2 - d1) / 6, 0, 1)
    bob = (1 - t1 * t1 * (3 - 2 * t1)) * (t2 * t2 * (3 - 2 * t2))
    # the stones never move, however near the feather they lie
    stones_h = np.asarray(Image.fromarray(np.asarray(stones)).resize((W // 2, H // 2), Image.NEAREST)) > 0
    t3 = np.clip((ndi.distance_transform_edt(~stones_h) - 2) / 6, 0, 1)
    bob *= t3 * t3 * (3 - 2 * t3)
    phase = np.random.default_rng(11).random(n + 1) * 0.97
    phase[n] = 1.0
    timing = phase[near]
    rgb = np.stack([np.asarray(out), np.clip(bob * 255, 0, 255).astype(np.uint8),
                    (timing * 255).astype(np.uint8)], -1)
    Image.fromarray(rgb, "RGB").save(os.path.join(ASSETS, "families-water.png"), optimize=True)
    if preview:  # the map over the picture: still areas red, floating pieces green
        p = np.asarray(src).astype(np.float32)
        p[..., 0] = p[..., 0] * water + (1 - water) * 255
        fb = np.asarray(Image.fromarray((bob * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)) / 255.0
        p[..., 1] = p[..., 1] * (1 - 0.6 * fb) + 255 * 0.6 * fb
        Image.fromarray(p.astype(np.uint8)).save(preview)


def hsv(im):
    """hue in degrees, saturation and value (0-1) of an RGB float image"""
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    mx, mn = im.max(2), im.min(2)
    d = np.maximum(mx - mn, 1e-6)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, s, mx


def make_invitation_motion(preview=None):
    """invitation-motion.png, the invitation's flowers in the breeze (half resolution), in the
    same layout as festivities-motion.png: g = how freely each part may sway (r and b unused).
    The vines hanging down the golden pillar move most at their tips, the blossoms along Radha's
    balcony a little, the bush in the bottom-left corner most at its top. Radha, Krishna and the
    gilded pillar and balcony stay perfectly still. Made from invitation-plain.webp (the picture
    as the page shows it, without its lettering), so the lettering is never taken for blossoms."""
    from PIL import ImageDraw
    src = Image.open(os.path.join(ASSETS, "invitation-plain.webp")).convert("RGB")
    W, H = src.size  # 1125 x 2000
    im = np.asarray(src).astype(np.float32) / 255
    h, s, v = hsv(im)
    yy, xx = np.mgrid[0:H, 0:W]
    sx, sy = W / 1125, H / 2000
    K = 1.18

    def px(n):
        return max(1, int(round(n * K)))

    def box(x0, y0, x1, y1):
        return (xx >= x0 * sx) & (xx < x1 * sx) & (yy >= y0 * sy) & (yy < y1 * sy)

    # blossoms and leaves: the sky here is pink too, so a blossom must also be textured (petals,
    # centres and edges), where the sky is smooth
    lum = im.mean(-1)
    g = ndi.gaussian_filter
    texture = np.sqrt(np.maximum(g(lum ** 2, 3) - g(lum, 3) ** 2, 0))
    pink = (h > 295) & (h < 355) & (s > 0.3) & (v > 0.45) & (texture > 0.035)
    leaf = (h > 50) & (h < 170) & (s > 0.25) & (v > 0.12)
    bloom = ndi.binary_closing(pink | leaf, iterations=2)

    # (the lettering is its own layer over plain sky, so the flowers beside it may move)
    text, couple = invitation_masks(W, H)
    still = ndi.binary_dilation(couple, iterations=px(8))
    # the gilded pillar, its capital and the carved balcony, pale where the sun catches them:
    # rigid gold. Only its solid surfaces count, so the flowers on it still move.
    stone = (h > 16) & (h < 60) & (s > 0.15) & (v > 0.5) & (xx > 0.74 * W) & ~leaf & ~pink
    stone = ndi.binary_opening(stone, iterations=px(4))

    vine = bloom & box(560, 0, 1125, 1380)               # hanging from the top, down the pillar
    balcony = bloom & box(780, 1380, 1125, 2000)         # along Radha's balcony
    bush = bloom & box(0, 1560, 470, 2000)               # the bush in the bottom-left corner
    from_top = yy.astype(np.float32)
    from_pillar = np.abs(xx - 1030.0 * sx)
    reach_vine = np.clip(np.minimum(from_top, np.where(yy > 230 * sy, from_pillar, 1e9)) / (230 * K), 0.3, 1)
    reach_balcony = np.clip(np.abs(xx - 1000.0 * sx) / (130 * K), 0.25, 0.8)
    reach_bush = np.clip((H - yy) / (300 * K), 0.25, 1)
    sway = np.zeros((H, W), np.float32)
    for part, reach, grow in ((vine, reach_vine, 20), (balcony, reach_balcony, 14), (bush, reach_bush, 18)):
        part = ndi.binary_opening(part, iterations=1)
        halo = blur(ndi.binary_dilation(part, iterations=px(grow)).astype(np.float32), 3 * K)
        sway = np.maximum(sway, halo * reach)
    sway *= 1 - blur(still.astype(np.float32), 5 * K)
    sway *= 1 - blur(ndi.binary_dilation(stone, iterations=px(1)).astype(np.float32), 5 * K)
    sway = np.clip(sway, 0, 1)

    rgb = np.stack([np.zeros_like(sway), sway, np.zeros_like(sway)], 2)
    out = Image.fromarray((rgb * 255).astype(np.uint8), "RGB").resize((W // 2, H // 2), Image.LANCZOS)
    out.save(os.path.join(ASSETS, "invitation-motion.png"), optimize=True)
    if preview:  # swaying parts tinted green
        p = np.asarray(src).astype(np.float32)
        p[..., 1] = p[..., 1] * (1 - 0.7 * sway) + 255 * 0.7 * sway
        Image.fromarray(p.astype(np.uint8)).save(preview)


def make_festivities_motion(preview=None):
    """festivities-motion.png, the moving parts of the festivities page (half resolution):
      r  the pool: ripples (fading out around the steps, Radha's skirt, the lotus and the swan)
      g  flowers and leaves swaying in the breeze; brighter = freer to move (the tips of the
         hanging vines move most, where they hang from or cling to the pillar hardly at all)
      b  lotus flowers floating on the water, gently bobbing
    Radha, Krishna, the lettering, the pillar and the steps stay perfectly still."""
    from PIL import ImageDraw
    src = Image.open(os.path.join(ASSETS, "festivities.webp")).convert("RGB")
    W, H = src.size  # 1125 x 2000 (phone-shaped)
    im = np.asarray(src).astype(np.float32) / 255
    h, s, v = hsv(im)
    yy, xx = np.mgrid[0:H, 0:W]
    # positions below are measured on this picture; distances were tuned on a smaller version
    # of the artwork and are scaled by K to suit this one
    K = 1.18

    def px(n):
        return max(1, int(round(n * K)))

    def box(x0, y0, x1, y1):
        return (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)

    def shape(points):
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon(points, fill=255)
        return np.asarray(m) > 0

    def ovals(boxes):
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        for b in boxes:
            d.ellipse(b, fill=255)
        return np.asarray(m) > 0

    pink = (h > 295) & (h < 352) & (s > 0.3) & (v > 0.4)
    leaf = (h > 60) & (h < 165) & (s > 0.28) & (v > 0.12)
    bloom = pink | leaf

    # --- the lettering: never moved, and nothing moving may come near it
    text_box = box(100, 60, 900, 1095)
    lettering = text_box & (v > 0.5) & (s < 0.55) & ((h < 70) | (h > 330))
    lettering = ndi.binary_dilation(lettering, iterations=px(14))

    # --- flowers and leaves in the breeze, and how freely each part may move
    vine = bloom & box(660, 0, W, 600)                  # hanging from the top, along the pillar
    pillar = bloom & box(960, 600, W, 975)              # climbing the pillar
    ledge = bloom & box(1030, 1490, W, 1630)            # beside Krishna
    # distance from where the vines hang (the top edge) or cling (the pillar), in pixels
    from_top = yy.astype(np.float32)
    from_pillar = np.abs(xx - 1095.0)
    reach_vine = np.clip(np.minimum(from_top, np.where(yy > 190, from_pillar, 1e9)) / (230 * K), 0.3, 1)
    reach_pillar = np.clip(from_pillar / (110 * K), 0.25, 1)
    sway = np.zeros((H, W), np.float32)
    for part, reach, grow in ((vine, reach_vine, 22), (pillar, reach_pillar, 18), (ledge, 0.35, 12)):
        part = ndi.binary_opening(part, iterations=1)
        # room around each sprig to move into (the plain night sky around it)
        halo = blur(ndi.binary_dilation(part, iterations=px(grow)).astype(np.float32), 3 * K)
        sway = np.maximum(sway, halo * reach)
    sway *= 1 - blur(lettering.astype(np.float32), 4 * K)
    # the pillar's stone stays rigid: the flowers move over it, but it never bends. Only its solid
    # surfaces count (the little glimpses of stone between flowers move with them, so the flowers
    # never flicker against a still gap), with a soft edge so the motion fades out smoothly
    stone = box(960, 140, W, 1450) & (s < 0.32) & (v > 0.28) & ~bloom
    stone = ndi.binary_opening(stone, iterations=px(5))
    sway *= 1 - blur(ndi.binary_dilation(stone, iterations=px(1)).astype(np.float32), 6 * K)

    # --- the pool: below the steps, from Radha's skirt to the right edge and down to the bottom
    # (the upper step ends at y≈1698, the lower step at y≈1765, Krishna's dupatta at y≈1770)
    pool = box(250, 1700, 613, H) | box(613, 1767, 905, H) | box(905, 1772, W, H)
    # her skirt spreads over the water: brighter (or, in its magenta folds, more saturated)
    # than the purple water, inside a rough outline of where she sits
    radha_area = shape([(0, 1240), (330, 1240), (420, 1500), (500, 1700), (560, 1790), (588, 1835),
                        (578, 1860), (512, 1872), (507, 1917), (440, 1927), (330, 1937), (250, 1947), (0, 1947)])
    radha = radha_area & ((v > 0.46) | (s > 0.74) | (s < 0.36))
    radha = ndi.binary_fill_holes(ndi.binary_closing(radha, iterations=px(4)))
    swan = ovals([(995, 1655, 1135, 1815)])
    # lotus flowers and pads on the water (their pink reflections are water). The pale lotus by
    # the steps are the stone's own colour, so they are outlined by hand; the big ones in the
    # bottom corner stand out by colour.
    shapes = ovals([(527, 1702, 588, 1742), (494, 1732, 616, 1751),      # lotus by the upper step
                    (601, 1748, 692, 1805), (560, 1790, 733, 1817),      # lotus on the big pad
                    (848, 1755, 883, 1778), (844, 1931, 900, 1967)])     # two small ones
    lotus_pink = (h > 300) & (h < 355) & (s > 0.4) & (v > 0.5)
    pad = (h > 30) & (h < 165) & (s > 0.25) & (v > 0.25)
    corner = (lotus_pink | pad) & box(890, 1840, W, H)
    floating = shapes | corner
    floating = ndi.binary_fill_holes(ndi.binary_closing(floating, iterations=px(3)))
    lab, n = ndi.label(floating)
    sizes = ndi.sum(floating, lab, range(1, n + 1))
    floating = np.isin(lab, np.flatnonzero(sizes >= 40 * K * K) + 1)
    still = ~pool | radha | swan | floating
    still = ndi.binary_opening(still, iterations=1) | ~pool | swan | floating
    dist = ndi.distance_transform_edt(~still) / K
    water = np.clip((dist - 3) / 12, 0, 1)
    water = water * water * (3 - 2 * water)
    bob = blur(ndi.binary_dilation(floating, iterations=px(6)).astype(np.float32), 2 * K)

    rgb = np.stack([water, np.clip(sway, 0, 1), bob], 2)
    out = Image.fromarray((rgb * 255).astype(np.uint8), "RGB").resize((W // 2, H // 2), Image.LANCZOS)
    out.save(os.path.join(ASSETS, "festivities-motion.png"), optimize=True)
    if preview:  # water tinted red, swaying flowers green, floating lotus blue
        p = np.asarray(src).astype(np.float32)
        for c, m in enumerate((water, np.clip(sway, 0, 1), bob)):
            p[..., c] = p[..., c] * (1 - 0.7 * m) + 255 * 0.7 * m
        Image.fromarray(p.astype(np.uint8)).save(preview)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["families-text"]:  # only the lotus page's wording
        make_families_text(os.environ.get("TEXT_PREVIEW"))
        sys.exit()
    if sys.argv[1:] == ["families-shine"]:  # only the shine across "Wedding" on the lotus page
        make_families_shine(os.environ.get("SHINE_PREVIEW"))
        sys.exit()
    if sys.argv[1:] == ["water"]:  # only the lotus page's water map
        make_families_water(os.environ.get("WATER_PREVIEW"))
        print("families-water.png", os.path.getsize(os.path.join(ASSETS, "families-water.png")))
        sys.exit()
    if sys.argv[1:] == ["invitation"]:  # only the invitation: lettering, softened copy, flowers
        make_invitation_text()
        make_invitation_layers()
        for fn in ("invitation-plain.webp", "invitation-depth.webp", "flowers-left.webp", "flowers-right.webp"):
            print(fn, os.path.getsize(os.path.join(ASSETS, fn)))
        sys.exit()
    if sys.argv[1:] == ["invitation-motion"]:  # only the invitation's flowers in the breeze
        make_invitation_motion(os.environ.get("MOTION_PREVIEW"))
        print("invitation-motion.png", os.path.getsize(os.path.join(ASSETS, "invitation-motion.png")))
        sys.exit()
    if sys.argv[1:] == ["festivities"]:  # only the festivities page's motion map
        make_festivities_motion(os.environ.get("MOTION_PREVIEW"))
        print("festivities-motion.png", os.path.getsize(os.path.join(ASSETS, "festivities-motion.png")))
        sys.exit()
    d = make_aux()
    print("clouds", segment_clouds(d))
    make_noise()
    make_invitation_layers()
    if os.environ.get("DEPTH_PREVIEW"):  # optional: write a viewable copy of the depth map
        Image.fromarray((d * 255).astype(np.uint8)).resize((235, 418)).save(os.environ["DEPTH_PREVIEW"])
    for fn in ("sky-color.png", "sky-depth.png", "noise.png", "clouds.json",
               "invitation-depth.webp", "flowers-left.webp", "flowers-right.webp"):
        print(fn, os.path.getsize(os.path.join(ASSETS, fn)))
