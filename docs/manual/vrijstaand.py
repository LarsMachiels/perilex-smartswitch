"""Verwijdert de (bruin-kartonnen) achtergrond van de productfoto's.

Gebruik:  python vrijstaand.py
Invoer:   source/fotos/*.jpg  (telefoonfoto's, EXIF-rotatie wordt toegepast)
Uitvoer:  source/shots/foto_<naam>.png  (wit/doorzichtige achtergrond, bijgesneden)

Benodigd: pip install "rembg[cpu]" (downloadt bij de eerste keer het BiRefNet-model, ca. 220 MB).

Werkwijze hele foto's: het AI-model BiRefNet (via rembg) maakt het masker; daarna blijft alleen het grootste
deel over en worden gaten gevuld.
Werkwijze detailfoto's: de switch is blauwig wit (meer blauw dan rood), bruin karton is roodachtig.
Pixels met een blauwe tint of die heel licht zijn, horen bij de switch. Daarna wordt het grootste samenhangende deel bewaard,
gaten opgevuld en de rand iets verzacht. Werkt het beste op een egaal gekleurde ondergrond.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "source", "fotos")
DST = os.path.join(HERE, "source", "shots")

# naam in de handleiding -> (bronbestand, bijsnijden als fractie (l, t, r, b) na rotatie of None)
# hele productfoto's: vrijstaand met het AI-model BiRefNet (rembg). Velden: bestand, bijsnijden,
# draaien (graden linksom) en gebieden die weg moeten (fracties l, t, r, b na draaien).
FOTOS = {
    "voorkant": ("20261213_115448.jpg", None, 0, []),
    # liggend gefotografeerd: 90 graden linksom zodat de kabel met stekker bovenaan zit
    "overzicht": ("20261213_115514.jpg", None, 90, [(0.0, 0.875, 1.0, 1.0)]),   # los zwart snoer onderaan
    "schuin": ("20261213_115548.jpg", None, 0, []),
}
AI_MODEL = "birefnet-general-lite"
# detailfoto's: eerst bijsnijden (en draaien), dan vrijstaand maken. Het karton ligt hier in de schaduw;
# de grijze zijwand heeft dan nog steeds meer blauw dan het karton, dus een lagere tintgrens volstaat.
# Laatste veld: tintgrens, of een veelhoek (fracties van de bijgesneden foto) voor de behuizing als de
# schaduwkant te veel op karton lijkt; de witte delen (kabel, wartel, lip) komen dan uit het kleurmasker.
DETAILS = {
    # bovenkant, voorkant naar de lezer
    "zijkant": ("20261213_115526.jpg", (0.0, 0.10, 0.80, 0.64), 180,
                [(112, 63), (600, 66), (600, 405), (52, 405), (47, 318), (103, 75)], (600, 405),
                [(0, 200), (60, 250), (47, 318), (51, 405), (0, 405)]),   # karton links van de voorkant
    "lippen": ("20261213_115536.jpg", (0.0, 0.04, 0.82, 0.90), 0, -8),
}
WORK = 1000          # rekenformaat (px); het masker wordt daarna naar het volle formaat geschaald
OUT_MAX = 1400       # langste zijde van het resultaat


def largest_component(mask):
    """Grootste samenhangende gebied (4-buren) van een bool-masker, zonder scipy."""
    h, w = mask.shape
    labels = np.zeros((h, w), np.int32)
    best, best_size, cur = 0, 0, 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if labels[y0, x0]:
            continue
        cur += 1
        stack = [(y0, x0)]
        labels[y0, x0] = cur
        size = 0
        while stack:
            y, x = stack.pop()
            size += 1
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not labels[ny, nx]:
                    labels[ny, nx] = cur
                    stack.append((ny, nx))
        if size > best_size:
            best, best_size = cur, size
    return labels == best


def fill_holes(mask):
    """Vult gaten: alles wat niet via de achtergrond met de rand verbonden is, wordt voorgrond."""
    inv = ~mask
    h, w = mask.shape
    seen = np.zeros_like(mask)
    stack = [(y, x) for x in range(w) for y in (0, h - 1) if inv[y, x]]
    stack += [(y, x) for y in range(h) for x in (0, w - 1) if inv[y, x]]
    for y, x in stack:
        seen[y, x] = True
    while stack:
        y, x = stack.pop()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and inv[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                stack.append((ny, nx))
    return ~seen


def make_mask(img, tint=4, bright=0.80, poly=None, erode=0):
    small = img.copy()
    small.thumbnail((WORK, WORK))
    rgb = np.asarray(small).astype(np.float32)
    val = rgb.max(axis=2) / 255.0
    # de switch is blauwig wit (B > R), bruin karton is roodachtig (R > B)
    fg = ((rgb[..., 2] - rgb[..., 0]) > tint) | (val > bright)
    m = Image.fromarray((fg * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))      # ruis weg
    fg = np.asarray(m) > 127
    if poly:
        from PIL import ImageDraw
        pm = Image.new("L", small.size, 0)
        pts, (pw, ph), excl = poly
        sc = lambda q: [(x / pw * small.width, y / ph * small.height) for x, y in q]
        ImageDraw.Draw(pm).polygon(sc(pts), fill=255)
        fg = fg | (np.asarray(pm) > 127)
        if excl:
            em = Image.new("L", small.size, 0)
            ImageDraw.Draw(em).polygon(sc(excl), fill=255)
            fg = fg & ~(np.asarray(em) > 127) | (np.asarray(pm) > 127)
    fg = largest_component(fg)
    fg = fill_holes(fg)
    m = Image.fromarray((fg * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    m = m.resize(img.size, Image.LANCZOS)
    if erode:   # donker karton geeft anders een donkere rand om de switch
        m = m.filter(ImageFilter.MinFilter(erode))
    m = m.filter(ImageFilter.GaussianBlur(2))
    return m


def cut_out(name, fn, crop, rot=0, tint=4, poly=None, erode=0):
    img = ImageOps.exif_transpose(Image.open(os.path.join(SRC, fn))).convert("RGB")
    if crop:
        w, h = img.size
        img = img.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    if rot:
        img = img.rotate(rot)
    mask = make_mask(img, tint, poly=poly, erode=erode)
    rgba = img.copy()
    rgba.putalpha(mask)
    bbox = mask.point(lambda v: 255 if v > 20 else 0).getbbox()
    pad = 30
    bbox = (max(bbox[0] - pad, 0), max(bbox[1] - pad, 0), min(bbox[2] + pad, img.width),
            min(bbox[3] + pad, img.height))
    rgba = rgba.crop(bbox)
    rgba.thumbnail((OUT_MAX, OUT_MAX), Image.LANCZOS)
    out = os.path.join(DST, f"foto_{name}.png")
    rgba.save(out, optimize=True)
    print(f"{out}  {rgba.size}")


_session = None


def ai_mask(img, excl):
    """Masker met rembg/BiRefNet, opgeschoond: alleen het grootste deel, gaten (zoals leds) gevuld."""
    global _session
    from rembg import new_session, remove
    if _session is None:
        _session = new_session(AI_MODEL)
    work = img.copy()
    work.thumbnail((1600, 1600))
    alpha = remove(work, session=_session, only_mask=True).convert("L")
    if excl:
        from PIL import ImageDraw
        dr = ImageDraw.Draw(alpha)
        for l, t, r, b in excl:
            dr.rectangle((l * alpha.width, t * alpha.height, r * alpha.width, b * alpha.height), fill=0)
    small = alpha.copy()
    small.thumbnail((WORK, WORK))
    core = fill_holes(largest_component(np.asarray(small) > 128))
    core = Image.fromarray((core * 255).astype(np.uint8)).resize(alpha.size, Image.NEAREST)
    keep = np.asarray(core.filter(ImageFilter.MaxFilter(9))) > 127        # zachte rand rond het deel houden
    inner = np.asarray(core.filter(ImageFilter.MinFilter(9))) > 127       # binnenin altijd dekkend
    a = np.asarray(alpha).astype(np.uint8) * keep
    a = np.where(inner, 255, a).astype(np.uint8)
    return Image.fromarray(a).resize(img.size, Image.LANCZOS)


def ai_cut_out(name, fn, crop, rot, excl):
    img = ImageOps.exif_transpose(Image.open(os.path.join(SRC, fn))).convert("RGB")
    if crop:
        w, h = img.size
        img = img.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    if rot:
        img = img.rotate(rot, expand=True)
    mask = ai_mask(img, excl)
    rgba = img.copy()
    rgba.putalpha(mask)
    bbox = mask.point(lambda v: 255 if v > 20 else 0).getbbox()
    pad = 30
    bbox = (max(bbox[0] - pad, 0), max(bbox[1] - pad, 0), min(bbox[2] + pad, img.width),
            min(bbox[3] + pad, img.height))
    rgba = rgba.crop(bbox)
    rgba.thumbnail((OUT_MAX, OUT_MAX), Image.LANCZOS)
    out = os.path.join(DST, f"foto_{name}.png")
    rgba.save(out, optimize=True)
    print(f"{out}  {rgba.size}")


if __name__ == "__main__":
    wanted = sys.argv[1:] or list(FOTOS) + list(DETAILS)
    for n in wanted:
        if n in FOTOS:
            ai_cut_out(n, *FOTOS[n])
        else:
            fn, crop, rot, *rest = DETAILS[n]
            if isinstance(rest[0], list):
                cut_out(n, fn, crop, rot, poly=(rest[0], rest[1], rest[2] if len(rest) > 2 else None), erode=9)
            else:
                cut_out(n, fn, crop, rot, tint=rest[0], erode=9)
