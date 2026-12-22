"""Recolour the organization images to the brand kit palette and reset their text in the kit's fonts.

Usage:
    git archive bc3246be2e97c76e2355ce691f1e6e79b5eacb27 assets | tar -x -C SOURCE_DIRECTORY
    python assets/recolour_assets.py SOURCE_DIRECTORY/assets KIT_DIRECTORY

SOURCE_DIRECTORY/assets holds the images as they were before this step (the October 2026
generations, post-processed by build_assets.py). KIT_DIRECTORY is a checkout of
Pick-Your-AI/pick-your-ai-brand-kit at the tag named in KIT_TAG. Requires Pillow (12 or later,
with FreeType WOFF2 support), NumPy and fontTools. Nothing here calls an image model: every step
is a deterministic pixel operation, recorded in PROMPTS.md.

What it does:
- Illustrations (heroes, repository cards, tier icons): every pixel is placed on the kit's teal
  scale by lightness. Surfaces snap to the stop they are closest to, so faces become flat token
  colours; only the narrow transition between two neighbouring stops is a blend of those two
  tokens, which keeps edges anti-aliased. Dark backgrounds keep a smooth navy-to-deep-teal
  gradient (imagery.md allows it). The largest amber area is kept as the one amber accent and
  set to #fbbf24; every other amber pixel goes onto the teal scale. Tier icons keep no amber.
- Repository cards: the old Segoe UI text, rule and second amber node are removed and the
  background under them is filled in from its surroundings; then the kit's horizontal lockup
  PNG is placed unchanged and the text is set in Space Grotesk and DM Sans.
- Banners: the recoloured hero, the kit's horizontal lockup SVG unchanged, and the tagline as
  DM Sans outlines (so it renders the same everywhere without loading a font).
- Avatar: the kit's logo/png/mark-1024.png on a full-bleed brand-teal square, at 500 x 500.
"""
import base64
import hashlib
import re
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

KIT_TAG = 'v1.0.1'
ROOT = Path(__file__).resolve().parent
SOURCE = Path(sys.argv[1])
KIT = Path(sys.argv[2])

NAVY, DEEP, TEAL_800, TEAL, TEAL_500, TEAL_300, MINT = (
    '#080e16', '#042f2e', '#115e59', '#0f766e', '#14b8a6', '#5eead4', '#f0fdfa')
LIGHT_BG = '#f4f8f7'
AMBER = '#fbbf24'
SHARPNESS = 4  # how quickly a surface snaps to its nearest stop (1 = smooth ramp)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255


def oklab(c):
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return np.cbrt(lin @ m1.T) @ m2.T


def check_kit():
    sums = dict(reversed(line.split()) for line in (KIT / 'logo' / 'checksums.txt').read_text().splitlines()
                if line and not line.startswith('#'))
    for name, digest in sums.items():
        actual = hashlib.sha256((KIT / 'logo' / name).read_bytes()).hexdigest()
        assert actual == digest, f'{name} differs from the kit checksum'
    header = (KIT / 'tokens' / 'tokens.css').read_text().splitlines()[0]
    assert KIT_TAG in header, f'kit checkout is not {KIT_TAG}: {header}'
    palette = set(re.findall(r'#[0-9a-f]{6}', (KIT / 'tokens' / 'tokens.json').read_text().lower()))
    for colour in (NAVY, DEEP, TEAL_800, TEAL, TEAL_500, TEAL_300, MINT, LIGHT_BG, AMBER):
        assert colour in palette, f'{colour} is not a kit token'


def components(mask):
    """Label 8-connected regions of a small boolean mask. Returns labels and sizes."""
    h, w = mask.shape
    labels = np.zeros((h, w), int)
    sizes = {}
    n = 0
    for y, x in zip(*np.nonzero(mask)):
        if labels[y, x]:
            continue
        n += 1
        labels[y, x] = n
        stack, count = [(y, x)], 0
        while stack:
            a, b = stack.pop()
            count += 1
            for yy in (a - 1, a, a + 1):
                for xx in (b - 1, b, b + 1):
                    if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not labels[yy, xx]:
                        labels[yy, xx] = n
                        stack.append((yy, xx))
        sizes[n] = count
    return labels, sizes


