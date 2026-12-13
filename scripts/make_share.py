"""The picture a shared link to the card shows (WhatsApp, Messages and the like): the invitation's
wording, the heading over the couple's names between its two lotus ornaments, on its own sky, in
the wide shape link previews take (1200 x 630), widened by the same picture softened behind it.
And the icon a browser tab shows: the lotus at the heart of the heading's ornament, on its sky.

    python3 scripts/make_share.py      writes public/share.jpg and public/favicon.ico

Run it again after the invitation's wording changes (scripts/make_wording.py invitation)."""

import os
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PICTURE = os.path.join(ROOT, "src", "assets", "invitation.webp")
OUT = os.path.join(ROOT, "public", "share.jpg")
SIZE = (1200, 630)
WORDING = (285, 995)      # the rows of the invitation (1125 x 2000) its wording spans, ornaments and all
FEATHER = 90              # the wording's picture fades into the softened one over this much at its sides
SOFT = 22                 # how soft the picture behind it is (pixels)
ICON = os.path.join(ROOT, "public", "favicon.ico")
LOTUS = (520, 318, 616, 414)   # the lotus over the heading, with a little of its sky round it
ICON_SIZES = (16, 32, 48)
ICON_CONTRAST = 1.2       # a touch more, so its gold lines still read at a tab's size


def main():
    art = Image.open(PICTURE).convert("RGB")
    W, H = SIZE
    top, bottom = WORDING
    # behind: the picture as wide as the preview, softened, round the wording's middle
    k = W / art.width
    back = art.resize((W, round(art.height * k)), Image.LANCZOS)
    middle = round((top + bottom) / 2 * k)
    back = back.crop((0, middle - H // 2, W, middle - H // 2 + H)).filter(ImageFilter.GaussianBlur(SOFT))
    # in front: the wording as tall as the preview, its sides fading into the picture behind
    k = H / (bottom - top)
    front = art.crop((0, top, art.width, bottom)).resize((round(art.width * k), H), Image.LANCZOS)
    x = (W - front.width) // 2
    fade = np.clip(np.minimum(np.arange(front.width), np.arange(front.width)[::-1]) / FEATHER, 0, 1)
    fade = fade * fade * (3 - 2 * fade)
    mask = Image.fromarray((np.tile(fade, (H, 1)) * 255).astype(np.uint8))
    back.paste(front, (x, 0), mask)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    back.save(OUT, "JPEG", quality=86, optimize=True, progressive=True)
    print(os.path.relpath(OUT, ROOT), back.size, os.path.getsize(OUT), "bytes")
    # the tab's icon
    lotus = ImageEnhance.Contrast(art.crop(LOTUS)).enhance(ICON_CONTRAST)
    lotus.save(ICON, sizes=[(s, s) for s in ICON_SIZES])
    print(os.path.relpath(ICON, ROOT), ICON_SIZES, os.path.getsize(ICON), "bytes")


if __name__ == "__main__":
    main()
