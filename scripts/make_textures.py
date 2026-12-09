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
from PIL import Image, ImageFilter, ImageDraw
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


# Radha's dupatta on the invitation, the sheer pink veil over her shoulder (1125 x 2000 pixels):
# from her shoulder down the gold border to her wrist on the rail, its loose end sheer over the
# background at the right edge (the gilded pillar just above it)
INVITATION_DUPATTA = [(968, 1100), (1000, 1095), (1040, 1098), (1085, 1110), (1125, 1125), (1125, 1350),
                      (1090, 1348), (1062, 1338), (1045, 1318), (1030, 1292), (1012, 1250), (996, 1200),
                      (985, 1150)]


def invitation_dupatta(W, H):
    """Radha's dupatta on the invitation: all of its fabric (softened at its edges), and how
    freely each part may move: most at its loose end, up at the right, and fading to nothing
    down where it lies on her shoulder and arm (moving there would bend her arm). It reaches a
    little past the loose end's edge, so the edge itself can lift."""
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(x * W / 1125, y * H / 2000) for x, y in INVITATION_DUPATTA], fill=255)
    cloth = np.asarray(m) > 0
    yy, xx = np.mgrid[0:H, 0:W]
    fabric = blur(cloth.astype(np.float32), 2 * W / 1125)
    loose = np.clip((1215 * H / 2000 - yy) / (100 * H / 2000), 0, 1) * np.clip((xx - 1010 * W / 1125) / (80 * W / 1125), 0, 1)
    reach = blur(ndi.binary_dilation(cloth, iterations=int(5 * W / 1125)).astype(np.float32), 3 * W / 1125)
    return fabric, np.clip(loose * loose * (3 - 2 * loose) * reach, 0, 1)


def make_invitation_motion(preview=None):
    """invitation-motion.png, the invitation's flowers in the breeze (half resolution), in the
    same layout as festivities-motion.png: g = how freely each part may sway; and Radha's dupatta
    (see invitation_dupatta), r = its fabric, b = how freely it may move.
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

    fabric, loose = invitation_dupatta(W, H)
    rgb = np.stack([fabric, sway, loose], 2)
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


# ---------------------------------------------------------------------------------------------
# The ceremony page, built from layers so each part can move on its own: the backdrop, the arch,
# the water, the lotus flowers and the couple (made by hand from its picture, ceremony.webp),
# with the wording lifted off the picture as light.

CEREMONY_LAYERS = ("arch", "water", "lotus", "couple")  # back to front, over the backdrop


def smooth_fill(img, known, q=4):
    """`img` (H x W x 3, 0-255) with the points where `known` is 0 filled in smoothly from the
    known ones around them (worked at 1/q of the size: broad strokes first, finer where known
    points are near)"""
    H, W, _ = img.shape
    def small(a):
        return np.asarray(Image.fromarray(a.astype(np.float32)).resize((W // q, H // q), Image.BOX), np.float32)
    k = small(known)
    num = np.stack([small(img[..., c] * known) for c in range(3)], -1)
    est = None
    for sigma in (64, 32, 16, 8, 4, 2, 1):
        den = ndi.gaussian_filter(k, sigma)
        e = np.stack([ndi.gaussian_filter(num[..., c], sigma) for c in range(3)], -1) / np.maximum(den, 1e-5)[..., None]
        if est is None:
            est = e
        else:
            w = np.clip(den / 0.5, 0, 1)[..., None]
            est = est * (1 - w) + e * w
    fill = np.stack([np.asarray(Image.fromarray(est[..., c]).resize((W, H), Image.BILINEAR)) for c in range(3)], -1)
    keep = (ndi.gaussian_filter(known.astype(np.float32), 1.5) * known)[..., None]
    return img * keep + fill * (1 - keep)


# the lily pads under the two large lotus in the ceremony picture (pixels, by eye)
CEREMONY_PADS = (
    [(1, 1931), (17, 1927), (43, 1928), (67, 1932), (133, 1928), (187, 1934), (213, 1933),
     (240, 1936), (257, 1943), (255, 1951), (233, 1957), (200, 1962), (153, 1966), (110, 1966),
     (67, 1962), (37, 1956), (15, 1947), (3, 1939)],
    [(865, 1964), (882, 1957), (915, 1954), (948, 1955), (1005, 1951), (1092, 1950), (1115, 1947),
     (1125, 1948), (1125, 1968), (1098, 1972), (1038, 1980), (955, 1981), (905, 1978), (878, 1973)],
)


def make_ceremony_layers(src):
    """Makes the ceremony page's layers from hand-made ones in the folder `src` (arch.webp,
    water.webp, couple.webp: each 1125 x 2000 with transparency, laid exactly over ceremony.webp),
    as ceremony-<name>.webp, trimmed to what each shows, and records where each sits in
    ceremony-layers.json (fractions of the picture), back to front. The arch and the couple are
    used as they are. The water and the lotus flowers on it are taken from the picture itself
    (the hand-made ones differ from it): the lotus flowers, lily pads and petals as a layer of
    their own, and the water (where the hand-made water is) with them, and the couple's feet,
    taken out and filled in from the water around."""
    ref = np.asarray(Image.open(os.path.join(ASSETS, "ceremony.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = ref.shape
    given = {n: np.asarray(Image.open(os.path.join(src, n + ".webp")).convert("RGBA")) for n in ("arch", "water", "couple")}
    couple = ndi.binary_dilation(given["couple"][..., 3] > 5, iterations=4)
    h, s_, v = hsv(ref / 255)
    yy = np.mgrid[0:H, 0:W][0]
    on_water = (given["water"][..., 3] > 128) & (yy > 1650)
    # lotus flowers: their bright pale pink (the light and the flowers reflected in the water are
    # dimmer), grown out into the deeper pink of their petals and their golden hearts, but not
    # below the flower's own lowest bright pink (what lies under a flower is its reflection, which
    # stays with the water); the two large lotus in the bottom corners all the way down to their
    # pads
    xx = np.mgrid[0:H, 0:W][1]
    on_water &= yy < 1984
    R, G, B = ref[..., 0], ref[..., 1], ref[..., 2]
    rose = (B > G - 6) & (R > G + 12)                                 # pink to white, never golden
    seed = rose & (s_ > 0.15) & (v > 0.8) & on_water & ~couple
    seed = ndi.binary_opening(seed, iterations=1)
    lab, n = ndi.label(seed)
    sizes = ndi.sum(seed, lab, range(1, n + 1))
    seed = np.isin(lab, np.flatnonzero(sizes >= 8) + 1)
    lab, n = ndi.label(seed)
    lowest = np.zeros(n + 1)
    lowest[1:] = ndi.maximum(yy, lab, range(1, n + 1))
    top = np.zeros(n + 1)
    top[1:] = ndi.minimum(yy, lab, range(1, n + 1))
    near = ndi.distance_transform_edt(~seed, return_distances=False, return_indices=True)
    owner = lab[near[0], near[1]]
    tint = (rose & (s_ > 0.08) & (v > 0.45)) | ((h >= 25) & (h < 60) & (s_ > 0.35) & (v > 0.7))
    flowers = ndi.binary_propagation(seed, mask=(seed | tint) & ndi.binary_dilation(seed, iterations=6)
                                     & on_water & ~couple)
    flowers &= yy <= lowest[owner] + 1 + 0.1 * (lowest[owner] - top[owner])
    corners = (yy > 1840) & ((xx < 300) | (xx > 840))
    big = seed & corners & np.isin(lab, np.flatnonzero(lowest - top > 40))
    big = ndi.binary_propagation(big, mask=rose & (s_ > 0.25) & (v > 0.45) & corners & on_water
                                 & (yy >= top[owner] - 2) & ndi.binary_dilation(big, iterations=40))
    flowers = ndi.binary_fill_holes(ndi.binary_closing(flowers | big, iterations=2))
    # and the small flowers' golden hearts, which can open onto the water below the petals: what
    # is bright between each small flower's left and right edges, row by row
    lab_f, _ = ndi.label(flowers)
    for k, sl in enumerate(ndi.find_objects(lab_f)):
        mine = lab_f[sl] == k + 1
        if mine.shape[0] > 45:
            continue
        any_ = mine.any(1)
        left = np.where(any_, np.argmax(mine, 1), mine.shape[1])
        right = np.where(any_, mine.shape[1] - 1 - np.argmax(mine[:, ::-1], 1), -1)
        cols = np.arange(mine.shape[1])[None, :]
        span = (cols >= left[:, None]) & (cols <= right[:, None])
        flowers[sl] |= span & (v[sl] > 0.5) & on_water[sl] & ~couple[sl]
    flowers = ndi.binary_fill_holes(flowers)
    # the lily pads under the two large lotus in the bottom corners: drawn by hand, being too
    # close in colour to the water and the bank to be told from them
    pads = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(pads)
    for poly in CEREMONY_PADS:
        draw.polygon(poly, fill=255)
    pads = np.asarray(pads) > 127
    lotus = ndi.binary_fill_holes(flowers | pads)
    soft = np.clip(ndi.gaussian_filter(ndi.binary_dilation(lotus, iterations=1).astype(np.float32), 0.8), 0, 1)
    made = {
        "arch": given["arch"],
        "couple": given["couple"],
        "lotus": np.dstack([ref, soft * 255]).astype(np.float32),
        # the water: the picture's own, except where the lotus and the couple hide it (only just
        # where the couple is, so the dark water and shadow right under their feet and hem stay)
        "water": np.dstack([smooth_fill(ref, ((given["water"][..., 3] > 230)
                                              & ~ndi.binary_dilation(lotus, iterations=3)
                                              & ~(given["couple"][..., 3] > 80)).astype(np.float32)),
                            given["water"][..., 3]]),
    }
    layout = []
    for name in CEREMONY_LAYERS:
        im = Image.fromarray(np.clip(made[name] + 0.5, 0, 255).astype(np.uint8), "RGBA")
        ys, xs = np.nonzero(np.asarray(im)[..., 3] > 2)
        l, t, r, b = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        fn = f"ceremony-{name}.webp"
        im.crop((l, t, r, b)).save(os.path.join(ASSETS, fn), "WEBP", quality=92, method=6)
        layout.append({"name": name, "file": fn, "x": round(l / W, 5), "y": round(t / H, 5),
                       "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)})
        print(fn, r - l, "x", b - t, os.path.getsize(os.path.join(ASSETS, fn)))
    json.dump({"layers": layout}, open(os.path.join(ASSETS, "ceremony-layers.json"), "w"), indent=1)


def ceremony_layer(name, W=1125, H=2000):
    """one of the ceremony page's layers, in place over the whole picture (RGBA, 0-1)"""
    lay = next(l for l in json.load(open(os.path.join(ASSETS, "ceremony-layers.json")))["layers"]
               if l["name"] == name)
    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    full.paste(Image.open(os.path.join(ASSETS, lay["file"])).convert("RGBA"),
               (round(lay["x"] * W), round(lay["y"] * H)))
    return np.asarray(full).astype(np.float32) / 255