def recolour(image, stops, smooth_below=None, smooth_above=None, keep_amber=True):
    """Map an RGB(A) image onto the given stops. smooth_below: the stop up to which tones stay a
    smooth gradient instead of snapping (the dark background); smooth_above: the same for the light
    background and its soft shadows."""
    alpha = image.getchannel('A') if image.mode == 'RGBA' else None
    raw = image.convert('RGB')
    im = raw.filter(ImageFilter.MedianFilter(3))
    w, h = im.size
    small = oklab(np.asarray(raw, float) / 255)
    amber = (small[..., 2] > 0.05) & (np.hypot(small[..., 1], small[..., 2]) > 0.07)
    if alpha is not None:
        amber &= np.asarray(alpha) > 127
    keep = np.zeros_like(amber)
    if keep_amber and amber.any():
        labels, sizes = components(amber)
        keep = labels == max(sizes, key=sizes.get)
    big = np.asarray(im.resize((w * 2, h * 2), Image.Resampling.LANCZOS), float) / 255
    lab = oklab(big)
    s = np.array([rgb(c) for c in stops])
    sl = oklab(s)[:, 0]
    order = np.argsort(sl)
    s, sl = s[order], sl[order]
    light = lab[..., 0]
    i = np.clip(np.searchsorted(sl, light) - 1, 0, len(sl) - 2)
    t = np.clip((light - sl[i]) / (sl[i + 1] - sl[i]), 0, 1)
    snapped = np.clip((t - 0.5) * SHARPNESS + 0.5, 0, 1)
    if smooth_below is not None:
        snapped = np.where(light <= oklab(rgb(smooth_below))[0], t, snapped)
    if smooth_above is not None:
        snapped = np.where(light >= oklab(rgb(smooth_above))[0], t, snapped)
    out = s[i] * (1 - snapped[..., None]) + s[i + 1] * snapped[..., None]
    if keep.any():
        near = np.asarray(Image.fromarray(keep.astype('uint8') * 255).resize((w * 2, h * 2), Image.Resampling.NEAREST)) > 0
        raw_lab = oklab(np.asarray(raw.resize((w * 2, h * 2), Image.Resampling.LANCZOS), float) / 255)
        weight = np.clip((raw_lab[..., 2] - 0.02) / 0.04, 0, 1) * near
        out = out * (1 - weight[..., None]) + rgb(AMBER) * weight[..., None]
    result = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype('uint8')).resize((w, h), Image.Resampling.BOX)
    if alpha is not None:
        result.putalpha(alpha)
    return result


