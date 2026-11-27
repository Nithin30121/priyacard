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
    """Masks over the invitation, in its own pixels: what must stay sharp."""
    from PIL import ImageDraw

    def poly(polys):
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        for pts in polys:
            d.polygon([(x * W / 944, y * H / 1665) for x, y in pts], fill=255)
        return np.asarray(m) > 0

    text = poly([[(110, 260), (830, 260), (830, 830), (110, 830)]])
    couple = poly([
        [(555, 805), (790, 800), (944, 890), (944, 1150), (800, 1155), (705, 1165), (690, 1300),
         (585, 1305), (585, 1195), (635, 1115), (595, 1000), (565, 900)],          # Radha
        [(285, 1215), (480, 1205), (565, 1255), (700, 1245), (712, 1355), (630, 1430), (612, 1665),
         (160, 1665), (230, 1515), (292, 1420), (270, 1300)],                       # Krishna
    ])
    return text, couple


def make_invitation_layers():
    im = Image.open(os.path.join(ASSETS, "invitation.webp")).convert("RGB")
    W, H = im.size
    rgb = np.asarray(im).astype(np.float32) / 255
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
    blurred = np.stack([g(rgb[..., c], 2.4) for c in range(3)], -1)
    depth = rgb * (1 - soften) + blurred * soften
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
        x0, y0, x1, y1 = [int(v) for v in (box[0] * W / 944, box[1] * H / 1665, box[2] * W / 944, box[3] * H / 1665)]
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

    sprite("flowers-left", (0, 1330, 300, 1665), blur=6)
    sprite("flowers-right", (10, 1290, 290, 1590), blur=6, flip=True)