# the wording on the ceremony picture: the feather and title, the request, the date
CEREMONY_WORDING = (170, 70, 960, 902)  # left, top, right, bottom (pixels)


def ceremony_wording(ref):
    """How much brighter than the backdrop around it each point of the ceremony picture's wording
    is (its letters' light), and where the letters and their glow are."""
    x0, y0, x1, y1 = CEREMONY_WORDING
    H, W = ref.shape[:2]
    lum = ref[y0:y1, x0:x1].mean(-1)
    lift = lum - ndi.median_filter(lum, size=41)
    others = np.zeros((H, W), bool)                                       # the arch, the couple
    for name in ("arch", "couple"):
        others |= ndi.binary_dilation(ceremony_layer(name, W, H)[..., 3] > 0.02, iterations=6)
    others = others[y0:y1, x0:x1]
    letter = ndi.binary_opening(lift > 14, iterations=1) & ~others
    lab, n = ndi.label(letter)
    sizes = ndi.sum(letter, lab, range(1, n + 1))
    letter &= np.isin(lab, np.flatnonzero(sizes >= 8) + 1)             # not stray grain
    # and the faint ends of fine lines, wherever they run on from a letter or ornament
    letter = ndi.binary_propagation(letter, mask=(lift > 5) & ~others)
    mark = np.zeros(ref.shape[:2], bool)
    mark[y0:y1, x0:x1] = ndi.distance_transform_edt(~letter) < 18
    full_lift = np.zeros(ref.shape[:2], np.float32)
    full_lift[y0:y1, x0:x1] = lift
    return full_lift, mark