def erase(image, boxes):
    """Remove light text and the rule from dark regions, filling from the surrounding background."""
    im = image.convert('RGB')
    a = np.asarray(im, float)
    lum = a.mean(axis=2)
    background = np.asarray(im.filter(ImageFilter.MedianFilter(21)), float).mean(axis=2)
    region = np.zeros(lum.shape, bool)
    for x0, y0, x1, y1 in boxes:
        region[y0:y1, x0:x1] = True
    lab = oklab(a / 255)
    colourful = (lab[..., 2] > 0.04)  # the amber node
    mask = region & ((lum - background > 10) | colourful)
    mask = np.asarray(Image.fromarray(mask.astype('uint8') * 255).filter(ImageFilter.MaxFilter(7))) > 0
    text_boxes = []
    for x0, y0, x1, y1 in boxes:
        ys, xs = np.nonzero(mask[y0:y1, x0:x1])
        if len(xs):
            text_boxes.append((x0 + xs.min() - 12, y0 + ys.min() - 12, x0 + xs.max() + 13, y0 + ys.max() + 13))
    known = (~mask).astype(float)
    filled = a.copy()
    for radius in (4, 8, 16, 32):
        weights = np.asarray(Image.fromarray((known * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(radius)), float)
        sums = np.stack([np.asarray(Image.fromarray((a[..., c] * known).astype('uint8')).filter(ImageFilter.GaussianBlur(radius)), float)
                         for c in range(3)], axis=2)
        estimate = sums * 255 / np.maximum(weights[..., None], 1e-3)
        todo = mask & (weights > 8)
        filled[todo] = estimate[todo]
        a = np.where(todo[..., None], estimate, a)
        known = np.where(todo, 1.0, known)
        mask &= ~todo
    assert not mask.any(), 'text area could not be filled'
    out = Image.fromarray(np.clip(filled, 0, 255).astype('uint8'))
    # Grid lines and dots behind the new text would read as marks on the letters: soften them there.
    for box in text_boxes:
        out.paste(out.crop(box).filter(ImageFilter.MedianFilter(9)), box[:2])
    return out


def darken_left(image, start=470, end=640, factor=0.72):
    """Dim the empty left half of a card so the text and the lockup's teal tile stand out."""
    a = np.asarray(image, float)
    x = np.arange(a.shape[1])
    f = factor + (1 - factor) * np.clip((x - start) / (end - start), 0, 1)
    return Image.fromarray(np.clip(a * f[None, :, None], 0, 255).astype('uint8'))


def font(name, size, weight):
    f = ImageFont.truetype(str(KIT / 'fonts' / name), size)
    f.set_variation_by_axes([weight])
    return f


TOKENS = (NAVY, DEEP, TEAL_800, TEAL, TEAL_500, TEAL_300, MINT, LIGHT_BG, AMBER, '#ffffff')


def save_png(im, path):
    """Save as a 256-colour PNG whose palette always holds the tokens, so token pixels stay exact.
    Icons keep RGBA, because their alpha edges need it."""
    if im.mode == 'RGBA':
        im.save(path, optimize=True)
        return
    im = im.convert('RGB')
    tokens = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in TOKENS]
    rest = im.quantize(256 - len(tokens), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).getpalette()
    colours = tokens + [tuple(rest[i:i + 3]) for i in range(0, (256 - len(tokens)) * 3, 3)]
    palette = Image.new('P', (1, 1))
    palette.putpalette([v for c in colours for v in c])
    im.quantize(palette=palette, dither=Image.Dither.NONE).save(path, optimize=True)