def make_families_water(preview=None):
    """families-water.png: where the water on the lotus page may move (white), fading to black
    around everything that must stay perfectly still: the lettering and gold ornaments, the lotus
    flowers, lily pads and petals, the peacock feather and the stones. Half resolution."""
    from PIL import ImageDraw
    src = Image.open(os.path.join(ASSETS, "families.webp")).convert("RGB")
    W, H = src.size  # 941 x 1671
    im = np.asarray(src).astype(np.float32) / 255
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    mx, mn = im.max(2), im.min(2)
    d = np.maximum(mx - mn, 1e-6)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    v = mx
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    yy, xx = np.mgrid[0:H, 0:W]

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
    blossom = np.isin(lab, np.flatnonzero(sizes >= 80) + 1)
    blossom = ndi.binary_fill_holes(ndi.binary_closing(blossom, iterations=3))
    # the lettering and the gold ornaments: warm and bright, line by line down the centre
    text_box = np.zeros((H, W), bool)
    for x0, y0, x1, y1 in [(352, 358, 640, 452),      # top lotus ornament
                           (268, 462, 738, 612),      # Son of / Tony and Pepper
                           (296, 622, 704, 668),      # divider
                           (276, 678, 734, 812),      # Daughter of / Thor and Alex
                           (296, 832, 704, 878),      # divider
                           (222, 896, 774, 1152),     # We joyfully invite you to / Wedding
                           (318, 1152, 642, 1248)]:   # bottom lotus ornament
        text_box[y0:y1, x0:x1] = True
    gold = text_box & (v > 0.6) & ((h < 62) | (h > 338)) & (s > 0.2)

    # the feather's warm eye and gold quill sit inside the teal: close up its whole shape
    feather_box = (xx > 190) & (xx < 830) & (yy > 1215) & (yy < 1540)
    feather = ndi.binary_closing(feather & feather_box, structure=np.ones((3, 3)), iterations=10)
    feather = ndi.binary_fill_holes(feather)
    quill = Image.new("L", (W, H), 0)
    ImageDraw.Draw(quill).line([(420, 1330), (812, 1520)], fill=255, width=12)   # the quill tip
    feather |= np.asarray(quill) > 0

    # the stones, which are close in colour to the water: marked by hand
    stones = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(stones)
    for box in [(-10, 1358, 138, 1462), (-30, 1420, 92, 1535), (96, 1446, 280, 1565),
                (-20, 1505, 168, 1690), (152, 1552, 365, 1690), (335, 1605, 448, 1690),
                (435, 1612, 665, 1690), (795, 1578, 960, 1690)]:
        sd.ellipse(box, fill=255)

    still = (ndi.binary_dilation(leaves | blossom, iterations=2) | gold | feather
             | (np.asarray(stones) > 0))
    still = ndi.binary_opening(still, iterations=1) | gold | feather   # drop stray single pixels
    # moving water fades in over ~14px away from anything still, so nothing still is ever pulled
    # into the ripples
    dist = ndi.distance_transform_edt(~still)
    water = np.clip((dist - 4) / 14, 0, 1)
    water = water * water * (3 - 2 * water)
    out = Image.fromarray((water * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS)
    out = out.filter(ImageFilter.GaussianBlur(1))
    out.save(os.path.join(ASSETS, "families-water.png"), optimize=True)
    if preview:  # the mask over the picture: still areas tinted red
        p = np.asarray(src).astype(np.float32)
        p[..., 0] = p[..., 0] * water + (1 - water) * 255
        Image.fromarray(p.astype(np.uint8)).save(preview)


def hsv(im):
    """hue in degrees, saturation and value (0-1) of an RGB float image"""
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    mx, mn = im.max(2), im.min(2)
    d = np.maximum(mx - mn, 1e-6)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, s, mx


def make_festivities_motion(preview=None):
    """festivities-motion.png, the moving parts of the festivities page (half resolution):
      r  the pool: ripples (fading out around the steps, Radha's skirt, the lotus and the swan)
      g  flowers and leaves swaying in the breeze; brighter = freer to move (the tips of the
         hanging vines move most, where they hang from or cling to the pillar hardly at all)
      b  lotus flowers floating on the water, gently bobbing
    Radha, Krishna, the lettering, the pillar and the steps stay perfectly still."""
    from PIL import ImageDraw
    src = Image.open(os.path.join(ASSETS, "festivities.webp")).convert("RGB")
    W, H = src.size  # 1027 x 1531 (the purple night version)
    im = np.asarray(src).astype(np.float32) / 255
    h, s, v = hsv(im)
    yy, xx = np.mgrid[0:H, 0:W]

    def box(x0, y0, x1, y1):
        return (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)

    def shape(points):
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon(points, fill=255)
        return np.asarray(m) > 0

    pink = (h > 295) & (h < 352) & (s > 0.3) & (v > 0.4)
    leaf = (h > 60) & (h < 165) & (s > 0.28) & (v > 0.12)
    bloom = pink | leaf

    # --- the lettering: never moved, and nothing moving may come near it
    text_box = box(200, 50, 815, 835)
    lettering = text_box & (v > 0.5) & (s < 0.55) & ((h < 70) | (h > 330))
    lettering = ndi.binary_dilation(lettering, iterations=14)

    # --- flowers and leaves in the breeze, and how freely each part may move
    vine = bloom & box(630, 0, 1027, 475)               # hanging from the top, along the pillar
    pillar = bloom & box(850, 475, 1027, 672)           # climbing the pillar
    ledge = bloom & box(935, 1090, 1027, 1215)          # beside Krishna
    # distance from where the vines hang (the top edge) or cling (the pillar), in pixels
    from_top = yy.astype(np.float32)
    from_pillar = np.abs(xx - 985.0)
    reach_vine = np.clip(np.minimum(from_top, np.where(yy > 140, from_pillar, 1e9)) / 230, 0.3, 1)
    reach_pillar = np.clip(from_pillar / 110, 0.25, 1)
    sway = np.zeros((H, W), np.float32)
    for part, reach, grow in ((vine, reach_vine, 22), (pillar, reach_pillar, 18), (ledge, 0.35, 12)):
        part = ndi.binary_opening(part, iterations=1)
        # room around each sprig to move into (the plain night sky around it)
        halo = blur(ndi.binary_dilation(part, iterations=grow).astype(np.float32), 3)
        sway = np.maximum(sway, halo * reach)
    sway *= 1 - blur(lettering.astype(np.float32), 4)
    # the pillar's stone stays rigid: the flowers move over it, but it never bends
    stone = box(870, 120, W, 1110) & (s < 0.32) & (v > 0.28) & ~bloom
    stone = ndi.binary_opening(stone, iterations=2)
    sway *= 1 - blur(ndi.binary_dilation(stone, iterations=2).astype(np.float32), 2)

    # --- the pool: below the steps, from Radha's skirt to the right edge and down to the bottom
    # (the upper step ends at y≈1282, the lower step at y≈1332, Krishna's dupatta at y≈1338)
    pool = box(190, 1284, 580, H) | box(580, 1334, 835, H) | box(835, 1341, W, H)
    # her skirt spreads over the water: brighter (or, in its magenta folds, more saturated)
    # than the purple water, inside a rough outline of where she sits
    radha_area = shape([(0, 1040), (340, 1040), (430, 1200), (520, 1330), (562, 1385), (552, 1408),
                        (495, 1420), (488, 1462), (420, 1470), (300, 1482), (190, 1492), (0, 1492)])
    radha = radha_area & ((v > 0.46) | (s > 0.74) | (s < 0.36))
    radha = ndi.binary_fill_holes(ndi.binary_closing(radha, iterations=4))
    sw = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sw).ellipse((924, 1236, 1040, 1378), fill=255)
    swan = np.asarray(sw) > 0
    # lotus flowers and pads on the water (their pink reflections are water). The pale lotus by
    # the steps are the stone's own colour, so they are outlined by hand; the big ones in the
    # bottom corner stand out by colour.
    shapes = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shapes)
    for e in [(497, 1274, 556, 1306), (468, 1299, 585, 1316),      # lotus by the upper step
              (568, 1315, 652, 1360), (528, 1350, 688, 1376),      # lotus on the big pad
              (786, 1323, 821, 1344), (783, 1469, 834, 1500)]:     # two small ones
        sd.ellipse(e, fill=255)
    lotus_pink = (h > 300) & (h < 355) & (s > 0.4) & (v > 0.5)
    pad = (h > 30) & (h < 165) & (s > 0.25) & (v > 0.25)
    corner = (lotus_pink | pad) & box(822, 1395, W, H)
    floating = (np.asarray(shapes) > 0) | corner
    floating = ndi.binary_fill_holes(ndi.binary_closing(floating, iterations=3))
    lab, n = ndi.label(floating)
    sizes = ndi.sum(floating, lab, range(1, n + 1))
    floating = np.isin(lab, np.flatnonzero(sizes >= 40) + 1)
    still = ~pool | radha | swan | floating
    still = ndi.binary_opening(still, iterations=1) | ~pool | swan | floating
    dist = ndi.distance_transform_edt(~still)
    water = np.clip((dist - 3) / 12, 0, 1)
    water = water * water * (3 - 2 * water)
    bob = blur(ndi.binary_dilation(floating, iterations=6).astype(np.float32), 2)

    rgb = np.stack([water, np.clip(sway, 0, 1), bob], 2)
    out = Image.fromarray((rgb * 255).astype(np.uint8), "RGB").resize((W // 2, H // 2), Image.LANCZOS)
    out.save(os.path.join(ASSETS, "festivities-motion.png"), optimize=True)
    if preview:  # water tinted red, swaying flowers green, floating lotus blue
        p = np.asarray(src).astype(np.float32)
        for c, m in enumerate((water, np.clip(sway, 0, 1), bob)):
            p[..., c] = p[..., c] * (1 - 0.7 * m) + 255 * 0.7 * m
        Image.fromarray(p.astype(np.uint8)).save(preview)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0, 1)
    return t * t * (3 - 2 * t)


def make_festivities_tall(ratio=0.44, preview=None):
    """festivities-tall.webp: the festivities picture extended upwards and downwards so it is
    taller than any phone screen and can fill one edge to edge (each screen then trims some of
    the extension, never the picture itself). The original pixels are kept exactly as they are;
    above them the night sky continues, with stars like its own and the hanging flowers fading
    into the dark; below, the pool continues, darkening, its ripples and reflections fading out.
    Also writes festivities-tall-motion.png: festivities-motion.png extended to match, so the
    flowers and the water near each seam move on into the extension."""
    from scipy.ndimage import gaussian_filter, gaussian_filter1d
    src = np.asarray(Image.open(os.path.join(ASSETS, "festivities.webp")).convert("RGB")).astype(np.float32)
    H, W, _ = src.shape  # 1027 x 1531
    extra = int(round(W / ratio)) - H
    T = (extra // 2) // 2 * 2          # rows added above (even, to line up with the half-size map)
    B = (extra - T + 1) // 2 * 2       # rows added below
    xx = np.arange(W)[None, :]
    rng = np.random.default_rng(7)

    def extend(rows, edge_rows, floor, base_reach, mirror_depth, mirror_reach, tone):
        """`rows` new rows continuing from the edge (row 0 of `edge_rows` touches the seam).
        Close to the seam the edge's own detail is reflected (so the join is invisible), fading
        into an even `tone` (the open sky, the open water) that deepens to `floor`."""
        k = np.arange(1, rows + 1, dtype=np.float32)[:, None]                 # distance from seam
        base = floor + (tone - floor) * np.exp(-k / base_reach)[..., None] + 0 * xx[..., None]
        idx = np.minimum(k.astype(int) - 1, len(edge_rows) - 1)[:, 0]
        mirror = edge_rows[idx]                                                # reflected detail
        mirror = floor + (mirror - floor) * np.exp(-k / mirror_reach)[..., None]
        w = 1 - smoothstep(0.35 * mirror_depth, mirror_depth, k)              # (rows, W)
        return w[..., None] * mirror + (1 - w[..., None]) * base, w

    # --- above: night sky, the flowers in the top right fading into it
    top_depth = 34 + 96 * smoothstep(560, 660, xx.astype(np.float32))       # sky 34 rows, flowers 130
    sky_tone = src[0:24, 0:560].reshape(-1, 3).mean(0)          # the open sky along the top edge
    top, top_w = extend(T, src, np.array([12, 8, 22], np.float32), 300, top_depth, 70, sky_tone)
    # stars, as many and as bright as in the picture's own sky
    yy_s, xx_s = rng.uniform(0, T, 70), rng.uniform(0, W, 70)
    glow = np.zeros((T, W), np.float32)
    for y, x, b, r in zip(yy_s, xx_s, rng.uniform(70, 190, 70), rng.uniform(0.55, 1.0, 70)):
        y0, y1, x0, x1 = int(max(y - 4, 0)), int(min(y + 5, T)), int(max(x - 4, 0)), int(min(x + 5, W))
        gy, gx = np.mgrid[y0:y1, x0:x1]
        glow[y0:y1, x0:x1] += b * np.exp(-((gy - y) ** 2 + (gx - x) ** 2) / (2 * r * r))
    top += glow[..., None] * np.array([0.92, 0.88, 1.0], np.float32) * (1 - top_w[..., None])
    top = top[::-1]

    # --- below: the pool continues, darker, its ripples and the moon's reflection fading out
    bottom_rows = src[::-1]
    water_tone = src[H - 24:H, 300:820].reshape(-1, 3).mean(0)   # the open water along the bottom
    bottom, bot_w = extend(B, bottom_rows, np.array([14, 8, 26], np.float32), 220,
                           np.full((1, W), 70.0, np.float32), 110, water_tone)
    kb = np.arange(B, dtype=np.float32)[:, None]
    # gentle ripple lines across the water, like the picture's own, fading with distance
    wobble = gaussian_filter(rng.standard_normal((B, W)).astype(np.float32), (14, 60)) * 40
    lines = smoothstep(0.78, 1.0, 0.5 + 0.5 * np.sin(2 * np.pi * (kb / 12.0 + wobble)))
    bottom *= (1 + 0.16 * lines * np.exp(-kb / 260) * (1 - bot_w))[..., None]
    # the moon's reflection carries on downwards: soft dashes, spreading apart and fading
    dashes = np.zeros((B, W), np.float32)
    for cx, half in ((610, 22), (726, 19)):
        k, n = 14.0, 0
        while k < B:
            y = k + rng.uniform(-2, 2)
            x = cx + rng.uniform(-3, 3)
            hw, hh = half * (1 - 0.015 * n) * rng.uniform(0.8, 1.05), 3.2 + 0.15 * n
            bright = 0.95 * np.exp(-k / 170)
            y0, y1 = int(max(y - 3 * hh, 0)), int(min(y + 3 * hh + 1, B))
            gy, gx = np.mgrid[y0:y1, int(x - 1.6 * hw):int(x + 1.6 * hw) + 1]
            d = ((gx - x) / hw) ** 2 + ((gy - y) / hh) ** 2
            dashes[y0:y1, gx[0, 0]:gx[0, -1] + 1] = np.maximum(
                dashes[y0:y1, gx[0, 0]:gx[0, -1] + 1], bright * np.exp(-d * 1.6))
            k += 28 * (1 + 0.06 * n)
            n += 1
    dash_col = np.array([220, 172, 222], np.float32)
    a = (dashes * (1 - bot_w))[..., None]
    bottom = bottom * (1 - a) + dash_col * a

    tall = np.concatenate([top, src, bottom], 0)
    tall[T:T + H] = src                                        # the picture itself, untouched
    Image.fromarray(np.clip(tall, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "festivities-tall.webp"), "WEBP", quality=92, method=6)

    # --- the motion map, extended the same way (at half size)
    m = np.asarray(Image.open(os.path.join(ASSETS, "festivities-motion.png")).convert("RGB")).astype(np.float32)
    h2 = m.shape[0]
    k2 = np.arange(1, T // 2 + 1, dtype=np.float32)[:, None, None]
    m_top = m[np.minimum(k2[:, 0, 0].astype(int) - 1, h2 - 1)] * np.exp(-k2 / 40) * np.array([0, 1, 0])
    k3 = np.arange(1, B // 2 + 1, dtype=np.float32)[:, None, None]
    m_bot = m[::-1][np.minimum(k3[:, 0, 0].astype(int) - 1, h2 - 1)] * np.exp(-k3 / 70) * np.array([1, 0, 0])
    tall_m = np.concatenate([m_top[::-1], m, m_bot], 0)
    Image.fromarray(np.clip(tall_m, 0, 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "festivities-tall-motion.png"), optimize=True)
    if preview:
        Image.fromarray(np.clip(tall, 0, 255).astype(np.uint8)).save(preview)
    return W, T + H + B, T, B


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["festivities-tall"]:  # only the festivities page's extended picture
        print("size, rows added above, below:", make_festivities_tall(preview=os.environ.get("TALL_PREVIEW")))
        sys.exit()
    if sys.argv[1:] == ["water"]:  # only the lotus page's water map
        make_families_water(os.environ.get("WATER_PREVIEW"))
        print("families-water.png", os.path.getsize(os.path.join(ASSETS, "families-water.png")))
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
