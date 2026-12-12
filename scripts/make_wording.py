"""The card's own details lettered into its pictures' wording, in place of the sample ones they
were drawn with.

    python3 scripts/make_wording.py invitation    the first page: its heading over the couple's names,
                                                  and the groom's name
    python3 scripts/make_wording.py families      the lotus page: the parents' names
    python3 scripts/make_wording.py festivities   the festivities page: the events, their days and times
    python3 scripts/make_wording.py ceremony      the ceremony page: its day, date and time
    python3 scripts/make_wording.py venue         the venue page: the venue, its city, and the
                                                  QR code to its place on the map

Each page's wording is taken as it was first drawn (its pieces as committed in FIRST, so this can
be run again and again): what stays is kept exactly, and what changes is lettered anew in a
typeface near the picture's own, coloured, lit and haloed as the picture's own letters are (their
colour from top to bottom, and the glow or shadow round them, are measured off the letters they
take the place of). The pieces are written over the page's own, with where each sits, and the
page's picture with its wording (its blurred surround) is remade to match. Run it again after
remaking a page's wording with that page's own script, which letters it as first drawn."""

import io
import json
import os
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from scipy.optimize import nnls

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "src", "assets")
# the commit holding each page's wording as first drawn
FIRST = "91d2bdc"
FONTS = "/System/Library/Fonts/Supplemental/"
SCRIPT_WEIGHT = 1   # the script's weight (0 regular, 1 bold, 2 black): bold, to read on a phone
W, H = 1125, 2000


def first(name):
    """an asset as first drawn"""
    raw = subprocess.run(["git", "-C", ROOT, "show", f"{FIRST}:src/assets/{name}"], capture_output=True, check=True).stdout
    return json.loads(raw) if name.endswith(".json") else Image.open(io.BytesIO(raw))


def face(kind, size):
    """the typefaces nearest the pictures' own: a flowing script for names, an old-style serif for
    words, and for days and times one whose figures stand as tall as its capitals"""
    if kind == "script":
        return ImageFont.truetype(FONTS + "SnellRoundhand.ttc", size, index=SCRIPT_WEIGHT)
    if kind == "script-black":  # the same, heavier (so its hairlines, a P's bowl, hold up when small)
        return ImageFont.truetype(FONTS + "SnellRoundhand.ttc", size, index=2)
    if kind == "figures":
        return ImageFont.truetype("/System/Library/Fonts/Palatino.ttc", size, index=0)
    if kind == "figures-italic":    # and a word after them, in its italics
        return ImageFont.truetype("/System/Library/Fonts/Palatino.ttc", size, index=1)
    if kind == "name":          # the venue's name: a sturdier book face
        return ImageFont.truetype(FONTS + "Baskerville.ttc", size, index=4)
    if kind == "place":         # and its city, in italics
        return ImageFont.truetype(FONTS + "Charter.ttc", size, index=1)
    if kind == "italic":        # the invitation's heading
        return ImageFont.truetype(FONTS + "Hoefler Text.ttc", size, index=2)
    return ImageFont.truetype(FONTS + "Hoefler Text.ttc", size, index=0)