def outline(text, size, x, y, fill):
    """Return SVG path data for text set in DM Sans Regular (outlined so no font has to load)."""
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.varLib.instancer import instantiateVariableFont
    face = TTFont(str(KIT / 'fonts' / 'dm-sans-var.woff2'))
    face = instantiateVariableFont(face, {axis.axisTag: (400 if axis.axisTag == 'wght' else axis.defaultValue)
                                          for axis in face['fvar'].axes})
    glyphs = face.getGlyphSet()
    cmap = face.getBestCmap()
    scale = size / face['head'].unitsPerEm
    pen = SVGPathPen(glyphs)
    cursor = 0
    hmtx = face['hmtx']
    for ch in text:
        name = cmap[ord(ch)]
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x + cursor, y)))
        cursor += hmtx[name][0] * scale
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def main():
    check_kit()

    # Heroes and banners.
    heroes = {
        'dark': recolour(Image.open(SOURCE / 'hero-dark.png'), [NAVY, DEEP, TEAL_800, TEAL, TEAL_500, TEAL_300, MINT], smooth_below=DEEP),
        'light': recolour(Image.open(SOURCE / 'hero-light.png'), [TEAL_800, TEAL, TEAL_500, TEAL_300, MINT], smooth_above=TEAL_300),
    }
    for theme, im in heroes.items():
        save_png(im, ROOT / f'hero-{theme}.png')
        embedded = BytesIO()
        Image.open(ROOT / f'hero-{theme}.png').convert('RGB').save(embedded, format='WEBP', quality=90, method=6)
        raster = base64.b64encode(embedded.getvalue()).decode()
        lockup = (KIT / 'logo' / f'lockup-horizontal-on-{theme}.svg').read_text(encoding='utf-8').strip()
        lockup = f'<g transform="translate(64 150) scale(2.25)">{lockup}</g>'  # the kit file, unchanged, at a 72 px mark
        ink = TEAL_300 if theme == 'dark' else TEAL
        tagline = outline('Build a compatible AI stack,', 26, 66, 292, ink) + outline('part by part.', 26, 66, 328, ink)
        (ROOT / f'banner-{theme}.svg').write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1600" height="500" '
            'viewBox="0 0 1600 500" role="img" aria-labelledby="title desc">\n'
            '<title id="title">Pick Your AI</title><desc id="desc">Build a compatible AI stack, part by part. '
            'Illustration of modular components in a tray.</desc>\n'
            f'<image width="1600" height="500" xlink:href="data:image/webp;base64,{raster}"/>\n'
            f'{lockup}\n<g aria-hidden="true">{tagline}</g>\n</svg>\n', encoding='utf-8')

    # Tier icons: teal scale only, no amber.
    for n in range(7):
        im = recolour(Image.open(SOURCE / 'tiers' / f't{n}.png').convert('RGBA'), [TEAL_800, TEAL, TEAL_500, TEAL_300, MINT], keep_amber=False)
        save_png(im, ROOT / 'tiers' / f't{n}.png')

    # Repository cards.
    lockup = Image.open(KIT / 'logo' / 'png' / 'lockup-horizontal-on-dark-64.png')
    labels = {
        'pickyour.ai': ('pickyour.ai', 'Application preview', 'Synthetic demonstration data'),
        'pick-your-ai-research': ('pick-your-ai-\nresearch', 'Research & evidence', 'Catalogs, pricing & shared contracts'),
        'pick-your-ai-leaderboard': ('pick-your-ai-\nleaderboard', 'Contributor recognition', 'Planned capabilities'),
        'github': ('.github', 'Community foundations', 'Profile & shared guidance'),
        'pick-your-ai-android': ('pick-your-ai-\nandroid', 'Android client', 'Planning'),
        'pick-your-ai-apple': ('pick-your-ai-\napple', 'Apple / iOS client', 'Planning'),
    }
    boxes = [(40, 50, 400, 140), (36, 190, 470, 340), (40, 380, 470, 440), (40, 540, 520, 590)]
    for key, (name, role, status) in labels.items():
        bare = darken_left(erase(Image.open(SOURCE / 'repo-cards' / f'{key}.png'), boxes))
        im = recolour(bare, [NAVY, DEEP, TEAL_800, TEAL, TEAL_500, TEAL_300, MINT], smooth_below=TEAL).convert('RGBA')
        im.alpha_composite(lockup, (56, 56))
        draw = ImageDraw.Draw(im)
        draw.multiline_text((54, 204), name, font=font('space-grotesk-var.woff2', 52, 700), fill=MINT, spacing=8)
        draw.text((56, 392), role, font=font('dm-sans-var.woff2', 27, 500), fill=TEAL_300)
        draw.text((56, 552), status, font=font('dm-sans-var.woff2', 21, 400), fill=MINT)
        im = im.convert('RGB')
        save_png(im, ROOT / 'repo-cards' / f'{key}.png')
        im.resize((640, 320), Image.Resampling.LANCZOS).save(
            ROOT / 'repo-cards' / 'thumbs' / f'{key}.webp', format='WEBP', quality=82, method=6)

    # Organization avatar from the kit's mark, full-bleed so GitHub's crop stays teal.
    mark = Image.open(KIT / 'logo' / 'png' / 'mark-1024.png').convert('RGBA')
    tile = Image.new('RGBA', mark.size, TEAL)
    tile.alpha_composite(mark)
    tile.convert('RGB').resize((500, 500), Image.Resampling.LANCZOS).save(ROOT / 'avatar-500.png', optimize=True)


if __name__ == '__main__':
    main()
