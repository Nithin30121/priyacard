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


if __name__ == "__main__":
    d = make_aux()
    print("clouds", segment_clouds(d))
    make_noise()
    make_invitation_layers()
    if os.environ.get("DEPTH_PREVIEW"):  # optional: write a viewable copy of the depth map
        Image.fromarray((d * 255).astype(np.uint8)).resize((235, 418)).save(os.environ["DEPTH_PREVIEW"])
    for fn in ("sky-color.png", "sky-depth.png", "noise.png", "clouds.json",
               "invitation-depth.webp", "flowers-left.webp", "flowers-right.webp"):
        print(fn, os.path.getsize(os.path.join(ASSETS, fn)))