def coverage(parts, ss=4, pad=40, tracking=0, space=0):
    """[(text, kind, size)] set on one baseline: how much of each pixel the letters cover (worked
    at `ss` times the size, then brought down), and where the baseline is. `tracking` spaces the
    letters, `space` widens the spaces between words in the script (pixels)."""
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    fonts = [face(kind, round(size * ss)) for _, kind, size in parts]
    wider = [space if kind == "script" else 0 for _, kind, _ in parts]

    def width(text, font, more):
        if not tracking:
            return probe.textlength(text, font=font) + text.count(" ") * more * ss
        return sum(probe.textlength(c, font=font) for c in text) + tracking * ss * (len(text) - 1)

    span = sum(width(text, font, more) for (text, _, _), font, more in zip(parts, fonts, wider))
    asc = max(f.getmetrics()[0] for f in fonts)
    desc = max(f.getmetrics()[1] for f in fonts)
    w = int(span + 2 * pad * ss) // ss * ss + 4 * ss
    h = int(asc + desc + 2 * pad * ss) // ss * ss + 4 * ss
    img = Image.new("L", (w, h))
    draw = ImageDraw.Draw(img)
    x = pad * ss
    for (text, _, _), font, more in zip(parts, fonts, wider):
        if tracking:
            for c in text:
                draw.text((x, pad * ss + asc), c, font=font, fill=255, anchor="ls")
                x += probe.textlength(c, font=font) + tracking * ss
        else:
            # word by word (each kept whole, as the typeface pairs its letters), each space widened
            for k, word in enumerate(text.split(" ")):
                if k:
                    x += probe.textlength(" ", font=font) + more * ss
                draw.text((x, pad * ss + asc), word, font=font, fill=255, anchor="ls")
                x += probe.textlength(word, font=font)
    C = np.asarray(img.resize((w // ss, h // ss), Image.BOX)).astype(np.float32) / 255
    return C, (pad * ss + asc) / ss


def spaced(parts, gap, extra=None, squeeze=1):
    """[(text, kind, size)] set on one baseline word by word, each word as far from the one before
    as `gap` (pixels) where they come nearest within the height of the small letters (so every gap
    looks alike, whatever the letters either side, and a capital's sweep may reach back over or
    under the word before, as a hand sets it): how much of each pixel the letters cover, and where
    the baseline is. A serif part is set as it is, as one. `extra`: more room (pixels) before
    any word named in it; `squeeze`: the script's letters narrowed to so much of their width."""
    units = []
    for text, kind, size in parts:
        words = text.split() if kind == "script" else [text.strip()]
        units += [(w, kind, size) for w in words]
    inks = [coverage([u]) for u in units]
    inks = [(np.asarray(Image.fromarray(C).resize((round(C.shape[1] * squeeze), C.shape[0]), Image.BOX))
             if kind == "script" and squeeze != 1 else C, base) for (C, base), (_, kind, _) in zip(inks, units)]
    above = max(base for _, base in inks)
    h = int(np.ceil(above + max(C.shape[0] - base for C, base in inks)))
    # (the height of the small letters, of the largest script there)
    C, base = coverage([("x", "script", max(size for _, kind, size in units if kind == "script"))])
    band = np.zeros(h, bool)
    band[int(round(above - (base - extent(C)[0]))):int(round(above))] = True
    placed, right = [], None           # right: per row, how far the letters so far reach
    for C, base in inks:
        y = int(round(above - base))
        word = np.zeros((h, C.shape[1]), np.float32)
        word[y:y + C.shape[0]] = C
        ink = word > 0.3
        rows = ink.any(1)
        lefts = np.where(rows, ink.argmax(1), np.inf)
        if right is None:
            x = 0
        else:
            both = rows & np.isfinite(right) & band
            x = int(np.ceil(np.max(right[both] - lefts[both]) + gap + (extra or {}).get(units[len(placed)][0], 0)))
        placed.append((word, x))
        rights = np.where(rows, x + ink.shape[1] - 1 - ink[:, ::-1].argmax(1), -np.inf)
        right = rights if right is None else np.maximum(right, rights)
    out = np.zeros((h, max(x + word.shape[1] for word, x in placed)), np.float32)
    for word, x in placed:
        out[:, x:x + word.shape[1]] = np.maximum(out[:, x:x + word.shape[1]], word)
    return out, above


def extent(C, thr=0.5):
    """the rows and columns the letters themselves span"""
    ys, xs = np.nonzero(C > thr)
    return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1


class Light:
    """Letters as light (added to the picture with a "screen" blend, as the lotus and ceremony
    pages' wording is): their colour, row by row from top to bottom, and the glow round them (soft
    halos of a few widths), as measured off some of the picture's own letters (`light`, 0-255)."""
    SIGMAS = (1.5, 4, 9, 16)

    def __init__(self, light, cut=50, full=200):
        lum = light.mean(-1)
        C = np.clip((lum - cut) / (full - cut), 0, 1)
        core = C > 0.5
        top, bottom, _, _ = extent(C)
        rows = [np.median(light[y][core[y]], 0) if core[y].sum() > 3 else None for y in range(top, bottom)]
        seen = [i for i, r in enumerate(rows) if r is not None]
        grad = np.array([np.interp(range(len(rows)), seen, [rows[i][c] for i in seen]) for c in range(3)]).T
        self.grad = ndi.gaussian_filter1d(grad, 4, axis=0)
        out = (C == 0) & (ndi.distance_transform_edt(~core) < 22)
        X = np.stack([ndi.gaussian_filter(C, s)[out] for s in self.SIGMAS], 1)
        self.glow = np.stack([nnls(X, light[..., c][out])[0] for c in range(3)], 1)

    def letter(self, C):
        top, bottom, _, _ = extent(C)
        r = np.clip((np.arange(C.shape[0]) - top) / max(bottom - top, 1), 0, 1)
        col = np.stack([np.interp(r, np.linspace(0, 1, len(self.grad)), self.grad[:, c]) for c in range(3)], -1)
        glow = sum(ndi.gaussian_filter(C, s)[..., None] * self.glow[i] for i, s in enumerate(self.SIGMAS))
        return np.clip(C[..., None] * col[:, None] + (1 - C[..., None]) * glow, 0, 255)


class Paint:
    """Letters painted on (laid over the picture, as the festivities page's wording is): their
    colour, row by row from top to bottom, and the faint shadow under them, as measured off some
    of the picture's own letters (`rgba`, 0-255)."""
    SHADOWS = ((1, 1.2), (2, 2.5), (3, 5))    # (how far down, how soft) in pixels

    def __init__(self, rgba):
        a = rgba[..., 3] / 255
        lum = rgba[..., :3].mean(-1)
        C = a * np.clip((lum - 90) / 80, 0, 1)
        shade = np.clip(a - C, 0, 1)
        core = C > 0.8
        top, bottom, _, _ = extent(C)
        rows = [np.median(rgba[y, :, :3][core[y]], 0) if core[y].sum() > 3 else None for y in range(top, bottom)]
        seen = [i for i, r in enumerate(rows) if r is not None]
        grad = np.array([np.interp(range(len(rows)), seen, [rows[i][c] for i in seen]) for c in range(3)]).T
        self.grad = ndi.gaussian_filter1d(grad, 3, axis=0)
        self.shade = np.median(rgba[..., :3][(shade > 0.05) & (C < 0.05)], 0)
        near = (C < 0.05) & (ndi.distance_transform_edt(C < 0.5) < 12)
        X = np.stack([self.cast(C, dy, s)[near] for dy, s in self.SHADOWS], 1)
        self.k = nnls(X, shade[near])[0]

    @staticmethod
    def cast(C, dy, soft):
        return ndi.gaussian_filter(np.roll(C, dy, axis=0), soft)

    def letter(self, C):
        """the letters covering `C` of each pixel, as RGBA"""
        top, bottom, _, _ = extent(C)
        r = np.clip((np.arange(C.shape[0]) - top) / max(bottom - top, 1), 0, 1)
        col = np.stack([np.interp(r, np.linspace(0, 1, len(self.grad)), self.grad[:, c]) for c in range(3)], -1)[:, None]
        shade = np.clip(sum(k * self.cast(C, dy, s) for k, (dy, s) in zip(self.k, self.SHADOWS)), 0, 1)
        a = C + (1 - C) * shade
        rgb = (C[..., None] * col + ((1 - C) * shade)[..., None] * self.shade) / np.maximum(a, 1e-4)[..., None]
        return np.dstack([rgb, a * 255])


def over(under, rgba):
    a = rgba[..., 3:] / 255
    return under * (1 - a) + rgba[..., :3] * a


def eased(light, region=None, top=True, bottom=True, reach=18):
    """a piece of the picture's light whose glow was cut off where its neighbour's began (at its
    top, its bottom or the edge of `region`), faded out softly there instead, so it shows no edge
    once its neighbour is gone or moved"""
    h = light.shape[0]
    fade = np.ones(light.shape[:2], np.float32)
    rows = np.arange(h, dtype=np.float32)[:, None]
    if top:
        fade = np.minimum(fade, np.clip(rows / reach, 0, 1))
    if bottom:
        fade = np.minimum(fade, np.clip((h - 1 - rows) / reach, 0, 1))
    if region is not None:
        fade = np.minimum(fade, np.clip(ndi.distance_transform_edt(region) / reach, 0, 1))
    return light * (fade * fade * (3 - 2 * fade))[..., None]


def screen(under, light):
    return 255 - (255 - under) * (255 - light) / 255


def saved(img, name, quality=94):
    Image.fromarray(np.clip(img + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(ASSETS, name), "WEBP",
                                                                         quality=quality, method=6)
    return name


# ---------------------------------------------------------------------------------------------
# The invitation: its heading, over the couple's names, in the italic serif and the golden light it
# was lettered in, its capitals as tall, centred where the old one was and on its line; and the
# groom's name, the first of its words as the picture lettered them, centred where all of it was.

INVITATION_HEADING = "The Timeless Union of"
INVITATION_WAS = "The Wedding of"
INVITATION_LINE = 1           # its line of the lettering (from 0, the ornament above it)
INVITATION_WIDEST = 640       # no wider than this (pixels), clear of the flowers down the pillar
INVITATION_GROOM = "Vamshi"
INVITATION_GROOM_WAS = "Vamshi Krishna"
INVITATION_GROOM_LINE = 3


def groom(lines):
    """the groom's name as the card has it, its first words as the picture lettered them (their
    letters and glow just as they were), the rest taken away, centred where all of it was: its
    light, and where it goes (left, top)"""
    was, now = INVITATION_GROOM_WAS.split(), INVITATION_GROOM.split()
    if was[:len(now)] != now:
        sys.exit("the groom's name can only be the first words of the picture's own, %r, to keep its "
                 "lettering" % INVITATION_GROOM_WAS)
    e = lines[INVITATION_GROOM_LINE]
    light = np.asarray(first(e["file"]).convert("RGB")).astype(np.float32)
    x0, y0 = round(e["x"] * W), round(e["y"] * H)
    lum = light.mean(-1)
    strokes = lum > 110
    cols = strokes.any(0)
    xs = np.flatnonzero(cols)
    middle = (xs.min() + xs.max() + 1) / 2
    if len(now) < len(was):
        # its words, apart where no stroke crosses a column: the widest such gaps, one between each two
        runs, start = [], None
        for x in range(xs.min(), xs.max() + 1):
            if not cols[x] and start is None:
                start = x
            elif cols[x] and start is not None:
                runs.append((x - start, start, x))
                start = None
        gap = sorted(sorted(runs, reverse=True)[:len(was) - 1], key=lambda g: g[1])[len(now) - 1]
        kept = strokes.copy()
        kept[:, (gap[1] + gap[2]) // 2:] = False
        # each point's light goes with the word whose strokes are nearest it: the kept words' own,
        # fading out towards where the next word's began, with their glow carried on beyond, as
        # the picture's letters glow (measured off the whole name)
        nearer = ndi.distance_transform_edt(~(strokes & ~kept)) - ndi.distance_transform_edt(~kept)
        fade = np.clip(nearer / gap[0], 0, 1)
        fade = (fade * fade * (3 - 2 * fade))[..., None]
        C = np.clip((lum - 50) / 150, 0, 1) * (nearer > 0)
        gold = Light(light)
        glow = sum(ndi.gaussian_filter(C, s)[..., None] * gold.glow[i] for i, s in enumerate(Light.SIGMAS))
        light = light * fade + glow * (1 - fade)
        xs = np.flatnonzero(kept.any(0))
    shift = int(round(middle - (xs.min() + xs.max() + 1) / 2))
    ys, xs = np.nonzero(light.max(-1) > 1)
    t, b, l, r = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return light[t:b, l:r], (x0 + l + shift, y0 + t)


def invitation():
    lines = first("invitation-text.json")["lines"]
    e = lines[INVITATION_LINE]
    old = np.asarray(first(e["file"]).convert("RGB")).astype(np.float32)
    x0, y0 = round(e["x"] * W), round(e["y"] * H)
    gold = Light(old)
    lum = old.mean(-1)
    ys, xs = np.nonzero(lum > 110)
    left, right = xs.min() + x0, xs.max() + 1 + x0
    # its first capital, the T: how tall, and where it stands (on the line)
    cap = np.flatnonzero((lum[:, xs.min():xs.min() + 22] > 110).any(1))
    tall, line = cap.max() + 1 - cap.min(), cap.max() + 1 + y0
    # the size, from the T set the same way, and the letters' width, from the old words so set
    C, _ = coverage([("T", "italic", 40)])
    size = 40 * tall / (extent(C)[1] - extent(C)[0])
    C, _ = coverage([(INVITATION_WAS, "italic", size)])
    wide = float(np.clip((right - left) / (extent(C)[3] - extent(C)[2]), 0.9, 1.1))
    C, base = coverage([(INVITATION_HEADING, "italic", size)])
    if (extent(C)[3] - extent(C)[2]) * wide > INVITATION_WIDEST:
        size *= INVITATION_WIDEST / ((extent(C)[3] - extent(C)[2]) * wide)
        C, base = coverage([(INVITATION_HEADING, "italic", size)])
    C = np.asarray(Image.fromarray(C).resize((round(C.shape[1] * wide), C.shape[0]), Image.BOX))
    ink = gold.letter(C)
    ct, cb, cl, cr = extent(C)
    x = int(round((left + right) / 2 - (cl + cr) / 2))
    y = int(round(line - base))
    ys, xs = np.nonzero(ink.max(-1) > 1)
    ink = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    x, y = x + xs.min(), y + ys.min()
    h, w = ink.shape[:2]
    saved(ink, e["file"])
    name, (gx, gy) = groom(lines)
    gh, gw = name.shape[:2]
    saved(name, lines[INVITATION_GROOM_LINE]["file"])
    layout = json.load(open(os.path.join(ASSETS, "invitation-text.json")))
    for k, (px, py, pw, ph) in ((INVITATION_LINE, (x, y, w, h)), (INVITATION_GROOM_LINE, (gx, gy, gw, gh))):
        layout["lines"][k] = {**layout["lines"][k], "x": round(px / W, 5), "y": round(py / H, 5),
                              "w": round(pw / W, 5), "h": round(ph / H, 5)}
    json.dump(layout, open(os.path.join(ASSETS, "invitation-text.json"), "w"), indent=1)
    print(INVITATION_HEADING, "size", round(size, 1), "letters", round(wide, 3), "as wide; at", x, y, w, h,
          "(the old line", left, "to", right, ")")
    print(INVITATION_GROOM, "at", gx, gy, gw, gh, "(%s was at %d, %d, %d, %d)" % (
        INVITATION_GROOM_WAS, *[round(lines[INVITATION_GROOM_LINE][k] * (W if k in "xw" else H)) for k in "xywh"]))

    # and the picture with its wording (the page's blurred surround, and the art the opening
    # shows): where the old heading and name were (and their soft shadow), the hazy sky round them
    # carried in smoothly, with the rest of the wording there added back and the new ones over it
    picture = np.asarray(first("invitation.webp").convert("RGB")).astype(np.float32)
    was, others, now = np.zeros_like(picture), np.zeros_like(picture), np.zeros_like(picture)
    for k, f in enumerate(lines):
        img = np.asarray(first(f["file"]).convert("RGB")).astype(np.float32)
        ox, oy = round(f["x"] * W), round(f["y"] * H)
        part = was if k in (INVITATION_LINE, INVITATION_GROOM_LINE) else others
        part[oy:oy + img.shape[0], ox:ox + img.shape[1]] = screen(part[oy:oy + img.shape[0], ox:ox + img.shape[1]], img)
    now[y:y + h, x:x + w] = ink
    now[gy:gy + gh, gx:gx + gw] = screen(now[gy:gy + gh, gx:gx + gw], name)
    # (the old heading's soft shadow round its letters too)
    gone = ndi.binary_dilation((was.max(-1) > 2) | (now.max(-1) > 2), iterations=14)
    sky = np.clip(255 - (255 - picture) * 255 / np.maximum(255 - others, 1), 0, 255)   # (its other wording taken off)
    sky = membrane(sky, ndi.binary_dilation(gone, iterations=6), np.ones(gone.shape, bool))
    gone = np.clip(ndi.gaussian_filter(gone.astype(np.float32), 4) * 1.5, 0, 1)
    bare = picture * (1 - gone[..., None]) + screen(sky, others) * gone[..., None]
    saved(screen(bare, now), "invitation.webp", 92)


# ---------------------------------------------------------------------------------------------
# The lotus page: "Son of <his parents>" and "Daughter of <hers>", each pair on two lines now, in
# the script of the names they replace (their "and", and the "Smt.", in the serif of the
# picture's "and"); the ornament above them raised into the open water above it, and all between
# it and the second divider spread evenly; the divider, "We joyfully invite you to" and "Wedding"
# stay where they were.

FAMILIES_NAMES = (
    [("Yellambhai Jayasimha Reddy", "script", 1)],
    [("and Smt. ", "serif", 0.53), ("Dattasri", "script", 1)],
    [("Kondeti Gopala Krishna", "script", 1)],
    [("and Smt. ", "serif", 0.53), ("Durga Vani", "script", 1)],
)
FAMILIES_NAME_SIZE = 74       # the script's size (pixels of the picture): as large as lets the
                              # longest line clear the big lily pad beside it
FAMILIES_SQUEEZE = 0.82       # its letters narrower than the typeface's own (its are generous), so
                              # the longest line, larger, still fits beside the pads
FAMILIES_WORD_GAP = 21        # how near one word of the names comes to the next (pixels), at the
                              # nearest across their small letters
# (and by eye, more before a word whose capital sweeps back over the word before it)
FAMILIES_KERN = {"Jayasimha": 13}
FAMILIES_MIDDLE = 612         # the middle of the names (pixels across; the wording's is 600, the
                              # names a touch to the right to keep clear of the lily pads)
FAMILIES_NAME_PITCH = 74      # from one line of names to the next (pixels down)
FAMILIES_TOP = 256            # the top of the ornament's letters (pixels down): in the open water
                              # above, its scrolls above the lily pad there
FAMILIES_BELOW_PAD = 466      # the names no higher than this (pixels down), below that lily pad
# the gaps down the page (between what the letters span), from the ornament to the second divider:
# all alike, but those from "Son of" and "Daughter of" to their names, this much of the rest
FAMILIES_LABEL_GAP = 0.55
# in the piece holding "Wedding" (its own pixels), the strokes wholly below this row are those of
# the ornament under the word
FAMILIES_ORNAMENT_FROM = 240
# and in the word's place, in the script of the names and the word's own gold, as wide as this at
# most (pixels; the word was about 620, the longest line of names above 844) and no taller than the word was, centred in the room the
# word had between the line above and the ornament
FAMILIES_CLOSING = "Circle of Promises"
# and a heading at the top of the page, in the same script and gold, in the open water between the
# lily pads up there (its letters from row to row, pixels down), centred on the wording's middle
FAMILIES_HEADING = "Our Families"
FAMILIES_HEADING_ROWS = (58, 146)
FAMILIES_HEADING_MIDDLE = 600
# and the line over it, worded so, in the old-style serif and the gold it was lettered in (the
# typeface's letters a little wider than the picture's, so narrowed to theirs)
FAMILIES_INVITE = "We joyfully invite you to the"
FAMILIES_INVITE_WAS = "We joyfully invite you to"
FAMILIES_CLOSING_WIDEST = 820
FAMILIES_CLOSING_ROOM = 120
# the gold shimmer across it: over the top of its piece, this many pixels of the picture (the
# card's box for it is as tall), on its letters (softened this much for the bloom with it)
FAMILIES_SHINE_ROWS = 236
FAMILIES_SHINE_SOFT = 7


def reinvited(old, x0, y0):
    """`old` (the light of "We joyfully invite you to", at `x0`, `y0` on the picture) as
    FAMILIES_INVITE: as tall from its ascenders to its descenders, its letters as narrow, on its
    line and centred where it was. Returns the new light and where it goes."""
    gold = Light(old)
    lum = old.mean(-1)
    ys, xs = np.nonzero(lum > 100)
    top, bottom, left, right = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    # (its W stands on the line)
    cap = np.flatnonzero((lum[:, left:left + 30] > 100).any(1))
    line = cap.max() + 1
    C, _ = coverage([(FAMILIES_INVITE_WAS, "serif", 40)])
    t, b, l, r = extent(C)
    size = 40 * (bottom - top) / (b - t)
    C, _ = coverage([(FAMILIES_INVITE_WAS, "serif", size)])
    wide = float(np.clip((right - left) / (extent(C)[3] - extent(C)[2]), 0.85, 1.1))
    C, base = coverage([(FAMILIES_INVITE, "serif", size)])
    C = np.asarray(Image.fromarray(C).resize((round(C.shape[1] * wide), C.shape[0]), Image.BOX))
    ink = gold.letter(C)
    t, b, l, r = extent(C)
    x = int(round(x0 + (left + right) / 2 - (l + r) / 2))
    y = int(round(y0 + line - base))
    print(FAMILIES_INVITE, "size", round(size, 1), "letters", round(wide, 3), "as wide;", x + l, "to", x + r,
          "across (the old line", x0 + left, "to", x0 + right, ")")
    return ink, x, y


def heading(gold):
    """FAMILIES_HEADING lettered in `gold`, and where it goes: (light, left, top)"""
    C, _ = coverage([(FAMILIES_HEADING, "script", 100)])
    t, b, l, r = extent(C)
    top, bottom = FAMILIES_HEADING_ROWS
    size = 100 * (bottom - top) / (b - t)
    C, _ = coverage([(FAMILIES_HEADING, "script", size)])
    t, b, l, r = extent(C)
    x, y = FAMILIES_HEADING_MIDDLE - (l + r) / 2, top - t
    print(FAMILIES_HEADING, "size", round(size, 1), "letters", round(x + l), "to", round(x + r), "across,", top, "to", bottom, "down")
    return gold.letter(C), x, y


def relettered(word, below):
    """`word` (the light of "Wedding", its ornament taken off) as FAMILIES_CLOSING, the space it
    had reaching down to row `below` (where the ornament under it begins)"""
    gold = Light(word)
    ys, xs = np.nonzero(word.mean(-1) > 100)
    top, bottom, middle = ys.min(), ys.max() + 1, (xs.min() + xs.max() + 1) / 2
    C, _ = coverage([(FAMILIES_CLOSING, "script", 100)])
    t, b, l, r = extent(C)
    size = 100 * min(FAMILIES_CLOSING_WIDEST / (r - l), (bottom - top) / (b - t))
    C, _ = coverage([(FAMILIES_CLOSING, "script", size)])
    ink = gold.letter(C)
    t, b, l, r = extent(C)
    x = int(round(middle - (l + r) / 2))
    y = int(round((top + below) / 2 - (t + b) / 2))
    assert x >= 0 and y >= 0 and x + ink.shape[1] <= word.shape[1] and y + ink.shape[0] <= word.shape[0], (x, y)
    out = np.zeros_like(word)
    out[y:y + ink.shape[0], x:x + ink.shape[1]] = ink
    print(FAMILIES_CLOSING, "size", round(size, 1), "letters", x + l, "to", x + r, "across,", y + t, "to", y + b,
          "down (the word was", xs.min(), "to", xs.max() + 1, "and", top, "to", bottom, ")")
    return out


def reornamented(wedding, ornament):
    """"Wedding" with the ornament under it (drawn lopsided in the picture: its swirls on the right
    fading out where the g's tail comes down, an arc over those on the left alone) taken away, and
    in its place `ornament` (the one at the top of the page, whose flourishes match), as tall as
    the old one and centred where it was"""
    strokes, _ = ndi.label(wedding.mean(-1) > 25)
    below = [i + 1 for i, sl in enumerate(ndi.find_objects(strokes)) if sl[0].start >= FAMILIES_ORNAMENT_FROM]
    _, (iy, ix) = ndi.distance_transform_edt(strokes == 0, return_indices=True)
    theirs = np.isin(strokes[iy, ix], below)
    ys, xs = np.nonzero(np.isin(strokes, below) & (wedding.mean(-1) > 60))
    old = (ys.min() + ys.max() + 1) / 2, ys.max() + 1 - ys.min()
    word = eased(wedding * (~theirs)[..., None], region=~theirs, top=False, bottom=False)
    if FAMILIES_CLOSING:
        word = relettered(word, int(np.flatnonzero((wedding.mean(-1) > 60) & theirs)[0] // wedding.shape[1]))
    # (the old ornament's middle across: its lotus's, the largest of its strokes)
    lotus, n = ndi.label(np.isin(strokes, below) & (wedding.mean(-1) > 60))
    sl = ndi.find_objects(lotus)[int(np.argmax(ndi.sum(lotus > 0, lotus, range(1, n + 1))))]
    middle = (sl[1].start + sl[1].stop) / 2
    ys, xs = np.nonzero(ornament.mean(-1) > 60)
    scale = old[1] / (ys.max() + 1 - ys.min())
    h, w = round(ornament.shape[0] * scale), round(ornament.shape[1] * scale)
    new = np.stack([np.asarray(Image.fromarray(ornament[..., c]).resize((w, h), Image.LANCZOS)) for c in range(3)], -1)
    new = np.clip(new, 0, 255)
    top = int(round(old[0] - (ys.min() + ys.max() + 1) / 2 * scale))
    left = int(round(middle - (xs.min() + xs.max() + 1) / 2 * scale))
    out = np.zeros((max(word.shape[0], top + h), word.shape[1], 3), np.float32)
    out[:word.shape[0]] = word
    out[top:top + h, left:left + w] = screen(out[top:top + h, left:left + w], new)
    ink_word = word.mean(-1) > 100
    ink_new = np.zeros(out.shape[:2], bool)
    ink_new[top:top + h, left:left + w] = new.mean(-1) > 100
    near = ndi.distance_transform_edt(~ink_word[:out.shape[0]] if ink_word.shape[0] == out.shape[0] else
                                      ~np.pad(ink_word, ((0, out.shape[0] - ink_word.shape[0]), (0, 0))))
    print("the new ornament under Wedding: scaled", round(scale, 3), "nearest the word", round(float(near[ink_new].min()), 1))
    return out


def families():
    plain = np.asarray(Image.open(os.path.join(ASSETS, "families-plain.webp")).convert("RGB")).astype(np.float32)
    lines = first("families-text.json")["lines"]
    piece = [np.asarray(first(e["file"]).convert("RGB")).astype(np.float32) for e in lines]
    at = [(round(e["x"] * W), round(e["y"] * H)) for e in lines]
    # "Daughter of" apart from the names under it: what is nearer its letters than theirs
    both = piece[4]
    lum = both.mean(-1)
    strokes, n = ndi.label(lum > 60)
    mids = np.array([(sl[0].start + sl[0].stop) / 2 for sl in ndi.find_objects(strokes)])
    upper = np.isin(strokes, np.flatnonzero(mids + at[4][1] < 876) + 1)
    _, (iy, ix) = ndi.distance_transform_edt(strokes == 0, return_indices=True)
    mine = upper[iy, ix]
    daughter = eased(both * mine[..., None], region=mine)
    # the names' gold, measured off "Tony and Pepper" and "Thor and Alex"
    gold = Light(piece[2])

    # what stays, as (light, left, top): the ornament, "Son of", the dividers, "Daughter of", the
    # invitation and "Wedding" (those that move, or whose neighbour does, faded where they were
    # cut from it)
    piece[0], piece[1], piece[3] = eased(piece[0]), eased(piece[1]), eased(piece[3])
    piece[5], piece[6] = eased(piece[5]), eased(piece[6], bottom=False)
    if FAMILIES_INVITE != FAMILIES_INVITE_WAS:
        piece[6], *at[6] = reinvited(np.asarray(first(lines[6]["file"]).convert("RGB")).astype(np.float32), *at[6])
        at[6] = tuple(at[6])
    # (room either side of "Wedding" for what takes its place)
    piece[7] = np.pad(piece[7], ((0, 0), (FAMILIES_CLOSING_ROOM, FAMILIES_CLOSING_ROOM), (0, 0)))
    at[7] = (at[7][0] - FAMILIES_CLOSING_ROOM, at[7][1])
    piece[7] = reornamented(piece[7], piece[0])

    def kept(i, down=0):
        return piece[i], at[i][0], at[i][1] + down

    names = []
    for parts in FAMILIES_NAMES:
        C, base = spaced([(t, k, FAMILIES_NAME_SIZE * s) for t, k, s in parts], FAMILIES_WORD_GAP, FAMILIES_KERN,
                         FAMILIES_SQUEEZE)
        L = gold.letter(C)
        t, b, l, r = extent(C)
        names.append((L, base, (l + r) / 2))

    def span(img):
        ys = np.flatnonzero((img.mean(-1) > 100).any(1))
        return ys.min(), ys.max() + 1

    # from the ornament (at FAMILIES_TOP) down to the second divider (which stays): "Son of", the
    # first pair of names, the divider, "Daughter of", the second pair, the gaps between them
    # alike (those under the labels smaller), so long as the first names come below the lily pad
    def pair(a, b, top):
        """two lines of names, the letters of the first starting at `top`: their tops, and where
        the letters of the second end"""
        (La, ba, _), (Lb, bb, _) = a, b
        base_b = top - span(La)[0] + ba + FAMILIES_NAME_PITCH
        return top - span(La)[0], base_b - bb, base_b - bb + span(Lb)[1]

    heights = [span(img)[1] - span(img)[0] for img in (piece[0], piece[1], piece[3], daughter)]
    pairs = [pair(names[0], names[1], 0)[2], pair(names[2], names[3], 0)[2]]
    div2_top = at[5][1] + span(piece[5])[0]
    room = div2_top - FAMILIES_TOP - sum(heights) - sum(pairs)
    k = FAMILIES_LABEL_GAP
    gap = room / (4 + 2 * k)
    first_names = FAMILIES_TOP + heights[0] + heights[1] + (1 + k) * gap
    lead = gap
    if first_names < FAMILIES_BELOW_PAD:
        # (the ornament further from "Son of", and the rest closer, alike)
        gap = (room - (FAMILIES_BELOW_PAD - FAMILIES_TOP - heights[0] - heights[1])) / (3 + k)
        lead = room - (3 + 2 * k) * gap
    print("gaps", round(lead), round(gap), round(k * gap))

    stack = []
    y = FAMILIES_TOP

    def add(img, x, top):
        stack.append((img, x, top - span(img)[0]))
        return top + span(img)[1] - span(img)[0]

    y = add(piece[0], at[0][0], y) + lead
    y = add(piece[1], at[1][0], y) + k * gap
    for (a, b), after in (((names[0], names[1]), gap), ((names[2], names[3]), gap)):
        ta, tb, end = pair(a, b, y)
        stack += [(a[0], FAMILIES_MIDDLE - a[2], ta), (b[0], FAMILIES_MIDDLE - b[2], tb)]
        y = end + after
        if a is names[0]:
            y = add(piece[3], at[3][0], y) + gap
            y = add(daughter, at[4][0], y) + k * gap
    stack += [kept(5), kept(6), kept(7)]
    if FAMILIES_HEADING:
        stack.insert(0, heading(Light(np.asarray(first(lines[7]["file"]).convert("RGB")).astype(np.float32))))

    for f in [f for f in os.listdir(ASSETS) if f.startswith("families-text-")]:
        os.remove(os.path.join(ASSETS, f))
    layout, light = [], np.zeros_like(plain)
    for k, (img, x, y) in enumerate(stack):
        x, y = int(round(x)), int(round(y))
        ys, xs = np.nonzero(img.max(-1) > 1)
        img = img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        x, y = x + xs.min(), y + ys.min()
        h, w = img.shape[:2]
        light[y:y + h, x:x + w] = screen(light[y:y + h, x:x + w], img)
        name = saved(img, f"families-text-{k + 1}.webp")
        layout.append({"file": name, "x": round(x / W, 5), "y": round(y / H, 5), "w": round(w / W, 5), "h": round(h / H, 5)})
        print(name, x, y, w, h)
    json.dump({"lines": layout}, open(os.path.join(ASSETS, "families-text.json"), "w"), indent=1)
    # and the picture with its wording (the page's blurred surround, and the art the opening
    # shows): the plain pond with all of it added
    saved(screen(plain, light), "families.webp", 90)
    shine(img)
    return light


def shine(last):
    """families-shine.webp: the letters of the lotus page's last line (white, their shape in the
    alpha) over the top FAMILIES_SHINE_ROWS of its piece, for the gold light that sweeps across
    them, and families-shine-glow.webp, the same softened into a halo, for the bloom with it"""
    lum = (last / 255) @ np.array([0.299, 0.587, 0.114], np.float32)
    cut = FAMILIES_SHINE_ROWS
    alpha = np.zeros((cut, lum.shape[1]), np.float32)
    rows = min(cut, lum.shape[0])
    alpha[:rows] = np.clip((lum[:rows] - 0.3) / 0.4, 0, 1)
    alpha = alpha * alpha * (3 - 2 * alpha)
    alpha *= np.clip((cut - np.arange(cut)) / 14, 0, 1)[:, None]
    rgba = np.zeros(alpha.shape + (4,), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(ASSETS, "families-shine.webp"), "WEBP", quality=90, method=6)
    rgba[..., 3] = np.clip(ndi.gaussian_filter(alpha, FAMILIES_SHINE_SOFT) * 1.7 * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(ASSETS, "families-shine-glow.webp"), "WEBP", quality=85, method=6)
    print("families-shine.webp and its glow", rgba.shape[1], "x", rgba.shape[0])


# ---------------------------------------------------------------------------------------------
# The festivities page: its events are now the Mehendi, the Haldi, the Pellikoduku Pellikuthuru
# and the Wedding, in that order, each with its own picture (the Pellikoduku Pellikuthuru in the
# Sangeet's row, with its drum). Each event's name, the bar beside it and the mark between its
# day and its time are the picture's own; the day and the time are lettered anew (the day where
# the old one began, the time ending FESTIVITIES_RIGHT across, the mark halfway between). The
# Pellikoduku Pellikuthuru's name is lettered anew too, in a script like the picture's, a little
# smaller than the others (it is long); a name given on more than one line grows its row as much
# taller (its bar drawn out to match, its picture centred beside it). The events stand as far
# apart as they first did, with the dividers between them, and the closing ornament after the
# last.

# (its name, the row it was drawn in, its picture, its day, its time[, its new name's lines, and
# the old name there, by which to size them])
FESTIVITIES_EVENTS = (
    ("mehendi", 6, "festivities-icon-2.webp", "9 Feb 2027", "6:00 PM"),
    ("haldi", 4, "festivities-icon-1.webp", "10 Feb 2027", "6:00 AM"),
    ("pellikuthuru", 8, "festivities-icon-3.webp", "10 Feb 2027", "11:30 AM",
     (("Pellikoduku Pellikuthuru",), "Sangeet")),
    ("wedding", 10, "festivities-icon-4.webp", "11 Feb 2027", "9:18 AM"),
)
FESTIVITIES_NAME_MOST = 0.8   # a new name at most this much of the others' size (less if it must, to fit)


def swashed(text, size):
    """`text` in the script, its capitals in its black weight (a P's bowl lost, smaller, in the
    bold), as parts for coverage()"""
    parts = []
    for c in text:
        kind = "script-black" if c.isupper() else "script"
        if parts and parts[-1][1] == kind:
            parts[-1] = (parts[-1][0] + c, kind, size)
        else:
            parts.append((c, kind, size))
    return parts
FESTIVITIES_NAME_GAP = 5      # between its lines' letters (pixels)
# after each time, in the figures' italics and this much of their size; the times (with it) all
# ending this far across (pixels), short of the flowers down the pillar; and to leave room for it,
# the days and times this much of the old ones' size
FESTIVITIES_AFTER = "onwards"
FESTIVITIES_AFTER_SIZE = 0.72
FESTIVITIES_RIGHT = 940
FESTIVITIES_FIGURES = 0.95
FESTIVITIES_FIRST_BAR = 423   # where the first event's bar begins (pixels down; as it was)
FESTIVITIES_PITCH = 162       # from one event to the next (pixels down; it was 161 to 165)
FESTIVITIES_DIVIDER = 111     # from an event's bar to the divider under it (it was 109 to 113)
FESTIVITIES_CLOSING = 124     # from the last event's bar to the closing ornament (as it was)


def festivities():
    old = first("festivities-text.json")
    lines, icons = old["lines"], old["icons"]

    def load(e):
        return np.asarray(first(e["file"]).convert("RGBA")).astype(np.float32), round(e["x"] * W), round(e["y"] * H)

    def parts(rgba):
        """each mark of a piece (its letters with what is round them), with what it spans"""
        a, lum = rgba[..., 3] / 255, rgba[..., :3].mean(-1)
        lab, n = ndi.label(ndi.binary_dilation((a > 0.6) & (lum > 150), iterations=3))
        _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
        return lab[iy, ix] * (a > 0), ndi.find_objects(lab)

    # the day and time's paint, measured off the first event's
    rgba, x0, y0 = load(lines[4])
    owner, spans = parts(rgba)
    bar = min(spans, key=lambda sl: sl[1].start)[0].start
    dated = [k + 1 for k, sl in enumerate(spans) if sl[0].start >= bar + 60]
    paint = Paint(np.where(np.isin(owner, dated)[..., None], rgba, 0))

    def lay(out, ink, x, y):
        """`ink` (RGBA) laid over `out` with its corner at x, y"""
        h, w = ink.shape[:2]
        x, y = int(round(x)), int(round(y))
        region = out[max(y, 0):y + h, x:x + w]
        src = ink[max(-y, 0):max(-y, 0) + region.shape[0], :region.shape[1]]
        a = src[..., 3:] / 255
        region[..., :3] = region[..., :3] * (1 - a) + src[..., :3] * a     # (straight colour, as it is kept)
        region[..., 3:] = region[..., 3:] * (1 - a) + src[..., 3:]
        out[max(y, 0):y + h, x:x + w] = region

    def row(k, day, time, named=None):
        """the event drawn in row k with a new day and time (and, given `named`, a new name):
        (rgba, left, top, where its bar begins, how much taller it has grown)"""
        rgba, x0, y0 = load(lines[k])
        owner, spans = parts(rgba)
        ids = range(1, len(spans) + 1)
        narrow = [i for i in ids if spans[i - 1][1].stop - spans[i - 1][1].start <= 12 and spans[i - 1][0].stop - spans[i - 1][0].start >= 35]
        # the bar beside the event (the first upright stroke) and the mark between its day and time
        # (the last)
        bar = min(narrow, key=lambda i: spans[i - 1][1].start)
        mark = max(narrow, key=lambda i: spans[i - 1][1].start)
        bar_top = spans[bar - 1][0].start
        dated = [i for i in ids if spans[i - 1][0].start >= bar_top + 60 and i not in narrow]
        lo = min(spans[i - 1][0].start for i in dated)
        hi = max(spans[i - 1][0].stop for i in dated)
        left = min(spans[i - 1][1].start for i in dated)
        right = max(spans[i - 1][1].stop for i in dated)
        # the old figures' height, for the new ones' size, and their foot, for the new ones' line
        digits = [i for i in dated if spans[i - 1][1].start < left + 30]
        foot = spans[digits[0] - 1][0].stop
        tall = spans[digits[0] - 1][0].stop - spans[digits[0] - 1][0].start
        kept = np.where(np.isin(owner, dated)[..., None], 0, rgba)
        mark_img = np.where((owner == mark)[..., None], rgba, 0)
        kept = np.where((owner == mark)[..., None], 0, kept)
        # the new day and time, in the old ones' place, at their size
        C, _ = coverage([("1", "figures", 40)])
        t, b, _, _ = extent(C)
        size = 40 * tall / (b - t) * (FESTIVITIES_FIGURES if FESTIVITIES_AFTER else 1)
        out = np.zeros((kept.shape[0] + 120, kept.shape[1] + 200, 4), np.float32)
        out[:kept.shape[0], :kept.shape[1]] = kept
        grow = 0
        if named:
            grow = renamed(out, rgba, owner, spans, ids, narrow, dated, bar, bar_top, x0, *named)
            foot += grow
            mark_img = np.pad(mark_img, ((0, out.shape[0] - mark_img.shape[0]), (0, 0), (0, 0)))
            mark_img = np.roll(mark_img, grow, axis=0)
        spots = []
        time = ([(time + " ", "figures", size), (FESTIVITIES_AFTER, "figures-italic", size * FESTIVITIES_AFTER_SIZE)]
                if FESTIVITIES_AFTER else [(time, "figures", size)])
        end = FESTIVITIES_RIGHT - x0 if FESTIVITIES_AFTER else right
        for words, anchor in (([(day, "figures", size)], "left"), (time, "right")):
            C, base = coverage(words)
            t, b, l, r = extent(C)
            ink = paint.letter(C)
            x = left - l if anchor == "left" else end - r
            y = int(round(foot - base))
            spots.append((x + l, x + r))
            lay(out, ink, x, y)
        # the mark between them, halfway
        print(day, "ends", x0 + spots[0][1], "and", " ".join(t for t, _, _ in time).strip(), "starts", x0 + spots[1][0],
              "ending", x0 + spots[1][1])
        ms = spans[mark - 1][1]
        shift = int(round((spots[0][1] + spots[1][0]) / 2 - (ms.start + ms.stop) / 2))
        moved = np.roll(mark_img, shift, axis=1)
        lay(out, moved, 0, 0)
        return out, x0, y0, y0 + bar_top, grow

    def renamed(out, rgba, owner, spans, ids, narrow, dated, bar, bar_top, x0, named, was):
        """the event's name in `out` (its row as drawn) lettered anew as the lines `named`, in a
        script like the old one, `was`, and as tall at most (as wide as fits, short of
        FESTIVITIES_RIGHT), the first on its line, the rest under it; the bar beside it drawn out
        as much longer. Returns how much taller the row has grown."""
        name = [i for i in ids if i not in narrow and i not in dated and spans[i - 1][1].start > spans[bar - 1][1].stop]
        mine = np.isin(owner, name)
        ys, xs = np.nonzero(mine & (rgba[..., 3] > 150) & (rgba[..., :3].mean(-1) > 150))
        top, left, right = ys.min(), xs.min(), xs.max() + 1
        paint_name = Paint(np.where(mine[..., None], rgba, 0))
        C, base = coverage([(was, "script", 40)])
        t, b, l, r = extent(C)
        full = 40 * (right - left) / (r - l)
        line = top + (base - t) * full / 40
        widest = max(np.subtract(*extent(coverage(swashed(text, full))[0])[3:1:-1]) for text in named)
        size = full * min(FESTIVITIES_NAME_MOST, (FESTIVITIES_RIGHT - x0 - left) / widest)
        # the old name (and the bar) taken off
        sl = spans[bar - 1]
        stroke = np.where((owner == bar)[..., None], rgba, 0)[sl[0].start:sl[0].stop]
        h = rgba.shape[0]
        gone = np.pad(mine | (owner == bar), ((0, out.shape[0] - h), (0, out.shape[1] - rgba.shape[1])))
        out[gone] = 0
        first_line, below = line, None
        for text in named:
            C, base = coverage(swashed(text, size))
            t, b, l, r = extent(C)
            if below is not None:
                line = below + FESTIVITIES_NAME_GAP + (base - t)
            lay(out, paint_name.letter(C), left - l, line - base)
            below = line + max(0, b - base)
        grow = int(round(line - first_line))
        # the bar, drawn out by as much
        long = np.stack([np.asarray(Image.fromarray(stroke[..., c]).resize((stroke.shape[1], stroke.shape[0] + grow), Image.LANCZOS))
                         for c in range(4)], -1).astype(np.float32)
        long[..., 3] = np.clip(long[..., 3], 0, 255)
        lay(out, long, 0, sl[0].start)
        print(" / ".join(named), "size", round(size, 1), "(the others'", round(full, 1), "), the row", grow, "taller")
        return grow

    stack, icon_at = [], []
    for k in range(4):                                            # the ornament, the title, its ornament
        rgba, x, y = load(lines[k])
        stack.append((rgba, x, y, lines[k]))
    bar_new = FESTIVITIES_FIRST_BAR
    for j, (name, k, icon, day, time, *named) in enumerate(FESTIVITIES_EVENTS):
        rgba, x, y, bar, grow = row(k, day, time, *named)
        down = bar_new - bar
        stack.append((rgba, x, y + down, {}))
        icon_at.append((icon, name, len(stack) - 1, down + grow // 2))
        last = j == len(FESTIVITIES_EVENTS) - 1
        e = lines[11 if last else (5, 7, 9)[j]]                     # a divider, or at last the closing ornament
        rgba, x, y = load(e)
        stack.append((rgba, x, bar_new + grow + (FESTIVITIES_CLOSING if last else FESTIVITIES_DIVIDER), e))
        bar_new += FESTIVITIES_PITCH + grow

    for f in [f for f in os.listdir(ASSETS) if f.startswith("festivities-text-") or
              (f.startswith("festivities-icon-") and "shine" not in f)]:
        os.remove(os.path.join(ASSETS, f))
    out_lines, words = [], np.zeros((H, W, 4), np.float32)

    def put(rgba, x, y, name):
        ys, xs = np.nonzero(rgba[..., 3] > 2)
        rgba = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        x, y = int(x + xs.min()), int(y + ys.min())
        h, w = rgba.shape[:2]
        words[y:y + h, x:x + w] = np.dstack([over(words[y:y + h, x:x + w, :3], rgba),
                                              255 - (255 - words[y:y + h, x:x + w, 3]) * (255 - rgba[..., 3]) / 255])
        Image.fromarray(np.clip(rgba + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
            os.path.join(ASSETS, name), "WEBP", quality=94, method=6)
        print(name, x, y, w, h)
        return {"file": name, "x": round(x / W, 5), "y": round(y / H, 5), "w": round(w / W, 5), "h": round(h / H, 5)}

    for i, (rgba, x, y, e) in enumerate(stack):
        entry = put(rgba, x, y, f"festivities-text-{i + 1}.webp")
        if "flower" in e:
            entry["flower"] = e["flower"]
        out_lines.append(entry)
    out_icons = []
    for icon, name, at_row, down in icon_at:
        e = next(e for e in icons if e["file"] == icon)
        rgba, x, y = load(e)
        out_icons.append({**put(rgba, x, y + down, icon), "row": at_row, "name": name})
    json.dump({"lines": out_lines, "icons": out_icons}, open(os.path.join(ASSETS, "festivities-text.json"), "w"), indent=1)

    # and the picture with its wording (the page's blurred surround, and the art the opening
    # shows): the sky alone where the old wording was, the new wording put on
    was = np.zeros((H, W, 4), np.float32)
    for e in lines + icons:
        rgba, x, y = load(e)
        h, w = rgba.shape[:2]
        was[y:y + h, x:x + w] = np.dstack([over(was[y:y + h, x:x + w, :3], rgba),
                                            255 - (255 - was[y:y + h, x:x + w, 3]) * (255 - rgba[..., 3]) / 255])
    picture = np.asarray(first("festivities.webp").convert("RGB")).astype(np.float32)
    sky = np.asarray(Image.open(os.path.join(ASSETS, "festivities-backdrop.webp")).convert("RGB")).astype(np.float32)
    gone = ndi.binary_dilation(was[..., 3] > 4, iterations=3)
    gone = np.clip(ndi.gaussian_filter(gone.astype(np.float32), 1.5) * 1.5, 0, 1)[..., None]
    bare = picture * (1 - gone) + sky * gone
    saved(np.clip(over(bare, words), 0, 255), "festivities.webp", 90)


# ---------------------------------------------------------------------------------------------
# The ceremony page: its day, its date and its time, each in the place of the old one (centred on
# it, as tall and as widely spaced), within the frames round them, which stay as they are; the
# day, being longer, set a little closer if it must, to keep clear of its frame.

# (the piece it is in, the box the old word spans (left, top, right, bottom: pixels of the
# picture), the new word, how wide it may be at most)
CEREMONY_WORDS = (
    (7, (258, 758, 436, 797), "THURSDAY", 206),
    (8, (516, 696, 612, 772), "11", None),
    (8, (518, 774, 612, 810), "FEB", None),
    (9, (690, 758, 856, 797), "9:18 AM", None),
)


def ceremony():
    lines = first("ceremony-text.json")["lines"]
    pieces = {}
    for k in sorted({w[0] for w in CEREMONY_WORDS}):
        e = lines[k]
        pieces[k] = [np.asarray(first(e["file"]).convert("RGB")).astype(np.float32), round(e["x"] * W), round(e["y"] * H), e]
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    for k, (l, t, r, b), word, widest in CEREMONY_WORDS:
        light, x0, y0, _ = pieces[k]
        lum = light.mean(-1)
        lab, n = ndi.label(ndi.binary_dilation(lum > 110, iterations=2))
        _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
        owner = lab[iy, ix]
        spans = ndi.find_objects(lab)
        mine = [i + 1 for i, sl in enumerate(spans)
                if sl[1].start + x0 >= l and sl[1].stop + x0 <= r and sl[0].start + y0 >= t and sl[0].stop + y0 <= b]
        old = np.isin(owner, mine)
        gold = Light(light * old[..., None])
        ys, xs = np.nonzero((lum > 110) & old)
        top, bottom, left, right = ys.min() + y0, ys.max() + 1 + y0, xs.min() + x0, xs.max() + 1 + x0
        # the old word's height and spacing, from the old word set the same way
        was = {7: "SUNDAY", 8: "16" if word == "11" else "MAY", 9: "3:00 PM"}[k]
        C, _ = coverage([(was, "figures", 40)])
        ct, cb, cl, cr = extent(C)
        size = 40 * (bottom - top) / (cb - ct)
        C, _ = coverage([(was, "figures", size)])
        plain_w = extent(C)[3] - extent(C)[2]
        tracking = (right - left - plain_w) / max(len(was) - 1, 1)
        C, base = coverage([(word, "figures", size)], tracking=tracking)
        if widest and extent(C)[3] - extent(C)[2] > widest:
            # (a little smaller first, as spaced as the old; then closer, if it must be)
            size *= max(widest / (extent(C)[3] - extent(C)[2]), 0.9)
            C, base = coverage([(word, "figures", size)], tracking=tracking * size / (40 * (bottom - top) / (cb - ct)))
            if extent(C)[3] - extent(C)[2] > widest:
                C0, _ = coverage([(word, "figures", size)])
                tracking = max((widest - (extent(C0)[3] - extent(C0)[2])) / (len(word) - 1), 0)
                C, base = coverage([(word, "figures", size)], tracking=tracking)
        ink = gold.letter(C)
        ct, cb, cl, cr = extent(C)
        # in the old word's place: centred on it, on its line
        x = int(round((left + right) / 2 - (cl + cr) / 2)) - x0
        y = int(round(bottom - cb)) - y0
        kept = light * (~old)[..., None]
        h, w = ink.shape[:2]
        canvas = np.zeros((max(kept.shape[0], y + h) - min(0, y), max(kept.shape[1], x + w) - min(0, x), 3), np.float32)
        ox, oy = -min(0, x), -min(0, y)
        canvas[oy:oy + kept.shape[0], ox:ox + kept.shape[1]] = kept
        canvas[oy + y:oy + y + h, ox + x:ox + x + w] = screen(canvas[oy + y:oy + y + h, ox + x:ox + x + w], ink)
        pieces[k][0], pieces[k][1], pieces[k][2] = canvas, x0 - ox, y0 - oy
        print(word, "size", round(size, 1), "spacing", round(tracking, 1), "at", x + x0 + cl, "to", x + x0 + cr)

    layout = json.load(open(os.path.join(ASSETS, "ceremony-text.json")))
    picture = np.asarray(first("ceremony.webp").convert("RGB")).astype(np.float32)
    backdrop = np.asarray(Image.open(os.path.join(ASSETS, "ceremony-backdrop.webp")).convert("RGB")).astype(np.float32)
    was, now = np.zeros_like(picture), np.zeros_like(picture)
    for k, (light, x, y, e) in pieces.items():
        old = np.asarray(first(e["file"]).convert("RGB")).astype(np.float32)
        ox, oy = round(e["x"] * W), round(e["y"] * H)
        was[oy:oy + old.shape[0], ox:ox + old.shape[1]] = screen(was[oy:oy + old.shape[0], ox:ox + old.shape[1]], old)
        ys, xs = np.nonzero(light.max(-1) > 1)
        light = light[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        x, y = x + xs.min(), y + ys.min()
        h, w = light.shape[:2]
        now[y:y + h, x:x + w] = screen(now[y:y + h, x:x + w], light)
        saved(light, e["file"])
        layout["lines"][k] = {**layout["lines"][k], "x": round(x / W, 5), "y": round(y / H, 5), "w": round(w / W, 5), "h": round(h / H, 5)}
        print(e["file"], x, y, w, h)
    json.dump(layout, open(os.path.join(ASSETS, "ceremony-text.json"), "w"), indent=1)
    # and the picture with its wording (the page's blurred surround, and the art the opening
    # shows): the backdrop where the old day, date and time were, the new ones added
    gone = np.clip(ndi.gaussian_filter(ndi.binary_dilation(was.max(-1) > 2, iterations=3).astype(np.float32), 1.5) * 1.5, 0, 1)
    bare = picture * (1 - gone[..., None]) + backdrop * gone[..., None]
    # (the rest of the wording there, kept, added back over the backdrop)
    others = np.zeros_like(picture)
    for e in lines:
        if any(e["file"] == p[3]["file"] for p in pieces.values()):
            continue
        img = np.asarray(first(e["file"]).convert("RGB")).astype(np.float32)
        ox, oy = round(e["x"] * W), round(e["y"] * H)
        others[oy:oy + img.shape[0], ox:ox + img.shape[1]] = screen(others[oy:oy + img.shape[0], ox:ox + img.shape[1]], img)
    bare = picture * (1 - gone[..., None]) + screen(backdrop, others) * gone[..., None]
    saved(screen(bare, now), "ceremony.webp", 90)


# ---------------------------------------------------------------------------------------------
# The venue page: the venue's name (one line now, in capitals) and its city, the pin above them,
# all between the venue's emblem and the ornament beneath, which stays where it was; and beneath
# that, in place of the plaque with its sample code, the QR code to the venue's place on the map,
# larger, on the sky itself (in the gold of the old code), with "Scan for Location" under it.

VENUE_NAME = "THE BLISS AT AUBREY"
VENUE_CITY = "Aubrey, Texas, USA"
# where the code leads (as the one the couple were given: the same link, set with fewer, larger
# squares, so it can be read off a phone's screen)
VENUE_LINK = ("https://www.google.com/maps/search/?api=1&query="
              "The+Bliss+at+Aubrey%2C+4381+US-377%2C+Aubrey%2C+TX+76227")
VENUE_CODE_LEVEL = "L"            # how much of it may be lost and still read (L: 7%; drawn, not printed)
VENUE_NAME_CAP = 0.9              # the capitals this much as tall as the old name's (all capitals
                                  # stand larger than capitals and small letters)
VENUE_NAME_SPACING = 0.08         # and spaced by this much of their height
VENUE_NAME_TO_CITY = 62           # from the name's baseline to the city's (pixels)
VENUE_MIDDLE = 562.5              # the middle of the wording (pixels across)
VENUE_OLD_CODE = (122, 51, 273, 189)  # the old code's box in its plaque (its own pixels: left, top,
                                       # right, bottom), for the gold of its squares
VENUE_OLD_CAPTION = (80, 190, 325, 240)  # and its caption's
VENUE_CODE_SIDE = 172             # the code's side (pixels; the old one's was 140)
VENUE_CAPTION = "Scan for Location"
VENUE_CODE_BELOW = 30            # from the ornament above to the top of the code (pixels)
VENUE_CAPTION_GAP = 18            # from the foot of the code to the top of the caption's capitals
VENUE_SHADOW = 45                 # how far round the plaque its shadow reached on the sky (pixels)
VENUE_LINK_PAD = 14               # the tap area round the code and its caption (pixels)

QR_SWIFT = """
import CoreImage
let f = CIFilter(name: "CIQRCodeGenerator")!
f.setValue(CommandLine.arguments[1].data(using: .utf8), forKey: "inputMessage")
f.setValue(CommandLine.arguments[2], forKey: "inputCorrectionLevel")
let img = f.outputImage!
let n = Int(img.extent.width)
var px = [UInt8](repeating: 0, count: n * n * 4)
CIContext().render(img, toBitmap: &px, rowBytes: n * 4, bounds: img.extent, format: .RGBA8, colorSpace: nil)
for y in 0..<n { print(String((0..<n).map { px[(y * n + $0) * 4] < 128 ? "1" : "0" })) }
"""


def qr(text, level):
    """the QR code for `text`, square by square (True where dark), made by macOS's own maker"""
    rows = subprocess.run(["swift", "-", text, level], input=QR_SWIFT, capture_output=True, text=True,
                          check=True).stdout.split()
    code = np.array([[c == "1" for c in row] for row in rows])
    ys, xs = np.nonzero(code)
    return code[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def smooth(values, weight, sigma):
    """`values` (H x W x C) known where `weight` is, spread smoothly over the rest"""
    w = ndi.gaussian_filter(weight.astype(np.float32), sigma)
    return np.stack([ndi.gaussian_filter(values[..., c] * weight, sigma) for c in range(values.shape[-1])], -1) \
        / np.maximum(w, 1e-6)[..., None], w


def membrane(img, hole, known):
    """`img` filled in over `hole` as smoothly as can be (each pixel there the mean of its four
    neighbours): held to `img` where the hole's edge meets `known` pixels, free along the rest"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    ys, xs = np.nonzero(hole)
    index = -np.ones(hole.shape, np.int64)
    index[ys, xs] = np.arange(len(ys))
    rows, cols, vals = [], [], []
    rhs = np.zeros((len(ys), img.shape[-1]), np.float64)
    degree = np.zeros(len(ys))
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        ny, nx = ys + dy, xs + dx
        inside = (ny >= 0) & (ny < hole.shape[0]) & (nx >= 0) & (nx < hole.shape[1])
        ny, nx = np.clip(ny, 0, hole.shape[0] - 1), np.clip(nx, 0, hole.shape[1] - 1)
        unknown = inside & hole[ny, nx]
        fixed = inside & ~hole[ny, nx] & known[ny, nx]
        rows.append(np.flatnonzero(unknown)); cols.append(index[ny, nx][unknown]); vals.append(-np.ones(unknown.sum()))
        rhs[fixed] += img[ny[fixed], nx[fixed]]
        degree += unknown | fixed
    n = len(ys)
    rows.append(np.arange(n)); cols.append(np.arange(n)); vals.append(np.maximum(degree, 1))
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    out = img.astype(np.float32).copy()
    for c in range(img.shape[-1]):
        out[ys, xs, c] = spsolve(A, rhs[:, c])
    return out


def venue():
    layout = first("venue-text.json")
    lines = layout["lines"]

    def piece(k):
        e = lines[k]
        return np.asarray(first(e["file"]).convert("RGB")).astype(np.float32), round(e["x"] * W), round(e["y"] * H)

    def caps(light, y0, cut=125):
        """the rows of the first capital of a line of the picture's light: its top and baseline"""
        ink = light.mean(-1) > cut
        cols = np.flatnonzero(ink.any(0))
        ys = np.flatnonzero(ink[:, cols[0]:cols[0] + 12].any(1))
        return y0 + ys.min(), y0 + ys.max() + 1

    pin, pin_x, pin_y = piece(4)
    name1, _, n1y = piece(5)
    name2, _, n2y = piece(6)
    city, city_x, cty = piece(7)
    ornament, orn_x, orn_y = piece(8)
    name_top, name_base = caps(name1, n1y)
    _, name2_base = caps(name2, n2y)
    city_top, city_base = caps(city, cty)
    pin_ink = np.flatnonzero((pin.mean(-1) > 110).any(1))
    pin_top = pin_y + pin_ink.min()

    def size_for(kind, letter, height):
        C, _ = coverage([(letter, kind, 100)])
        t, b, _, _ = extent(C)
        return 100 * height / (b - t)

    # the name: in spaced capitals, a little shorter than the old name's
    cap = (name_base - name_top) * VENUE_NAME_CAP
    size = size_for("name", "T", cap)
    C_name, base_name = coverage([(VENUE_NAME, "name", size)], tracking=VENUE_NAME_SPACING * cap)
    # the city: as tall as the old city, and as spaced (the old city's width against its own words
    # set plain)
    size_c = size_for("place", "B", city_base - city_top)
    C, _ = coverage([("Bangalore, Karnataka", "place", size_c)])
    ink = np.flatnonzero((city.mean(-1) > 125).any(0))
    track_c = ((ink.max() + 1 - ink.min()) - (extent(C)[3] - extent(C)[2])) / (len("Bangalore, Karnataka") - 1)
    C_city, base_city = coverage([(VENUE_CITY, "place", size_c)], tracking=track_c)

    # down the page: the pin, the name, the city, centred where the pin, the two lines of the name
    # and the city were (the pin as near the name as it was)
    was_span = city_base - pin_top
    now_span = (name_base - pin_top) + VENUE_NAME_TO_CITY
    shift = (was_span - now_span) / 2
    pin_now = pin_y + shift
    base_now = name_base + shift
    city_now = base_now + VENUE_NAME_TO_CITY

    def placed(C, base, light, baseline):
        t, b, l, r = extent(C)
        return light.letter(C), VENUE_MIDDLE - (l + r) / 2, baseline - base

    # the code and its caption, where the plaque was (a little under the ornament above, clear of
    # the wisteria below), on the sky: the caption as tall and as spaced as it was on the plaque,
    # in the city's gold
    e = layout["plaque"]
    plaque = np.asarray(first(e["file"]).convert("RGBA")).astype(np.float32)
    rgb, alpha = plaque[..., :3], plaque[..., 3]
    lum = rgb.mean(-1)
    px, py = round(e["x"] * W), round(e["y"] * H)
    l, t, r, b = VENUE_OLD_CAPTION
    words = lum[t:b, l:r] > 150
    ys, xs = np.nonzero(words)
    first_letter = np.flatnonzero(words[:, xs.min():xs.min() + 12].any(1))
    size_k = size_for("place", "S", first_letter.max() + 1 - first_letter.min())
    C, _ = coverage([(VENUE_CAPTION, "place", size_k)])
    track_k = ((xs.max() + 1 - xs.min()) - (extent(C)[3] - extent(C)[2])) / (len(VENUE_CAPTION) - 1)
    C_cap, base_cap = coverage([(VENUE_CAPTION, "place", size_k)], tracking=track_k)
    cap_k = base_cap - extent(C_cap)[0]
    side = VENUE_CODE_SIDE
    code_top = orn_y + np.flatnonzero((ornament.mean(-1) > 100).any(1)).max() + 1 + VENUE_CODE_BELOW
    code_left = VENUE_MIDDLE - side / 2

    pieces = [
        (eased(pin), pin_x, pin_now),
        placed(C_name, base_name, Light(name1), base_now),
        placed(C_city, base_city, Light(city), city_now),
        (eased(ornament, bottom=False), orn_x, orn_y),
        placed(C_cap, base_cap, Light(city), code_top + side + VENUE_CAPTION_GAP + cap_k),
    ]
    for f in [f for f in os.listdir(ASSETS) if f.startswith("venue-text-")]:
        if int(f[len("venue-text-"):-len(".webp")]) >= 5:
            os.remove(os.path.join(ASSETS, f))
    now = np.zeros((H, W, 3), np.float32)
    out_lines = lines[:4]
    for k, (light, x, y) in enumerate(pieces):
        ys, xs = np.nonzero(light.max(-1) > 1)
        light = light[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        x, y = int(round(x)) + xs.min(), int(round(y)) + ys.min()
        h, w = light.shape[:2]
        now[y:y + h, x:x + w] = screen(now[y:y + h, x:x + w], light)
        fn = saved(light, f"venue-text-{k + 5}.webp")
        out_lines.append({"file": fn, "x": round(x / W, 5), "y": round(y / H, 5), "w": round(w / W, 5), "h": round(h / H, 5)})
        print(fn, x, y, w, h)
    caption = out_lines[-1]

    # the code, its squares in the gold of the old code's (its light and dark patches too, drawn
    # out to the new size), laid on a grid finer by ss at its fractional place, then brought down
    l, t, r, b = VENUE_OLD_CODE
    old = np.zeros(lum.shape, bool)
    old[t:b, l:r] = True
    gold = old & (lum > 185)
    near, w_near = smooth(rgb, gold, 2.5)
    far, _ = smooth(rgb, gold, 14)
    sure = np.clip(w_near / 0.15, 0, 1)[..., None]
    foil = (near * sure + far * (1 - sure))[t:b, l:r]
    code = qr(VENUE_LINK, VENUE_CODE_LEVEL)
    n = code.shape[0]
    ss = 8
    x0, y0 = int(np.floor(code_left)) - 2, int(np.floor(code_top)) - 2
    box = int(np.ceil(side)) + 5
    fine = np.zeros((box * ss, box * ss), np.float32)
    hi = np.asarray(Image.fromarray(code.astype(np.uint8) * 255).resize((round(side * ss),) * 2, Image.NEAREST),
                    np.float32) / 255
    ox, oy = round((code_left - x0) * ss), round((code_top - y0) * ss)
    fine[oy:oy + hi.shape[0], ox:ox + hi.shape[1]] = hi
    cov = fine.reshape(box, ss, box, ss).mean((1, 3))
    foil = np.stack([np.asarray(Image.fromarray(foil[..., c]).resize((box, box), Image.BILINEAR)) for c in range(3)], -1)
    for f in [f for f in os.listdir(ASSETS) if f.startswith("venue-plaque")]:
        os.remove(os.path.join(ASSETS, f))
    fn = saved(np.dstack([foil, cov * 255]), "venue-code.webp")
    print(fn, x0, y0, "a code of", n, "squares,", round(side / n, 2), "pixels each")
    # and its glint (white, the squares' shape in the alpha) with its soft halo, for the light that
    # sweeps across it every few seconds
    shine = np.full((box, box, 4), 255, np.float32)
    shine[..., 3] = np.clip(ndi.gaussian_filter(cov, 0.6), 0, 1) * 255
    saved(shine, "venue-code-shine.webp", 90)
    shine[..., 3] = np.clip(ndi.gaussian_filter(cov, 5) * 1.7, 0, 1) * 255
    saved(shine, "venue-code-shine-glow.webp", 85)

    def frac(x, y, w, h):
        return {"x": round(x / W, 5), "y": round(y / H, 5), "w": round(w / W, 5), "h": round(h / H, 5)}

    del layout["plaque"]
    layout["code"] = {"file": fn, **frac(x0, y0, box, box)}
    # where a tap opens the map: round the code and its caption
    cx0, cy0 = caption["x"] * W, caption["y"] * H
    cx1, cy1 = cx0 + caption["w"] * W, cy0 + caption["h"] * H
    pad = VENUE_LINK_PAD
    lx0, ly0 = min(code_left, cx0) - pad, code_top - pad
    layout["link"] = frac(lx0, ly0, max(code_left + side, cx1) + pad - lx0, cy1 + pad - ly0)
    layout["lines"] = out_lines
    json.dump(layout, open(os.path.join(ASSETS, "venue-text.json"), "w"), indent=1)

    # the sky where the plaque was, and its shadow round it (the backdrop held a darker halo there,
    # which would show the plaque's shape now it is gone): filled in as smoothly as a membrane
    # stretched from the open sky round it (where the garden, the pavilion or the arch are drawn
    # over the sky, nothing is taken from it), with the sky's own fine grain
    backdrop = np.asarray(first("venue-backdrop.webp").convert("RGB")).astype(np.float32)
    where = np.zeros((H, W), bool)
    where[py:py + alpha.shape[0], px:px + alpha.shape[1]] = alpha > 8
    where = ndi.binary_dilation(where, iterations=VENUE_SHADOW)
    over = np.zeros((H, W), np.float32)
    for e_ in json.load(open(os.path.join(ASSETS, "venue-layers.json")))["layers"]:
        img = np.asarray(Image.open(os.path.join(ASSETS, e_["file"])).convert("RGBA"))[..., 3] / 255
        x, y = round(e_["x"] * W), round(e_["y"] * H)
        hh, ww = min(img.shape[0], H - y), min(img.shape[1], W - x)
        over[y:y + hh, x:x + ww] = np.maximum(over[y:y + hh, x:x + ww], img[:hh, :ww])
    backdrop = membrane(backdrop, where, (over < 0.05) & ~where)
    ring = ndi.binary_dilation(where, iterations=30) & ~where & (over < 0.05)
    grain = backdrop - np.stack([ndi.gaussian_filter(backdrop[..., c], 2) for c in range(3)], -1)
    rng = np.random.default_rng(7)
    noise = np.stack([ndi.gaussian_filter(rng.standard_normal((H, W)), 0.7) for _ in range(3)], -1)
    noise *= grain[ring].std(0) / noise[ring].std(0)
    backdrop = backdrop + noise * where[..., None]
    saved(backdrop, "venue-backdrop.webp", 92)

    # and the picture with its wording (the page's blurred surround, and the art the opening
    # shows; smaller than the page): where the pin, the name, the city, the ornament and the plaque
    # were, the sky with the new wording added and the code laid on
    picture = first("venue.webp").convert("RGB")
    small = picture.size
    pic = np.asarray(picture.resize((W, H), Image.LANCZOS)).astype(np.float32)
    was = np.zeros_like(pic)
    for e_ in lines[4:]:
        img = np.asarray(first(e_["file"]).convert("RGB")).astype(np.float32)
        x, y = round(e_["x"] * W), round(e_["y"] * H)
        was[y:y + img.shape[0], x:x + img.shape[1]] = screen(was[y:y + img.shape[0], x:x + img.shape[1]], img)
    others = np.zeros_like(pic)
    for e_ in lines[:4]:
        img = np.asarray(first(e_["file"]).convert("RGB")).astype(np.float32)
        x, y = round(e_["x"] * W), round(e_["y"] * H)
        others[y:y + img.shape[0], x:x + img.shape[1]] = screen(others[y:y + img.shape[0], x:x + img.shape[1]], img)
    gone = np.clip(ndi.gaussian_filter(ndi.binary_dilation((was.max(-1) > 2) | (now.max(-1) > 2) | where, iterations=3)
                                       .astype(np.float32), 1.5) * 1.5, 0, 1)
    full = pic * (1 - gone[..., None]) + screen(screen(backdrop, others), now) * gone[..., None]
    a = cov[..., None]
    full[y0:y0 + box, x0:x0 + box] = full[y0:y0 + box, x0:x0 + box] * (1 - a) + foil * a
    full_small = np.asarray(Image.fromarray(np.clip(full + 0.5, 0, 255).astype(np.uint8)).resize(small, Image.LANCZOS)).astype(np.float32)
    mask = np.asarray(Image.fromarray((gone * 255).astype(np.uint8)).resize(small, Image.BILINEAR)).astype(np.float32)[..., None] / 255
    kept = np.asarray(picture).astype(np.float32)
    saved(kept * (1 - mask) + full_small * mask, "venue.webp", 90)


if __name__ == "__main__":
    pages = {"invitation": invitation, "families": families, "festivities": festivities, "ceremony": ceremony, "venue": venue}
    if len(sys.argv) != 2 or sys.argv[1] not in pages:
        sys.exit(__doc__)
    pages[sys.argv[1]]()