def make_ceremony_backdrop(preview=None):
    """ceremony-backdrop.webp: the ceremony picture with everything in front of its backdrop taken
    away (the arch, the water, the lotus flowers, the couple and the wording), what they hid
    filled in smoothly from the backdrop around them, so the layers can move over it."""
    ref = np.asarray(Image.open(os.path.join(ASSETS, "ceremony.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = ref.shape
    hidden = ndi.binary_dilation(ceremony_wording(ref)[1], iterations=3)
    for name, margin in (("arch", 4), ("water", 3), ("lotus", 3), ("couple", 12)):
        hidden |= ndi.binary_dilation(ceremony_layer(name, W, H)[..., 3] > 0.02, iterations=margin)
    back = smooth_fill(ref, (~hidden).astype(np.float32))
    Image.fromarray(np.clip(back + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "ceremony-backdrop.webp"), "WEBP", quality=90, method=6)
    print("ceremony-backdrop.webp", os.path.getsize(os.path.join(ASSETS, "ceremony-backdrop.webp")))
    if preview:
        Image.fromarray(np.clip(back, 0, 255).astype(np.uint8)).resize((W // 2, H // 2)).save(preview)
    return back


# where the feather and the title end and the ornaments beneath them begin (pixels)
CEREMONY_TEXT_CUTS = (208, 478)


def make_ceremony_text(preview=None):
    """The ceremony picture's wording lifted off as light, piece by piece, so the card can lay it
    over the backdrop and animate it (as on the lotus page):
      ceremony-text-N.webp   each piece's light, on black (added with a "screen" blend)
      ceremony-text.json     where each sits, as fractions of the picture, top to bottom
    The pieces are its rows (the feather, the title, each line of the request, the ornaments;
    the ornaments under the feather and the title apart from them) and, in the row with the
    date, its three parts: the day, the date, the time."""
    ref = np.asarray(Image.open(os.path.join(ASSETS, "ceremony.webp")).convert("RGB")).astype(np.float32)
    bg = np.asarray(Image.open(os.path.join(ASSETS, "ceremony-backdrop.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = ref.shape
    lift, mark = ceremony_wording(ref)
    light = np.where(ref > bg, np.clip(1 - (255 - ref) / np.maximum(255 - bg, 1), 0, 1), 0)
    light[~mark] = 0
    x0, y0, x1, y1 = CEREMONY_WORDING
    # rows, at the gaps between their bright strokes
    strokes = (lift[y0:y1, x0:x1] > 40).sum(1)
    rows = np.flatnonzero(strokes > 1)
    breaks = np.flatnonzero(np.diff(rows) > 3)
    starts = [rows[0]] + [rows[b + 1] for b in breaks]
    ends = [rows[b] for b in breaks] + [rows[-1]]
    bands = []
    for s0, e0 in zip(starts, ends):
        if bands and e0 - s0 < 12:
            bands[-1] = (bands[-1][0], e0)
        else:
            bands.append((s0, e0))
    cuts = [0] + [int((bands[i][1] + bands[i + 1][0]) // 2) for i in range(len(bands) - 1)] + [y1 - y0]
    pieces = []
    for i in range(len(bands)):
        t, b = y0 + cuts[i], y0 + cuts[i + 1]
        if t < 770 < b:   # the date row: the day | the date | the time
            pieces += [(t, b, 0, 468), (t, b, 468, 662), (t, b, 662, W)]
            continue
        # the feather and the title, each apart from the small ornament beneath it
        for c in CEREMONY_TEXT_CUTS:
            if t < c < b:
                pieces.append((t, c, 0, W))
                t = c
        pieces.append((t, b, 0, W))
    for f in [f for f in os.listdir(ASSETS) if f.startswith("ceremony-text-")]:
        os.remove(os.path.join(ASSETS, f))
    layout = []
    for t, b, l0, r0 in pieces:
        ys, xs = np.nonzero(light[t:b, l0:r0].max(-1) > 1 / 255)
        if not len(ys):
            continue
        l, r = l0 + xs.min(), l0 + xs.max() + 1
        name = f"ceremony-text-{len(layout) + 1}.webp"
        Image.fromarray(np.clip(light[t:b, l:r] * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(
            os.path.join(ASSETS, name), "WEBP", quality=94, method=6)
        layout.append({"file": name, "x": round(l / W, 5), "y": round(t / H, 5),
                       "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)})
    json.dump({"lines": layout}, open(os.path.join(ASSETS, "ceremony-text.json"), "w"), indent=1)
    print("pieces", len(layout), [(round(l["y"] * H), round(l["x"] * W), round(l["w"] * W)) for l in layout])
    if preview:  # everything put back together | the picture
        out = bg.copy() / 255
        for name in CEREMONY_LAYERS:
            lay = ceremony_layer(name, W, H)
            out = out * (1 - lay[..., 3:]) + lay[..., :3] * lay[..., 3:]
        out = 1 - (1 - out) * (1 - light)
        print("rebuilt vs the picture, mean difference", round(float(np.abs(out * 255 - ref).mean()), 2),
              "in the wording", round(float(np.abs(out * 255 - ref)[y0:y1, x0:x1].mean()), 2))
        Image.fromarray(np.clip(np.concatenate([out * 255, ref], 1), 0, 255).astype(np.uint8)).resize((W, H // 2)).save(preview)
    return layout


def make_ceremony_lotus():
    """Cuts the ceremony page's lotus layer (ceremony-lotus.webp) into its single flowers, so each
    can float on its own: ceremony-lotus-N.webp, far to near (so nearer ones are drawn over
    farther ones), and where each sits in ceremony-lotus.json (fractions of the picture). The two
    large lotus come with their lily pads; the small lotus touching the left pad is a flower of its
    own."""
    W, H = 1125, 2000
    lotus = ceremony_layer("lotus", W, H)
    alpha = lotus[..., 3] > 0.02
    lab, n = ndi.label(ndi.binary_dilation(alpha, iterations=3))
    lab = lab * alpha
    pad = Image.new("L", (W, H), 0)
    ImageDraw.Draw(pad).polygon(CEREMONY_PADS[0], fill=255)
    yy, xx = np.mgrid[0:H, 0:W]
    beside = alpha & (xx >= 228) & (yy >= 1944) & ~ndi.binary_dilation(np.asarray(pad) > 127, iterations=2)
    big_left = lab[1960, 60]
    lab[beside & (lab == big_left)] = n + 1
    pieces = []
    for i, sl in enumerate(ndi.find_objects(lab)):
        if sl is None:
            continue
        mine = (lab[sl] == i + 1)[..., None]
        piece = np.clip(lotus[sl] * np.concatenate([np.ones_like(mine, np.float32)] * 3 + [mine.astype(np.float32)], -1)
                        * 255 + 0.5, 0, 255).astype(np.uint8)
        pieces.append((sl[0].stop, sl, piece))
    layout = []
    for k, (_, sl, piece) in enumerate(sorted(pieces, key=lambda p: p[0])):
        fn = f"ceremony-lotus-{k + 1}.webp"
        Image.fromarray(piece, "RGBA").save(os.path.join(ASSETS, fn), "WEBP", quality=92, method=6)
        t, l = sl[0].start, sl[1].start
        h, w = piece.shape[:2]
        layout.append({"file": fn, "x": round(l / W, 5), "y": round(t / H, 5), "w": round(w / W, 5), "h": round(h / H, 5)})
    json.dump({"pieces": layout}, open(os.path.join(ASSETS, "ceremony-lotus.json"), "w"), indent=1)
    print(len(layout), "lotus pieces", sum(os.path.getsize(os.path.join(ASSETS, l["file"])) for l in layout), "bytes")


def make_ceremony_glow(preview=None):
    """ceremony-arch-glow.webp: the warm light along the ceremony arch's inner rim (its glowing
    edge and the bright points at its cusps, fading down the pillars' inner edges), with a soft bloom
    spreading from it into the opening, as light on black, for the card to add over the picture
    ("screen") and let breathe like lamplight. Not on the flowers (their own pink), and taken
    off wherever the couple stands in front of the arch. Where it sits: ceremony-arch-glow.json
    (fractions of the picture)."""
    W, H = 1125, 2000
    arch = ceremony_layer("arch", W, H)
    couple = ceremony_layer("couple", W, H)[..., 3]
    rgb, a = arch[..., :3], arch[..., 3]
    _, s_, v = hsv(rgb)
    lab, _ = ndi.label(a < 0.5)
    opening = lab == lab[900, 560]
    rim = (a > 0.3) & (ndi.distance_transform_edt(~opening) < 28)
    lum = rgb.max(-1)
    light = np.clip((lum - 0.5) / 0.5, 0, 1) ** 1.5 * rim * (1 - np.clip((s_ - 0.3) / 0.15, 0, 1)) * a
    # strongest in the scalloped arch, fading away down the pillars
    rows = np.arange(H, dtype=np.float32)[:, None]
    light *= 0.25 + 0.75 * (1 - np.clip((rows - 560) / 500, 0, 1))
    core = rgb * light[..., None]
    glow = core * 0.6 + ndi.gaussian_filter(core, (10, 10, 0)) * 0.9 + ndi.gaussian_filter(core, (28, 28, 0)) * 0.6
    glow = np.clip(glow * (1 - couple[..., None]), 0, 1)
    lit = glow.max(-1) > 1 / 255
    ys, xs = np.nonzero(lit)
    t, b, l, r = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    Image.fromarray((glow[t:b, l:r] * 255 + 0.5).astype(np.uint8), "RGB").save(
        os.path.join(ASSETS, "ceremony-arch-glow.webp"), "WEBP", quality=90, method=6)
    json.dump({"file": "ceremony-arch-glow.webp", "x": round(l / W, 5), "y": round(t / H, 5),
               "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)},
              open(os.path.join(ASSETS, "ceremony-arch-glow.json"), "w"), indent=1)
    print("ceremony-arch-glow.webp", r - l, "x", b - t, os.path.getsize(os.path.join(ASSETS, "ceremony-arch-glow.webp")))
    if preview:  # the picture | with the glow at its brightest
        ref = np.asarray(Image.open(os.path.join(ASSETS, "ceremony.webp")).convert("RGB")).astype(np.float32) / 255
        out = 1 - (1 - ref) * (1 - glow)
        Image.fromarray((np.concatenate([ref, out], 1)[:1100] * 255).astype(np.uint8)).resize((1125, 550)).save(preview)



# The venue page, built from layers like the ceremony page: the sky, the garden (the palace, its
# trees and flower beds, the blossom tree), the pond, the pavilion, the birds, the lotus, the arch
# and the venue's golden emblem, with the wording lifted off the picture as light. The picture
# (venue.webp, 941 x 1672, worked at 1125 x 2000) is followed exactly: the hand-made layers that
# match it (the pavilion, the arch and its emblem) are used as they are; the birds and the lotus
# take the hand-made shapes, which sit on the picture's own, in the picture's colours; the rest
# (the sky, the garden, the pond, the lily pads of the front row) is cut from the picture itself.

VENUE_LAYERS = ("garden", "water", "pavilion", "birds", "lotus", "arch", "emblem")  # back to front
# where the pond meets the far bank's stone ledge (pixels, by eye); further right it runs behind
# the pavilion
VENUE_WATERLINE = [(0, 1684), (165, 1684), (168, 1678), (232, 1678), (236, 1674), (1125, 1674)]
# the wording on the sky (left, top, right, bottom): below the title it keeps clear of the
# blossom tree
VENUE_WORDING = ((170, 40, 960, 560), (230, 560, 960, 1130))
# the wording's pieces, top to bottom (rows, in pixels): the feather, its ornament, the title, its
# ornament, the pin, the venue's name (two lines), the city, the ornament; below them the plaque
VENUE_TEXT_ROWS = ((34, 159), (159, 196), (196, 323), (323, 390), (528, 591), (591, 651), (651, 718),
                   (718, 778), (778, 840))


def venue_picture(W=1125, H=2000):
    return np.asarray(Image.open(os.path.join(ASSETS, "venue.webp")).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)


def make_venue(src, preview=None):
    """Makes the venue page's layers from the hand-made ones in the folder `src` (pavilion.webp,
    birds.webp, lotus.webp, arch.webp: each 1125 x 2000 with transparency, laid over venue.webp):
      venue-backdrop.webp    the sky alone, what everything else hid filled in smoothly
      venue-<layer>.webp     each layer, trimmed to what it shows; where each sits, back to front,
                             in venue-layers.json (fractions of the picture)
      venue-text-N.webp      the wording, piece by piece, as light on black (added with "screen"),
                             and venue-plaque.webp, the darker plaque round the QR code (laid on
                             as it is); where each sits in venue-text.json, top to bottom"""
    ref = venue_picture()
    H, W, _ = ref.shape
    given = {n: np.asarray(Image.open(os.path.join(src, n + ".webp")).convert("RGBA")).astype(np.float32)
             for n in ("pavilion", "birds", "lotus", "arch")}
    A = {n: np.where(given[n][..., 3] < 8, 0, given[n][..., 3] / 255) for n in given}  # not their faint haze
    yy, xx = np.mgrid[0:H, 0:W]
    h, s_, v = hsv(ref / 255)

    # the arch and, apart from it, the golden emblem of the venue in the middle
    lab, _ = ndi.label(A["arch"] > 0.02)
    emblem = np.zeros((H, W), bool)
    for i, sl in enumerate(ndi.find_objects(lab)):
        if sl[0].start > 300 and 330 < (sl[0].start + sl[0].stop) / 2 < 560 and 200 < (sl[1].start + sl[1].stop) / 2 < 930:
            emblem |= lab == i + 1
    arch_a = A["arch"] * ~emblem
    emblem_a = A["arch"] * emblem

    # the birds: each hand-made one moved onto the bird in the picture (a few pixels off), in the
    # picture's colours
    b = A["birds"] > 0.02
    lab, _ = ndi.label(ndi.binary_dilation(b, iterations=4))
    birds_a = np.zeros((H, W), np.float32)
    for i, sl in enumerate(ndi.find_objects(lab)):
        mine = (lab[sl] == i + 1) & b[sl]
        if mine.sum() < 200:
            continue
        best = None
        for dy in range(-20, 21):
            for dx in range(-20, 21):
                r = ref[sl[0].start + dy:sl[0].stop + dy, sl[1].start + dx:sl[1].stop + dx]
                d = np.abs(given["birds"][sl][..., :3] - r)[mine].mean()
                if best is None or d < best[0]:
                    best = (d, dx, dy)
        _, dx, dy = best
        to = (slice(sl[0].start + dy, sl[0].stop + dy), slice(sl[1].start + dx, sl[1].stop + dx))
        birds_a[to] = np.maximum(birds_a[to], A["birds"][sl] * (lab[sl] == i + 1))

    # the lotus: the hand-made flowers (with the cluster's own pads), and the front row's lily pads,
    # which it lacks, cut from the picture by their green (only below the reflections)
    green = (h >= 55) & (h < 170) & (s_ > 0.22) & (v > 0.18)
    pads = ndi.binary_opening(green & (yy > 1905), iterations=2)
    labp, n = ndi.label(pads)
    pads = np.isin(labp, np.flatnonzero(ndi.sum(pads, labp, range(1, n + 1)) >= 150) + 1)
    pads = ndi.binary_fill_holes(ndi.binary_closing(pads, iterations=3))
    lotus_a = np.maximum(A["lotus"], np.clip(ndi.gaussian_filter(pads.astype(np.float32), 0.7), 0, 1))

    # the pavilion: the hand-made one, its see-through gaps (the interior, the trees through its
    # openings) filled from the picture, and its base where the picture differs (the little
    # cascades between the lotus pads) taken from the picture
    pav_a = A["pavilion"].copy()
    pav_rgb = given["pavilion"][..., :3].copy()
    gaps = ndi.binary_fill_holes(pav_a > 0.5) & (pav_a < 0.5)
    pav_rgb[gaps] = ref[gaps]
    pav_a[gaps] = 1
    in_front = ndi.binary_dilation((lotus_a > 0.02) | (birds_a > 0.02), iterations=3)
    apart = np.abs(ndi.gaussian_filter(pav_rgb, (2, 2, 0)) - ndi.gaussian_filter(ref, (2, 2, 0))).mean(-1)
    redo = ndi.binary_closing((apart > 40) & (pav_a > 0.95) & ~in_front & (yy > 1760), iterations=2) & (pav_a > 0.95)
    soft = np.clip(ndi.gaussian_filter(redo.astype(np.float32), 1.0), 0, 1)[..., None]
    pav_rgb = pav_rgb * (1 - soft) + ref * soft

    # the pond: everything below the far bank's waterline; where something in front hides it,
    # filled in smoothly from the water around
    line = Image.new("L", (W, H), 0)
    ImageDraw.Draw(line).polygon(VENUE_WATERLINE + [(W, H), (0, H)], fill=255)
    water_a = np.clip(ndi.gaussian_filter(np.asarray(line).astype(np.float32) / 255, 0.6), 0, 1)
    water = water_a > 0.5
    front = np.maximum.reduce([pav_a, birds_a, lotus_a])
    water_rgb = smooth_fill(ref, (water & ~ndi.binary_dilation(front > 0.02, iterations=3)).astype(np.float32))

    # the wording's letters: brighter than the sky just around them (as on the ceremony page)
    others = ndi.binary_dilation((A["arch"] > 0.02) | (A["pavilion"] > 0.02), iterations=6)
    lum = ref.mean(-1)
    lift = lum - ndi.median_filter(lum, size=41)
    box = np.zeros((H, W), bool)
    for l, t, r, b_ in VENUE_WORDING:
        box[t:b_, l:r] = True
    letter = ndi.binary_opening(lift > 14, iterations=1) & ~others & box
    labl, n = ndi.label(letter)
    letter &= np.isin(labl, np.flatnonzero(ndi.sum(letter, labl, range(1, n + 1)) >= 8) + 1)
    letter = ndi.binary_propagation(letter, mask=(lift > 5) & ~others & box)
    mark = (ndi.distance_transform_edt(~letter) < 18) & box
    # the plaque round the QR code: a darker shape inside its golden frame, so taken whole
    labq, n = ndi.label(letter & (yy > 820) & (yy < 1140))
    frame = labq == np.argmax(ndi.sum(letter, labq, range(1, n + 1))) + 1
    plaque = ndi.binary_fill_holes(ndi.binary_closing(frame, iterations=3))
    plaque_a = np.clip(ndi.gaussian_filter(ndi.binary_dilation(plaque, iterations=1).astype(np.float32), 0.7), 0, 1)
    # only the rows of the wording, and below them only the plaque (not the vine's leaf tips beside
    # it, nor the end of the emblem's ground line)
    rows = np.zeros(H, bool)
    for t, b_ in VENUE_TEXT_ROWS:
        rows[t:b_] = True
    letter &= rows[:, None] | ndi.binary_dilation(plaque, iterations=4)
    mark = (ndi.distance_transform_edt(~letter) < 18) & box
    mark |= ndi.binary_dilation(plaque, iterations=4)

    # the garden, against the sky: the sky is smooth and never green and joined up in large
    # stretches; the garden is textured, or a small smooth patch (a dome) walled in by texture.
    # First the sky where it surely is, filled in behind everything; then the garden is what
    # differs from it, softly at its edges
    mu = ndi.uniform_filter(lum, 9)
    grain = np.sqrt(np.maximum(ndi.uniform_filter(lum ** 2, 9) - mu ** 2, 0))
    taken = ndi.binary_dilation((A["arch"] > 0.02) | (pav_a > 0.02) | (birds_a > 0.02), iterations=6) | mark
    sky = (grain < 8) & ~((h > 45) & (h < 200) & (s_ > 0.2)) & (yy < 1640) & ~taken
    sky = ndi.binary_erosion(sky, iterations=2)
    labk, n = ndi.label(sky)
    sky = np.isin(labk, np.flatnonzero(ndi.sum(sky, labk, range(1, n + 1)) >= 2500) + 1)
    sky_rgb = smooth_fill(ref, sky.astype(np.float32))
    zone = ((xx < 780) & (yy > 520) & ~water & ~ndi.binary_dilation((pav_a > 0.5) | (birds_a > 0.02), iterations=2)
            & ~ndi.binary_dilation(mark, iterations=4))
    garden_a = np.clip((np.sqrt(((ref - sky_rgb) ** 2).sum(-1)) - 10) / 28, 0, 1) * zone
    solid = garden_a > 0.5
    holes = ndi.binary_fill_holes(solid) & ~solid
    labh, n = ndi.label(holes)
    solid |= np.isin(labh, np.flatnonzero(ndi.sum(holes, labh, range(1, n + 1)) < 2500) + 1)
    solid |= (yy > 1560) & (xx < 620) & zone                       # the ground: no sky behind it
    garden_a = np.maximum(garden_a, solid.astype(np.float32)) * zone
    labg, n = ndi.label(garden_a > 0.3)                            # specks alone in the sky (far
    lone = np.isin(labg, np.flatnonzero(ndi.sum(garden_a > 0.3, labg, range(1, n + 1)) < 600) + 1)
    garden_a[ndi.binary_dilation(lone, iterations=2)] = 0          # birds): left in the sky

    # the backdrop: the sky, everything in front of it taken away and filled in smoothly (behind
    # the wording only its letters: the darker band behind the name and the halo round the plaque
    # are the sky's own)
    hidden = (ndi.binary_dilation(garden_a > 0.02, iterations=2) | water
              | ndi.binary_dilation(pav_a > 0.02, iterations=4) | ndi.binary_dilation(birds_a > 0.02, iterations=6)
              | ndi.binary_dilation(lotus_a > 0.02, iterations=3) | ndi.binary_dilation(A["arch"] > 0.02, iterations=4)
              | ndi.binary_dilation(letter, iterations=6) | ndi.binary_dilation(plaque, iterations=3))
    back = smooth_fill(ref, (~hidden).astype(np.float32))
    # the garden's colours without the sky mixed into its soft edges
    ga = garden_a[..., None]
    garden_rgb = np.clip(np.where(ga > 0.02, (ref - (1 - ga) * back) / np.maximum(ga, 0.02), ref), 0, 255)
    # behind the pavilion and under the pond the garden goes on, unseen until the pop-up entrance
    # moves them apart: wherever they hide what, nearest them, is garden, its colours carried on
    # smoothly, as far as they ever move apart
    covered = ndi.binary_dilation((pav_a > 0.5) | (birds_a > 0.02), iterations=3) | water
    dist, (iy, ix) = ndi.distance_transform_edt(covered, return_indices=True)
    behind = covered & (dist < 260) & (garden_a[iy, ix] > 0.5)
    carried = smooth_fill(garden_rgb, (garden_a > 0.9).astype(np.float32))
    reach = np.clip(ndi.gaussian_filter(behind.astype(np.float32), 2), 0, 1) * covered
    garden_rgb = np.where((reach > garden_a)[..., None], carried, garden_rgb)
    garden_a = np.maximum(garden_a, reach)
    # the wording's light, over the backdrop
    light = np.where(ref > back, np.clip(1 - (255 - ref) / np.maximum(255 - back, 1), 0, 1), 0)
    light[~mark | (plaque_a > 0)] = 0

    # save: the backdrop, the layers, the wording
    Image.fromarray(np.clip(back + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "venue-backdrop.webp"), "WEBP", quality=90, method=6)
    print("venue-backdrop.webp", os.path.getsize(os.path.join(ASSETS, "venue-backdrop.webp")))
    made = {
        "garden": (garden_rgb, garden_a), "water": (water_rgb, water_a), "pavilion": (pav_rgb, pav_a),
        "birds": (ref, birds_a), "lotus": (ref, lotus_a),
        "arch": (given["arch"][..., :3], arch_a), "emblem": (given["arch"][..., :3], emblem_a),
    }
    for f in [f for f in os.listdir(ASSETS) if f.startswith("venue-text-")]:
        os.remove(os.path.join(ASSETS, f))

    def save(rgba, fn, quality=92):
        ys, xs = np.nonzero(rgba[..., 3] > 2)
        l, t, r, b_ = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        Image.fromarray(np.clip(rgba[t:b_, l:r] + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, fn), "WEBP", quality=quality, method=6)
        print(fn, r - l, "x", b_ - t, os.path.getsize(os.path.join(ASSETS, fn)))
        return {"file": fn, "x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b_ - t) / H, 5)}

    layout = [{"name": name, **save(np.dstack([made[name][0], made[name][1] * 255]), f"venue-{name}.webp")}
              for name in VENUE_LAYERS]
    # (keeping what the other venue makers add to it: the falls, the breeze)
    path = os.path.join(ASSETS, "venue-layers.json")
    kept = json.load(open(path)) if os.path.exists(path) else {}
    json.dump({**kept, "layers": layout}, open(path, "w"), indent=1)

    # the wording in pieces, row by row (the plaque, with its QR code and words, is one of its own)
    pieces = []
    for t, b_ in VENUE_TEXT_ROWS:
        ys, xs = np.nonzero(light[t:b_].max(-1) > 1 / 255)
        if not len(ys):
            continue
        l, r = xs.min(), xs.max() + 1
        fn = f"venue-text-{len(pieces) + 1}.webp"
        Image.fromarray(np.clip(light[t:b_, l:r] * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(
            os.path.join(ASSETS, fn), "WEBP", quality=94, method=6)
        pieces.append({"file": fn, "x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b_ - t) / H, 5)})
    plaque_piece = save(np.dstack([ref, plaque_a * 255]), "venue-plaque.webp", quality=94)
    json.dump({"lines": pieces, "plaque": plaque_piece}, open(os.path.join(ASSETS, "venue-text.json"), "w"), indent=1)
    print("wording pieces", len(pieces), [(round(p["y"] * H), round((p["y"] + p["h"]) * H)) for p in pieces])

    if preview:  # everything put back together | the picture
        out = back / 255
        out = 1 - (1 - out) * (1 - light)
        out = out * (1 - plaque_a[..., None]) + ref / 255 * plaque_a[..., None]
        for name in VENUE_LAYERS:
            rgb, a = made[name]
            out = out * (1 - a[..., None]) + rgb / 255 * a[..., None]
        d = np.abs(out * 255 - ref).mean(-1)
        print("rebuilt vs the picture, mean difference", round(float(d.mean()), 2), "in the wording", round(float(d[mark].mean()), 2))
        Image.fromarray(np.clip(np.concatenate([out * 255, ref], 1), 0, 255).astype(np.uint8)).resize((W, H // 2)).save(preview)



# The venue page's falling water, brought to life by the WATERFALL shader: the sheet pouring from
# the pavilion's lip behind the lotus, the thin cascades from under the lily pads, and the white
# water where they meet the pond. Pixels of the picture (1125 x 2000), by eye.
VENUE_FALLS_BOX = (560, 1540, 1010, 1880)   # left, top, right, bottom: all of it
VENUE_SHEET = (718, 1554, 986, 1770)        # the sheet, between the pillars (its foot behind the lotus)
VENUE_CASCADES = (585, 1802, 910, 1847)     # beneath the lily pads, down to the pond
VENUE_SPLASH = (585, 1834, 965, 1872)       # where they meet the pond


def make_venue_falls():
    """venue-falls.webp: the picture where the water falls, as it shows beneath the lotus (the sky,
    the garden, the pond and the pavilion, from their saved layers), and venue-falls-map.png, its
    motion map: r = falling water, g = the white water where it meets the pond, b = how far the
    falling water slides (none at the lip, where it starts to fall, so it never draws the stone
    above down into it; a little in the short cascades). Where they sit: "falls" in
    venue-layers.json."""
    W, H = 1125, 2000
    layout = json.load(open(os.path.join(ASSETS, "venue-layers.json")))
    out = np.asarray(Image.open(os.path.join(ASSETS, "venue-backdrop.webp")).convert("RGB")).astype(np.float32)
    for p in layout["layers"]:
        if p["name"] not in ("garden", "water", "pavilion"):
            continue
        im = np.asarray(Image.open(os.path.join(ASSETS, p["file"])).convert("RGBA")).astype(np.float32)
        x, y = round(p["x"] * W), round(p["y"] * H)
        h, w = im.shape[:2]
        a = im[..., 3:] / 255
        out[y:y + h, x:x + w] = out[y:y + h, x:x + w] * (1 - a) + im[..., :3] * a
    l, t, r, b = VENUE_FALLS_BOX
    yy, xx = np.mgrid[t:b, l:r].astype(np.float32)

    def ramp(v, lo, hi):
        return np.clip((v - lo) / (hi - lo), 0, 1)

    def inside(box, soft=1.5, top=0.0, bottom=0.0):
        bl, bt, br, bb = box
        m = ramp(xx, bl - soft, bl + soft) * ramp(-xx, -br - soft, -br + soft)
        m *= ramp(yy, bt, bt + top) if top else ramp(yy, bt - soft, bt + soft)
        m *= ramp(-yy, -bb, -bb + bottom) if bottom else ramp(-yy, -bb - soft, -bb + soft)
        return m

    ref = out[t:b, l:r]
    hue, sat, val = hsv(ref / 255)
    # the sheet falls freely from a little below the lip down to the basin hidden behind the lotus;
    # beneath the lily pads only the strands of water themselves (not the pads' drooping edges
    # among them), to just above the pond
    leaf = ndi.binary_dilation((hue >= 55) & (hue < 170) & (sat > 0.25), iterations=2)
    strand = (ref[..., 2] > ref[..., 0] - 6) & (val > 0.42) & (sat < 0.4) & ~leaf
    strand = np.clip(ndi.gaussian_filter(ndi.binary_dilation(strand, iterations=2).astype(np.float32), 1.0) * 1.5, 0, 1)
    sheet = inside(VENUE_SHEET, bottom=10)
    cascades = inside(VENUE_CASCADES, top=6, bottom=6) * strand
    fall = np.maximum(sheet, cascades)
    _, ct, _, cb = VENUE_CASCADES
    slide = np.maximum(sheet * ramp(yy, VENUE_SHEET[1], VENUE_SHEET[1] + 26),
                       cascades * 0.3 * ramp(yy, ct, ct + 12) * ramp(-yy, -cb, -cb + 8))
    # the white water: the splash's bright, cool pixels, softly
    white = (ref[..., 2] > ref[..., 0] - 6) & (val > 0.55) & (sat < 0.35)
    splash = ndi.gaussian_filter((white * inside(VENUE_SPLASH, soft=4)).astype(np.float32), 2.0)
    splash = np.clip(splash * 1.6, 0, 1)
    Image.fromarray(np.clip(ref + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "venue-falls.webp"), "WEBP", quality=94, method=6)
    Image.fromarray(np.dstack([fall * 255, splash * 255, slide * 255]).round().astype(np.uint8)).save(
        os.path.join(ASSETS, "venue-falls-map.png"), optimize=True)
    layout["falls"] = {"file": "venue-falls.webp", "map": "venue-falls-map.png",
                       "x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)}
    json.dump(layout, open(os.path.join(ASSETS, "venue-layers.json"), "w"), indent=1)
    print("venue-falls.webp", r - l, "x", b - t, os.path.getsize(os.path.join(ASSETS, "venue-falls.webp")),
          "map", os.path.getsize(os.path.join(ASSETS, "venue-falls-map.png")))



def make_venue_lotus():
    """Cuts the venue page's lotus layer (venue-lotus.webp) into each lotus flower with its stem,
    so each can rock gently on the water about the foot of its stem, and the rest (the lily pads,
    the buds, the stems' feet): venue-lotus-N.webp, far to near, and venue-lotus-rest.webp, behind
    them. Where a flower is taken away, the rest carries on what lies around it (pad or water), so
    as a flower rocks nothing is ever missing behind it. Where each sits (fractions of the
    picture), and where it rocks about (fractions of its own box): venue-lotus.json."""
    W, H = 1125, 2000
    lay = [p for p in json.load(open(os.path.join(ASSETS, "venue-layers.json")))["layers"] if p["name"] == "lotus"][0]
    im = np.asarray(Image.open(os.path.join(ASSETS, lay["file"])).convert("RGBA")).astype(np.float32)
    full = np.zeros((H, W, 4), np.float32)
    ox, oy = round(lay["x"] * W), round(lay["y"] * H)
    full[oy:oy + im.shape[0], ox:ox + im.shape[1]] = im
    a, rgb = full[..., 3] / 255, full[..., :3]
    h, s_, v = hsv(rgb / 255)
    # the flowers' pink; the lily pads: green and broad (the stems are narrow, so they are not)
    pink = ((h >= 290) | (h < 25)) & (s_ > 0.2) & (v > 0.4) & (a > 0.5)
    heads = ndi.binary_closing(pink, iterations=2)
    lab, n = ndi.label(heads)
    heads = np.isin(lab, np.flatnonzero(ndi.sum(heads, lab, range(1, n + 1)) >= 120) + 1)
    green = (a > 0.5) & ~ndi.binary_dilation(pink, iterations=2)
    dy, dx = np.mgrid[-4:5, -4:5]
    pads = ndi.binary_opening(green, structure=(dx ** 2 + dy ** 2) <= 16)
    free = (a > 0.3) & ~ndi.binary_dilation(pads, iterations=1)
    labf, nf = ndi.label(free, structure=np.ones((3, 3)))
    taken = np.zeros((H, W), bool)
    found = []
    for i in range(nf):
        m = labf == i + 1
        if (heads & m).sum() < 100:
            continue
        m = ndi.binary_fill_holes(m)                                  # its golden heart too
        m |= ndi.binary_dilation(m, iterations=2) & ~pads & (a > 0)   # and its soft edge
        m &= ~taken
        taken |= m
        found.append(m)
    # the rest: what the flowers hid carried on from what lies around them
    rest_a = a * ~taken
    _, (iy, ix) = ndi.distance_transform_edt(taken, return_indices=True)
    rest_rgb = np.where(taken[..., None], rgb[iy, ix], rgb)
    rest_a = np.where(taken, rest_a[iy, ix], rest_a)
    blur = np.clip(ndi.gaussian_filter(taken.astype(np.float32), 1.5), 0, 1)
    soft_rgb = ndi.gaussian_filter(rest_rgb * rest_a[..., None], (1.5, 1.5, 0)) / np.maximum(ndi.gaussian_filter(rest_a, 1.5), 1e-3)[..., None]
    rest_rgb = np.where(taken[..., None], soft_rgb, rest_rgb)
    rest_a = np.where(taken, ndi.gaussian_filter(rest_a, 1.5), rest_a)
    # (behind a flower's own see-through edge there is only water: a pad behind it would be in the
    # layer, and the edge solid)
    rest_a[taken & (a < 0.95)] = 0
    for f in [f for f in os.listdir(ASSETS) if f.startswith("venue-lotus-") and f.endswith(".webp")]:
        os.remove(os.path.join(ASSETS, f))

    def save(rgba, fn):
        ys, xs = np.nonzero(rgba[..., 3] > 2)
        l, t, r, b = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        Image.fromarray(np.clip(rgba[t:b, l:r] + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, fn), "WEBP", quality=92, method=6)
        return l, t, r, b, {"file": fn, "x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)}

    *_, rest = save(np.dstack([rest_rgb, np.clip(rest_a, 0, 1) * 255]), "venue-lotus-rest.webp")
    pieces = []
    for k, m in enumerate(sorted(found, key=lambda m: np.nonzero(m)[0].max())):  # far to near
        l, t, r, b, piece = save(np.dstack([rgb, a * m * 255]), f"venue-lotus-{k + 1}.webp")
        ys, xs = np.nonzero(m)
        foot = ys >= ys.max() - 3                                      # the foot of its stem
        piece["ox"] = round(float((xs[foot].mean() + 0.5 - l) / (r - l)), 4)
        piece["oy"] = round(float((ys.max() + 0.5 - t) / (b - t)), 4)
        pieces.append(piece)
    json.dump({"rest": rest, "pieces": pieces}, open(os.path.join(ASSETS, "venue-lotus.json"), "w"), indent=1)
    print(len(pieces), "lotus flowers", sum(os.path.getsize(os.path.join(ASSETS, p["file"])) for p in pieces),
          "bytes; the rest", os.path.getsize(os.path.join(ASSETS, "venue-lotus-rest.webp")))



def make_venue_breeze(preview=None):
    """The venue page's flowers in the breeze, for the NIGHT_BREEZE shader (as on the invitation
    and festivities pages): the wisteria hanging from the arch, the wisteria and blossoms over the
    pavilion's canopy, and the pink blossom tree on the left, each swaying most at its tips (the
    farther from the gold it hangs from, or for the tree, from its trunk). The golden arch, the
    pavilion's roof, arches and pillars stay perfectly still, and nothing moves on or near the
    wording, the QR plaque or the emblem (the canvas never draws there, so they can be unveiled
    beneath it). Saves venue-breeze.webp, the top of the page as it shows at rest without its
    wording, and venue-breeze-map.png (half size: g = how freely each part sways); where they sit:
    "breeze" in venue-layers.json."""
    W, H = 1125, 2000
    path = os.path.join(ASSETS, "venue-layers.json")
    layout = json.load(open(path))

    def full(p):
        im = np.asarray(Image.open(os.path.join(ASSETS, p["file"])).convert("RGBA")).astype(np.float32) / 255
        f = np.zeros((H, W, 4), np.float32)
        x, y = round(p["x"] * W), round(p["y"] * H)
        f[y:y + im.shape[0], x:x + im.shape[1]] = im
        return f

    lay = {p["name"]: full(p) for p in layout["layers"]}
    comp = np.asarray(Image.open(os.path.join(ASSETS, "venue-backdrop.webp")).convert("RGB")).astype(np.float32) / 255
    for name in VENUE_LAYERS:
        if name != "emblem":
            comp = comp * (1 - lay[name][..., 3:]) + lay[name][..., :3] * lay[name][..., 3:]
    # the wording, the plaque and the emblem, and a margin round them: kept clear
    text = json.load(open(os.path.join(ASSETS, "venue-text.json")))
    words = lay["emblem"][..., 3] > 0.02
    for p in text["lines"] + [text["plaque"]]:
        im = np.asarray(Image.open(os.path.join(ASSETS, p["file"])).convert("RGBA"))
        mark = (im[..., 3] > 2) if p is text["plaque"] else (im[..., :3].max(-1) > 2)
        x, y = round(p["x"] * W), round(p["y"] * H)
        words[y:y + mark.shape[0], x:x + mark.shape[1]] |= mark
    clear = ndi.binary_dilation(words, iterations=10)
    # blossoms and leaves (textured, where the sky, also purple and pink, is smooth); the gold
    # and the cream marble they hang from: warm, and broad (the sunlit leaves are warm too, but
    # small)
    h, s_, v = hsv(comp)
    lum = comp.mean(-1)
    texture = np.sqrt(np.maximum(ndi.gaussian_filter(lum ** 2, 3) - ndi.gaussian_filter(lum, 3) ** 2, 0))
    purple = (h > 235) & (h < 300) & (s_ > 0.12) & (v > 0.35) & (texture > 0.035)
    pink = (h > 295) & (h < 355) & (s_ > 0.25) & (v > 0.45) & (texture > 0.035)
    leaf = (h > 50) & (h < 170) & (s_ > 0.25) & (v > 0.12)
    warm = (h < 60) | (h > 345)
    gold = ((warm & (h > 15) & (s_ > 0.3) & (v > 0.5)) | (warm & (s_ < 0.2) & (v > 0.72))) & ~leaf
    gold = ndi.binary_opening(gold, iterations=6)
    yy, xx = np.mgrid[0:H, 0:W]
    bloom = (pink | purple | leaf) & ~gold
    from_gold = np.clip(ndi.distance_transform_edt(~gold) / 170, 0.25, 1)
    parts = (
        (bloom & (lay["arch"][..., 3] > 0.5), from_gold),                                 # the arch
        (bloom & (lay["pavilion"][..., 3] > 0.5) & (yy < 1250), from_gold),               # the canopy
        ((pink | leaf) & (lay["garden"][..., 3] > 0.5) & (xx < 250) & (yy > 560) & (yy < 990),
         np.clip(xx / 220, 0.25, 1)),                                                     # the tree
    )
    sway = np.zeros((H, W), np.float32)
    for part, reach in parts:
        part = ndi.binary_opening(part, iterations=1)
        halo = ndi.gaussian_filter(ndi.binary_dilation(part, iterations=12).astype(np.float32), 3)
        _, (iy, ix) = ndi.distance_transform_edt(~part, return_indices=True)
        sway = np.maximum(sway, halo * reach[iy, ix])                # as freely as the part nearest
    sway *= 1 - ndi.gaussian_filter(ndi.binary_dilation(gold, iterations=1).astype(np.float32), 4)
    sway *= 1 - ndi.gaussian_filter(clear.astype(np.float32), 4)
    sway[clear] = 0
    sway = np.clip(sway, 0, 1)
    rows = np.flatnonzero(sway.max(1) > 0.01)
    b = min(H, (rows.max() + 24) // 2 * 2)
    Image.fromarray(np.clip(comp[:b] * 255 + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "venue-breeze.webp"), "WEBP", quality=92, method=6)
    g = Image.fromarray((sway[:b] * 255 + 0.5).astype(np.uint8)).resize((W // 2, b // 2), Image.LANCZOS)
    z = Image.new("L", g.size, 0)
    Image.merge("RGB", (z, g, z)).save(os.path.join(ASSETS, "venue-breeze-map.png"), optimize=True)
    layout["breeze"] = {"file": "venue-breeze.webp", "map": "venue-breeze-map.png", "x": 0, "y": 0, "w": 1, "h": round(b / H, 5)}
    json.dump(layout, open(path, "w"), indent=1)
    print("venue-breeze.webp", W, "x", b, os.path.getsize(os.path.join(ASSETS, "venue-breeze.webp")),
          "map", os.path.getsize(os.path.join(ASSETS, "venue-breeze-map.png")))
    if preview:  # swaying parts tinted green, the still gold red
        show = comp[:b] * (1 - 0.7 * sway[:b, :, None]) + np.array([0, 1, 0]) * 0.7 * sway[:b, :, None]
        show[gold[:b]] = show[gold[:b]] * 0.5 + np.array([1, 0, 0]) * 0.5
        Image.fromarray((show * 255).astype(np.uint8)).resize((W // 2, b // 2)).save(preview)



def make_venue_shine(preview=None):
    """venue-plaque-shine.webp: the gold of the QR plaque on the venue page (its frame, the QR
    code and "Scan for Location"; white, their shape in the alpha), for the glint of light that
    sweeps across it every few seconds, and venue-plaque-shine-glow.webp, their soft halo, for the
    bloom that travels with it (as families-shine.webp does for "Wedding"). Made from
    venue-plaque.webp, so it sits exactly over it; the purple of the plaque is left dark."""
    im = np.asarray(Image.open(os.path.join(ASSETS, "venue-plaque.webp")).convert("RGBA")).astype(np.float32) / 255
    rgb, a = im[..., :3], im[..., 3]
    h, s_, v = hsv(rgb)
    warm = ndi.gaussian_filter(((h > 15) & (h < 65)).astype(np.float32), 0.8)
    golden = np.clip((v - 0.5) / 0.2, 0, 1) * np.clip((s_ - 0.15) / 0.15, 0, 1) * warm
    pale = np.clip((v - 0.7) / 0.15, 0, 1) * np.clip((0.25 - s_) / 0.1, 0, 1)      # the brightest gold
    alpha = ndi.gaussian_filter(np.maximum(golden, pale) * a, 0.6)
    alpha = np.clip(alpha, 0, 1)
    rgba = np.zeros(alpha.shape + (4,), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(ASSETS, "venue-plaque-shine.webp"), "WEBP", quality=90, method=6)
    rgba[..., 3] = np.clip(blur(alpha, 5) * 1.7 * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(ASSETS, "venue-plaque-shine-glow.webp"), "WEBP", quality=85, method=6)
    print("venue-plaque-shine.webp", alpha.shape[1], "x", alpha.shape[0],
          os.path.getsize(os.path.join(ASSETS, "venue-plaque-shine.webp")),
          "glow", os.path.getsize(os.path.join(ASSETS, "venue-plaque-shine-glow.webp")))
    if preview:
        Image.fromarray(np.clip(alpha * 255, 0, 255).astype(np.uint8)).save(preview)



def edge_feather(w, h):
    """The soft edge every page's picture has on screen (styles.css: .invite__art), as an alpha:
    fading in over the first 1.5% of its width at each side and 2.5% of its height top and bottom."""
    x = np.arange(w) + 0.5
    y = np.arange(h) + 0.5
    fx = np.clip(np.minimum(x, w - x) / (0.015 * w), 0, 1)
    fy = np.clip(np.minimum(y, h - y) / (0.025 * h), 0, 1)
    return np.outer(fy, fx)


# The invitation's hand-made layers, as they fit the picture: the pillar (with the balcony and its
# vines) exactly as it is; the couple at 0.644 of its size, its top-left corner at (358, 854).
# Found by matching each against the picture.
INVITATION_COUPLE_FIT = (0.644, 358, 854)
INVITATION_RAIL = 1345     # the top of the balcony's rail: below it the balcony is in front of Radha
INVITATION_LAYERS = ("bushes", "pillar", "radha", "balcony", "krishna")  # back to front


def make_invitation_scene(src, preview=None):
    """Makes the invitation page's layers, from the picture (invitation-plain.webp, without its
    lettering) and the hand-made ones in the folder `src` (pillar.webp, couple.webp, sky.webp: each
    1125 x 2000 with transparency). Every colour, and every outline against the sky, is the
    picture's own: the hand-made layers only say what belongs to which, and give what is hidden.
      invitation-backdrop.webp    the sky alone; where things hide it, the sky layer's own shading
                                  in the picture's colours
      invitation-<layer>.webp     back to front: the bushes along the bottom; the pillar with its
                                  vines; Radha, with her glow; the balcony (in front of her below
                                  its rail, her hands on it her own); Krishna, with his. Each
                                  trimmed to what it shows; where each sits in
                                  invitation-layers.json
    What each hides is there behind it, unseen until they move apart: the pillar behind Radha,
    Radha below the rail, the bushes behind Krishna and the balcony, the sky behind them all.
    (The hand-made bushes are a different drawing from the picture's, so they are cut from the
    picture instead.)"""
    P = np.asarray(Image.open(os.path.join(ASSETS, "invitation-plain.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = P.shape
    g = ndi.gaussian_filter

    def fitted(name, scale=1.0, x=0, y=0):
        im = Image.open(os.path.join(src, name + ".webp")).convert("RGBA")
        if scale != 1:
            im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        out.paste(im, (x, y), im)
        return np.asarray(out).astype(np.float32)

    pil, cou = fitted("pillar"), fitted("couple", *INVITATION_COUPLE_FIT)
    Ap = np.where(pil[..., 3] < 8, 0, pil[..., 3] / 255)                # not their faint haze
    Ac = np.where(cou[..., 3] < 8, 0, cou[..., 3] / 255)
    sky_layer = np.asarray(Image.open(os.path.join(src, "sky.webp")).convert("RGB").resize((W, H))).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    h, s_, v = hsv(P / 255)

    # the sky where it surely is (smooth, never green, in large stretches), and everything in front
    # of it: what differs from it, softly at its edges (so the glow round the couple too)
    lum = P.mean(-1)
    mu = ndi.uniform_filter(lum, 9)
    grain = np.sqrt(np.maximum(ndi.uniform_filter(lum ** 2, 9) - mu ** 2, 0))
    # (well clear of the couple: their glow reaches far into the sky, and goes with them)
    taken = ndi.binary_dilation(Ap > 0.02, iterations=8) | ndi.binary_dilation(Ac > 0.02, iterations=36)
    sky = (grain < 5) & ~((h > 45) & (h < 200) & (s_ > 0.2)) & ~taken & (yy < 1800)
    sky = ndi.binary_erosion(sky, iterations=3)
    lab, n = ndi.label(sky)
    sky = np.isin(lab, np.flatnonzero(ndi.sum(sky, lab, range(1, n + 1)) >= 5000) + 1)
    # and the sky in the bay between Krishna's face and his raised arms, which the open sky is too
    # far away to tell: smooth, and clear of him
    sky |= ((xx > 600) & (xx < 780) & (yy > 1540) & (yy < 1720) & (grain < 3)
            & ~ndi.binary_dilation(Ac > 0.5, iterations=8) & ~((h > 45) & (h < 200) & (s_ > 0.2)))
    obj = np.clip((np.sqrt(((P - smooth_fill(P, sky.astype(np.float32))) ** 2).sum(-1)) - 10) / 28, 0, 1)
    thing = obj > 0.004

    # whose is what. Where the couple and the pillar overlap, whichever matches the picture there
    # (Radha in front of the pillar; the flowers hanging over the rail in front of her). The couple's
    # layer stops short of the picture's edges once fitted: the rest of Radha's sari at the right
    # edge (where the picture differs from the pillar behind it) and of Krishna's yellow cloth at
    # the bottom left (its golden yellow) are taken from the picture
    ec = g(np.abs(cou[..., :3] - P).mean(-1), 2.5)
    ep = g(np.abs(pil[..., :3] - P).mean(-1), 2.5)
    couple = (Ac > 0.5) & ~((Ap > 0.5) & (ep < ec))
    couple = ndi.binary_opening(ndi.binary_closing(couple, iterations=2), iterations=2)
    sari = ndi.binary_closing((xx >= 1074) & (yy > 1030) & (yy < INVITATION_RAIL) & (ep > 28), iterations=3) & (xx >= 1074)
    cloth = (xx < 372) & (yy > 1760) & (h > 28) & (h < 62) & (s_ > 0.42) & (v > 0.55)
    cloth = ndi.binary_closing(ndi.binary_opening(cloth, iterations=2), iterations=4)
    lab, _ = ndi.label(cloth | (couple & (xx < 380)))
    joined = np.unique(lab[couple & (xx < 380) & (xx >= 356)])
    cloth &= np.isin(lab, joined[joined > 0])
    core = {"couple": couple | sari | cloth}
    core["pillar"] = (Ap > 0.5) & ~core["couple"]
    # (the bushes are leafy: a smooth patch of sky caught between Krishna's face and arms is not)
    core["bushes"] = ((obj > 0.5) & (yy > 1560) & (xx < 900) & (grain > 2.5)
                      & ~ndi.binary_dilation(core["couple"] | core["pillar"], iterations=2))
    # everything else in front of the sky goes with the nearest of them (the glow round the couple
    # with the couple, a leaf tip the pillar's layer lacks with the pillar)
    names = list(core)
    owner = np.argmin(np.stack([ndi.distance_transform_edt(~core[n]) for n in names]), 0)
    # and a speck of one inside another (a fold of the sari the pillar's layer happened to match)
    # goes with what is round it
    for i in range(len(names)):
        lab, n = ndi.label((owner == i) & thing)
        for j, sl in enumerate(ndi.find_objects(lab)):
            piece = lab[sl] == j + 1
            if piece.sum() >= 600:
                continue
            ring = ndi.binary_dilation(piece, iterations=2) & ~piece & thing[sl]
            if ring.any():
                owner[sl][piece] = np.bincount(owner[sl][ring], minlength=len(names)).argmax()
    own = {n: owner == i for i, n in enumerate(names)}

    # the backdrop: the sky; where things hide it, the sky layer's own shading, in the picture's
    # colours (their difference, carried in from the open sky and smoothed broadly)
    shift = g(smooth_fill(P - sky_layer, sky.astype(np.float32)), (40, 40, 0))
    hide = np.clip(g(ndi.binary_dilation(thing, iterations=3).astype(np.float32), 1.5), 0, 1)[..., None]
    back = P * (1 - hide) + np.clip(sky_layer + shift, 0, 255) * hide

    # the layers: the picture's colours, without the sky mixed into their soft edges
    a3 = obj[..., None]
    rgb = np.clip(np.where(a3 > 0.02, (P - (1 - a3) * back) / np.maximum(a3, 0.02), P), 0, 255)
    balcony = own["pillar"] & (yy >= INVITATION_RAIL)
    made = {
        "bushes": [rgb.copy(), obj * own["bushes"]],
        "pillar": [rgb.copy(), obj * (own["pillar"] & ~balcony)],
        "couple": [rgb.copy(), obj * own["couple"]],
        "balcony": [rgb.copy(), obj * balcony],
    }
    # what is hidden: the pillar behind Radha and Radha below the rail (from their own layers) ...
    hid = (Ap > 0.5) & own["couple"] & (yy < INVITATION_RAIL)
    made["pillar"][0][hid] = pil[..., :3][hid]
    made["pillar"][1] = np.maximum(made["pillar"][1], Ap * hid)
    hid = (Ac > 0.5) & balcony
    made["couple"][0][hid] = cou[..., :3][hid]
    made["couple"][1] = np.maximum(made["couple"][1], Ac * hid)
    # Radha and Krishna apart, so each can move on their own: Radha is all of the couple above the
    # lotus (her fingertips end just above it, at row 1525) and behind the balcony; Krishna the
    # rest. Their soft glow goes with whichever is nearer
    ca = made["couple"][1]
    solid = ca > 0.5
    upper = (yy < 1440) | ((xx > 660) & (yy < 1525)) | (xx > 880)
    nearer_her = ndi.distance_transform_edt(~(solid & upper)) <= ndi.distance_transform_edt(~(solid & ~upper))
    hers = np.where(solid, upper, nearer_her)
    made["radha"] = [made["couple"][0], ca * hers]
    made["krishna"] = [made["couple"][0], ca * ~hers]
    del made["couple"]
    # ... and the bushes behind Krishna and the balcony: the bushes on the left, mirrored on and on
    # (so they meet without a seam), leaves, flowers and the sky between them alike
    behind = (own["couple"] | balcony) & (yy > 1480)
    t = xx % 480
    mirror = np.where(t <= 240, t, 480 - t)
    for k in (0, 1):
        made["bushes"][k][behind] = made["bushes"][k][yy[behind], mirror[behind]]

    # save: the backdrop and the layers
    Image.fromarray(np.clip(back + 0.5, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "invitation-backdrop.webp"), "WEBP", quality=90, method=6)
    print("invitation-backdrop.webp", os.path.getsize(os.path.join(ASSETS, "invitation-backdrop.webp")))
    layout = []
    for name in INVITATION_LAYERS:
        c, a = made[name]
        ys, xs = np.nonzero(a > 2 / 255)
        l, t_, r, b = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        fn = f"invitation-{name}.webp"
        rgba = np.dstack([c, a * 255])[t_:b, l:r]
        Image.fromarray(np.clip(rgba + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, fn), "WEBP", quality=92, method=6)
        print(fn, r - l, "x", b - t_, os.path.getsize(os.path.join(ASSETS, fn)))
        layout.append({"name": name, "file": fn, "x": round(l / W, 5), "y": round(t_ / H, 5),
                       "w": round((r - l) / W, 5), "h": round((b - t_) / H, 5)})
    # and the sky near the palace and the couple (white, how near in its alpha), which keeps still
    # with them when the phone tilts while the open sky beyond slides, so their glow in it stays
    # with them: all of it within 70 pixels of them, none past 260, softly between; the picture's
    # own soft edge in it too (as the sky's), as it is laid over the sky that moves
    near = ndi.distance_transform_edt(~(core["couple"] | core["pillar"]))
    keep = np.clip((260 - near) / 190, 0, 1) ** 1.5 * edge_feather(W, H)
    rgba = np.zeros((H // 4, W // 4, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.asarray(Image.fromarray((keep * 255 + 0.5).astype(np.uint8)).resize((W // 4, H // 4), Image.BOX))
    Image.fromarray(rgba, "RGBA").save(os.path.join(ASSETS, "invitation-sky-near.png"), optimize=True)
    print("invitation-sky-near.png", os.path.getsize(os.path.join(ASSETS, "invitation-sky-near.png")))
    path = os.path.join(ASSETS, "invitation-layers.json")
    kept = json.load(open(path)) if os.path.exists(path) else {}   # (keeping anything else in it)
    json.dump({**kept, "layers": layout}, open(path, "w"), indent=1)

    # the layers put back together, against the picture
    out = back.copy()
    for name in INVITATION_LAYERS:
        c, a = made[name]
        out = out * (1 - a[..., None]) + c * a[..., None]
    d = np.abs(out - P).mean(-1)
    print("rebuilt vs the picture, mean difference", round(float(d.mean()), 3), "worst 1%", round(float(np.percentile(d, 99)), 2))
    if preview:  # the backdrop, each layer on grey, and all of them together
        tiles = [back] + [np.full_like(P, 70) * (1 - made[n][1][..., None]) + made[n][0] * made[n][1][..., None]
                          for n in INVITATION_LAYERS] + [out]
        Image.fromarray(np.clip(np.concatenate(tiles, 1), 0, 255).astype(np.uint8)).resize((len(tiles) * 375, 667)).save(preview)


# The lotus Krishna holds up to Radha, outlined on the invitation's picture
INVITATION_LOTUS = [(700, 1559), (704, 1546), (712, 1540), (717, 1534), (724, 1531), (727, 1526),
                    (735, 1524), (745, 1521), (755, 1523), (760, 1525), (770, 1527), (778, 1533),
                    (782, 1537), (796, 1546), (786, 1553), (777, 1561), (766, 1566), (755, 1568),
                    (748, 1576), (735, 1572), (722, 1574), (708, 1573), (703, 1566)]


def make_invitation_lotus(preview=None):
    """invitation-lotus-glow.webp: the soft light of the lotus between Radha's and Krishna's hands,
    for its glow that slowly swells and fades: a faint pink light over its petals, and round it a
    bloom of pink gold, fading out over some 60 pixels (its colour, how strong in its alpha;
    laid over the picture with a "screen" blend, it only adds light). Where it sits: "lotus" in
    invitation-layers.json."""
    W, H = 1125, 2000
    g = ndi.gaussian_filter
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(INVITATION_LOTUS, fill=255)
    lotus = g(np.asarray(m).astype(np.float32) / 255, 1.5)
    bloom = np.clip(g(lotus, 10) * 1.3 + g(lotus, 30) * 1.0, 0, 1)
    alpha = np.clip(np.maximum(lotus * 0.3, bloom * 0.8), 0, 1)
    core, halo = np.array([255, 214, 226]), np.array([255, 188, 160])
    colour = halo + (core - halo) * np.clip(lotus * 1.2 + g(lotus, 8) * 0.6, 0, 1)[..., None]
    ys, xs = np.nonzero(alpha > 1 / 255)
    l, t, r, b = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    rgba = np.dstack([colour, alpha * 255])[t:b, l:r]
    Image.fromarray(np.clip(rgba + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
        os.path.join(ASSETS, "invitation-lotus-glow.webp"), "WEBP", quality=90, method=6)
    path = os.path.join(ASSETS, "invitation-layers.json")
    layout = json.load(open(path))
    layout["lotus"] = {"x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)}
    json.dump(layout, open(path, "w"), indent=1)
    print("invitation-lotus-glow.webp", r - l, "x", b - t, os.path.getsize(os.path.join(ASSETS, "invitation-lotus-glow.webp")))
    if preview:  # the glow over the picture (screened), at full strength
        P = np.asarray(Image.open(os.path.join(ASSETS, "invitation-plain.webp")).convert("RGB")).astype(np.float32)
        lit = 255 - (255 - P) * (1 - colour / 255 * alpha[..., None])
        Image.fromarray(np.concatenate([P[1380:1720, 560:1000], lit[1380:1720, 560:1000]], 1).astype(np.uint8)).save(preview)


def make_invitation_haze(preview=None):
    """invitation-haze.webp: the dark smoky haze painted behind the invitation's wording, which
    invitation-plain and the page's sky leave out, for the card to bring back as the lettering
    pulls in: how much darker the reference's sky is than the page's (invitation-backdrop) there,
    as a colour to multiply it by (white = no change; half size, it is only soft). Where it sits:
    "haze" in invitation-layers.json. Its only differences from the reference are the fine grain
    and a faint shadow under the letters, which would show as ghostly letters while the lettering
    is still pulling in."""
    g = ndi.gaussian_filter
    ref = np.asarray(Image.open(os.path.join(ASSETS, "invitation.webp")).convert("RGB")).astype(np.float32) / 255
    H, W = ref.shape[:2]
    sky = np.asarray(Image.open(os.path.join(ASSETS, "invitation-backdrop.webp")).convert("RGB")
                     .resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    def placed(piece, mode):  # one layer's pixels where it sits on the picture (and the region)
        x, y, w, h = [round(piece[k] * (W if k in "xw" else H)) for k in "xywh"]
        name = piece.get("file") or f"invitation-{piece['name']}.webp"
        im = np.asarray(Image.open(os.path.join(ASSETS, name)).convert(mode).resize((w, h), Image.LANCZOS))
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
        return im[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) / 255, np.s_[y0:y1, x0:x1]
    # the lettering's light, as the page lays it on, and where the scene's layers cover the sky
    light = np.zeros((H, W), np.float32)
    for line in json.load(open(os.path.join(ASSETS, "invitation-text.json")))["lines"]:
        im, at = placed(line, "RGB")
        light[at] = np.maximum(light[at], im.max(-1))
    layout = json.load(open(os.path.join(ASSETS, "invitation-layers.json")))
    cover = np.zeros((H, W), np.float32)
    for layer in layout["layers"]:
        im, at = placed(layer, "RGBA")
        cover[at] = np.maximum(cover[at], im[..., 3])
    # the reference's sky, read where neither the lettering (with its glow) nor the scene is, and
    # spread smoothly in under the letters (from near to far, as the plain sky was)
    strokes = light > 0.25
    open_sky = (ndi.distance_transform_edt(~strokes) >= 24) & (cover < 0.02)
    hazed = None
    for sigma in (160, 80, 40, 20):
        den = g(open_sky.astype(np.float32), sigma)
        est = np.stack([g(ref[..., c] * open_sky, sigma) for c in range(3)], -1) / np.maximum(den, 1e-6)[..., None]
        trust = np.clip(den / 0.3, 0, 1)[..., None]
        hazed = est if hazed is None else trust * est + (1 - trust) * hazed
    hazed = np.stack([g(hazed[..., c], 10) for c in range(3)], -1)
    # how much darker than the page's sky (itself softened: its grain stays as it is), only round
    # the wording, fading out within some 150 pixels of it
    darker = np.clip(hazed / np.maximum(np.stack([g(sky[..., c], 3) for c in range(3)], -1), 1e-3), 0, 1)
    reach = np.clip((150 - ndi.distance_transform_edt(~strokes)) / 90, 0, 1)
    reach = g(reach * reach * (3 - 2 * reach), 8)
    haze = 1 - (1 - darker) * reach[..., None]
    ys, xs = np.nonzero((1 - haze).max(-1) > 1 / 255)
    l, t, r, b = xs.min() & ~1, ys.min() & ~1, (xs.max() + 2) & ~1, (ys.max() + 2) & ~1
    small = Image.fromarray(np.clip(haze[t:b, l:r] * 255 + 0.5, 0, 255).astype(np.uint8)).resize(
        ((r - l) // 2, (b - t) // 2), Image.LANCZOS)
    out = np.asarray(small).copy()
    out[out >= 253] = 255                              # its edges exactly white: no faint frame
    Image.fromarray(out).save(os.path.join(ASSETS, "invitation-haze.webp"), "WEBP", quality=90, method=6)
    layout["haze"] = {"x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)}
    json.dump(layout, open(os.path.join(ASSETS, "invitation-layers.json"), "w"), indent=1)
    print("invitation-haze.webp", out.shape[1], "x", out.shape[0], os.path.getsize(os.path.join(ASSETS, "invitation-haze.webp")),
          "darkest", round(float(1 - haze.min()), 3))
    if preview:  # the page at rest without the haze | with it | the reference (wording and below)
        back = np.ones((H, W, 3), np.float32)
        back[t:b, l:r] = np.asarray(Image.open(os.path.join(ASSETS, "invitation-haze.webp")).convert("RGB")
                                    .resize((r - l, b - t), Image.BILINEAR)).astype(np.float32) / 255
        pages = []
        for k in (np.ones_like(back), back):
            page = sky * k
            for layer in layout["layers"]:
                im, at = placed(layer, "RGBA")
                page[at] = page[at] * (1 - im[..., 3:]) + im[..., :3] * im[..., 3:]
            for line in json.load(open(os.path.join(ASSETS, "invitation-text.json")))["lines"]:
                im, at = placed(line, "RGB")
                page[at] = 1 - (1 - page[at]) * (1 - im)
            pages.append(page)
        strip = np.concatenate([p[200:1250] for p in pages + [ref]], 1)
        Image.fromarray(np.clip(strip * 255 + 0.5, 0, 255).astype(np.uint8)).resize(
            (strip.shape[1] // 2, strip.shape[0] // 2), Image.LANCZOS).save(preview)


def make_invitation_pillar_shine(preview=None):
    """invitation-pillar-shine.webp: the gold of the invitation's gilded pillar and carved balcony
    as they show on the page (white, their shape in the alpha; not where Radha or Krishna is in
    front of them, nor their vines and flowers), for a glint of light sliding down them every few
    seconds, and invitation-pillar-shine-glow.webp, its soft halo, for the bloom that travels with
    it (as venue-plaque-shine does for the venue's plaque). Where they sit: "pillarShine" in
    invitation-layers.json."""
    g = ndi.gaussian_filter
    pic = np.asarray(Image.open(os.path.join(ASSETS, "invitation-plain.webp")).convert("RGB")).astype(np.float32) / 255
    H, W = pic.shape[:2]
    layout = json.load(open(os.path.join(ASSETS, "invitation-layers.json")))
    cover = {}
    for layer in layout["layers"]:  # each layer's alpha where it sits on the picture
        x, y, w, h = [round(layer[k] * (W if k in "xw" else H)) for k in "xywh"]
        a = np.asarray(Image.open(os.path.join(ASSETS, f"invitation-{layer['name']}.webp")).convert("RGBA")
                       .resize((w, h), Image.LANCZOS))[..., 3].astype(np.float32) / 255
        full = np.zeros((H, W), np.float32)
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
        full[y0:y1, x0:x1] = a[y0 - y:y1 - y, x0 - x:x1 - x]
        cover[layer["name"]] = full
    seen = np.maximum(cover["pillar"] * (1 - cover["radha"]) * (1 - cover["balcony"]), cover["balcony"]) \
        * (1 - cover["krishna"])
    # not the vines and flowers on them, sunlit gold-green too: whatever sways in the breeze
    # (invitation-motion.png's g, which leaves the solid gilding still)
    sways = np.asarray(Image.open(os.path.join(ASSETS, "invitation-motion.png")).convert("RGB")
                       .resize((W, H), Image.BILINEAR))[..., 1].astype(np.float32) / 255
    seen *= 1 - np.clip(sways * 14, 0, 1)
    # and only where the pillar and the balcony stand (the vine hanging from the top, and the
    # leaves at the balcony's side, catch the sun in much the same gold)
    yy, xx = np.mgrid[0:H, 0:W]
    seen *= g(((xx >= 950 * W / 1125) | ((yy >= 1340 * H / 2000) & (xx >= 925 * W / 1125))).astype(np.float32), 4)
    h, s_, v = hsv(pic)
    warm = g(((h > 18) & (h < 50)).astype(np.float32), 0.8)
    golden = np.clip((v - 0.55) / 0.2, 0, 1) * np.clip((s_ - 0.15) / 0.15, 0, 1) * np.clip((0.8 - s_) / 0.1, 0, 1) * warm
    pale = np.clip((v - 0.8) / 0.12, 0, 1) * np.clip((0.28 - s_) / 0.1, 0, 1) * g((h < 60).astype(np.float32), 1)
    alpha = np.clip(g(np.maximum(golden, pale) * seen, 0.6), 0, 1)
    ys, xs = np.nonzero(alpha > 2 / 255)
    l, t, r, b = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    def save(a, name, quality):  # at half size: a passing glint needs no more
        rgba = np.zeros((b - t, r - l, 4), np.uint8)
        rgba[..., :3] = 255
        rgba[..., 3] = np.clip(a[t:b, l:r] * 255 + 0.5, 0, 255).astype(np.uint8)
        Image.fromarray(rgba, "RGBA").resize(((r - l) // 2, (b - t) // 2), Image.LANCZOS).save(
            os.path.join(ASSETS, name), "WEBP", quality=quality, method=6)
    save(alpha, "invitation-pillar-shine.webp", 85)
    save(np.clip(blur(alpha, 6) * 1.6, 0, 1), "invitation-pillar-shine-glow.webp", 80)
    layout["pillarShine"] = {"x": round(l / W, 5), "y": round(t / H, 5), "w": round((r - l) / W, 5), "h": round((b - t) / H, 5)}
    json.dump(layout, open(os.path.join(ASSETS, "invitation-layers.json"), "w"), indent=1)
    print("invitation-pillar-shine.webp", r - l, "x", b - t, os.path.getsize(os.path.join(ASSETS, "invitation-pillar-shine.webp")),
          "glow", os.path.getsize(os.path.join(ASSETS, "invitation-pillar-shine-glow.webp")))
    if preview:  # the picture | its gold, as it will catch the light
        lit = pic * (1 - alpha[..., None] * 0.85) + np.array([1, 0.2, 0.9]) * alpha[..., None] * 0.85
        strip = np.concatenate([pic, lit], 1)[:, :]
        Image.fromarray(np.clip(strip * 255, 0, 255).astype(np.uint8)).resize((W, H // 2 * 1), Image.LANCZOS).save(preview)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["families-text"]:  # only the lotus page's wording
        make_families_text(os.environ.get("TEXT_PREVIEW"))
        sys.exit()
    if sys.argv[1:2] == ["ceremony"]:  # the ceremony page: [layers from a folder], backdrop, wording
        if len(sys.argv) > 2:
            make_ceremony_layers(sys.argv[2])
        make_ceremony_backdrop(os.environ.get("BACKDROP_PREVIEW"))
        make_ceremony_text(os.environ.get("TEXT_PREVIEW"))
        make_ceremony_lotus()
        make_ceremony_glow()
        sys.exit()
    if sys.argv[1:2] == ["invitation-scene"]:  # the invitation page's layers, from a folder of layers
        make_invitation_scene(sys.argv[2], os.environ.get("INVITATION_PREVIEW"))
        sys.exit()
    if sys.argv[1:2] == ["venue"]:  # the venue page: its layers and wording, from a folder of layers
        make_venue(sys.argv[2], os.environ.get("VENUE_PREVIEW"))
        make_venue_falls()
        make_venue_lotus()
        make_venue_breeze()
        make_venue_shine()
        sys.exit()
    if sys.argv[1:] == ["venue-falls"]:  # the venue page's falling water (after "venue")
        make_venue_falls()
        sys.exit()
    if sys.argv[1:] == ["venue-shine"]:  # the glint on the venue page's QR plaque (after "venue")
        make_venue_shine(os.environ.get("VENUE_PREVIEW"))
        sys.exit()
    if sys.argv[1:] == ["venue-breeze"]:  # the venue page's flowers in the breeze (after "venue")
        make_venue_breeze(os.environ.get("VENUE_PREVIEW"))
        sys.exit()
    if sys.argv[1:] == ["venue-lotus"]:  # the venue page's lotus flowers, each on its own (after "venue")
        make_venue_lotus()
        sys.exit()
    if sys.argv[1:] == ["ceremony-glow"]:  # only the light along the ceremony arch's rim
        make_ceremony_glow(os.environ.get("GLOW_PREVIEW"))
        sys.exit()
    if sys.argv[1:] == ["ceremony-lotus"]:  # only the ceremony page's single lotus flowers
        make_ceremony_lotus()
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
    if sys.argv[1:] == ["invitation-pillar-shine"]:  # only the gold of the invitation's pillar, to glint
        make_invitation_pillar_shine(os.environ.get("SHINE_PREVIEW"))
        sys.exit()
    if sys.argv[1:] == ["invitation-haze"]:  # only the haze behind the invitation's wording
        make_invitation_haze(os.environ.get("HAZE_PREVIEW"))
        sys.exit()
    if sys.argv[1:] == ["invitation-lotus"]:  # only the glow of the lotus on the invitation
        make_invitation_lotus(os.environ.get("LOTUS_PREVIEW"))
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
