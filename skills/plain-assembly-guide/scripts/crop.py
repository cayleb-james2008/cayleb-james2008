#!/usr/bin/env python3
"""Cut diagrams out of rendered pages and make faint line art readable.

Usage: python3 -I crop.py crops.json PAGES_DIR OUT_DIR [--only name1,name2]

Writes OUT_DIR/<name>.png and OUT_DIR/_review-*.png (every crop with its name, to eyeball).
crops.json is described in references/format.md. Boxes are fractions of the page (0.0-1.0).
"""
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont


def px(box, im):
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise ValueError(f'box must be fractions 0-1 as [left, top, right, bottom]: {box}')
    return (int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height))


def trim(im, pad=8):
    """Shrink to the inked area."""
    ink = ImageChops.invert(im.convert('L')).point(lambda v: 255 if v > 12 else 0)
    bb = ink.getbbox()
    if not bb:
        raise ValueError('crop is blank')
    return im.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad)))


def crossing(ink, box):
    """Sides of the box where a drawn line carries on from just inside to just outside."""
    x0, y0, x1, y1 = box
    h, w = ink.shape
    pairs = {}
    if x0 >= 2:
        pairs['left'] = ink[y0:y1, x0:x0 + 2].any(1) & ink[y0:y1, x0 - 2:x0].any(1)
    if x1 <= w - 2:
        pairs['right'] = ink[y0:y1, x1 - 2:x1].any(1) & ink[y0:y1, x1:x1 + 2].any(1)
    if y0 >= 2:
        pairs['top'] = ink[y0:y0 + 2, x0:x1].any(0) & ink[y0 - 2:y0, x0:x1].any(0)
    if y1 <= h - 2:
        pairs['bottom'] = ink[y1 - 2:y1, x0:x1].any(0) & ink[y1:y1 + 2, x0:x1].any(0)
    return [side for side, hit in pairs.items() if hit.any()]


def grow(ink, box, reach=0.05, step=4):
    """Push each cut side outward (at most `reach` of the page) until nothing crosses it."""
    h, w = ink.shape
    new, start = list(box), box
    limit = {'left': w * reach, 'right': w * reach, 'top': h * reach, 'bottom': h * reach}
    slot = {'left': (0, -step), 'top': (1, -step), 'right': (2, step), 'bottom': (3, step)}
    while True:
        moved = False
        for side in crossing(ink, new):
            i, d = slot[side]
            if abs(new[i] + d - start[i]) <= limit[side]:
                new[i] = min(max(new[i] + d, 0), w if i == 2 else h)
                moved = True
        if not moved:
            return tuple(new), crossing(ink, new)


def lineart(im, accent):
    """Darken pale grey lines and turn any coloured mark (arrows, highlights) into one strong accent."""
    a = np.asarray(im).astype(np.float32)
    paper = np.percentile(a.mean(2), 90)
    if 150 < paper < 250:  # photo or scan: lift the off-white paper to white first
        a = np.clip(a * (255.0 / paper), 0, 255)
    chroma, lum = a.max(2) - a.min(2), a.mean(2)
    grey = 255 * np.power(lum / 255.0, 2.4)
    out = np.stack([grey] * 3, 2)
    coloured = chroma > 18
    t = np.clip((255 - lum) / 120, 0, 1)[..., None]
    out[coloured] = (255 * (1 - t) + np.array(accent, np.float32) * t)[coloured]
    res = Image.fromarray(out.astype(np.uint8))
    if res.width > 650 or res.height > 650:
        res = res.filter(ImageFilter.MinFilter(3))  # thicken hairlines that vanish when shrunk
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('spec', type=Path)
    ap.add_argument('pages', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--only', help='comma-separated crop names to redo')
    a = ap.parse_args()
    spec = json.loads(a.spec.read_text())
    accent = tuple(int(spec.get('accent', '#D64C08').lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))
    a.out.mkdir(parents=True, exist_ok=True)
    only = set(a.only.split(',')) if a.only else None
    names = [c['name'] for c in spec['crops']]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise SystemExit(f'duplicate crop names: {sorted(dupes)}')

    grown, cut_off, failed, context = [], [], [], []
    for c in spec['crops']:
        name = c['name']
        if only and name not in only:
            continue
        if Path(name).name != name:
            raise SystemExit(f'crop name must be a bare file name: {name}')
        try:
            im = Image.open(a.pages / f"p-{c['page']:03d}.png").convert('RGB')
            d = ImageDraw.Draw(im)
            for e in c.get('erase', []):
                d.rectangle(px(e, im), fill='white')
            box = px(c['box'], im)
            ink = np.asarray(im.convert('L')) < 225
            used, still = grow(ink, box) if c.get('grow', True) else (box, crossing(ink, box))
            cut = im.crop(used)
            if used != box or still:
                where = im.copy()
                d = ImageDraw.Draw(where)
                d.rectangle(box, outline=(0, 90, 255), width=7)
                d.rectangle(used, outline=(230, 0, 0), width=7)
                where.thumbnail((520, 660), Image.LANCZOS)
                label = f'{name}  still cut: {",".join(still)}' if still else f'{name}  grown'
                context.append((label, where))
                (cut_off if still else grown).append(f'{name} ({",".join(still)})' if still else name)
            cut = trim(cut)
            if c.get('style', 'lineart') == 'lineart':
                cut = lineart(cut, accent)
            if c.get('wipe'):
                d = ImageDraw.Draw(cut)
                for w in c['wipe']:
                    d.rectangle(px(w, cut), fill='white')
                cut = trim(cut)
            side = c.get('max', 900)
            cut.thumbnail((side, side), Image.LANCZOS)
            cut.save(a.out / f'{name}.png', optimize=True)
        except (ValueError, FileNotFoundError) as e:
            failed.append(f'{name}: {e}')

    done = [n for n in names if (a.out / f'{n}.png').exists()]
    font = ImageFont.load_default(size=26)
    for s in range(0, len(done), 12):
        sheet = Image.new('RGB', (1600, 1290), 'white')
        for i, n in enumerate(done[s:s + 12]):
            x, y = (i % 4) * 400, (i // 4) * 430
            im = Image.open(a.out / f'{n}.png').convert('RGB')
            im.thumbnail((390, 385))
            sheet.paste(im, (x + 5, y + 38))
            d = ImageDraw.Draw(sheet)
            d.rectangle([x, y, x + 399, y + 429], outline=(0, 0, 200), width=2)
            d.text((x + 8, y + 5), n, fill=(0, 0, 200), font=font)
        sheet.save(a.out / f'_review-{s // 12 + 1:02d}.png', optimize=True)

    for old in a.out.glob('_flagged-*.png'):
        old.unlink()
    for s in range(0, len(context), 6):
        sheet = Image.new('RGB', (1620, 1420), (120, 120, 120))
        for i, (n, im) in enumerate(context[s:s + 6]):
            x, y = (i % 3) * 540 + 10, (i // 3) * 710 + 10
            sheet.paste(im, (x, y + 36))
            ImageDraw.Draw(sheet).text((x, y), n, fill=(255, 255, 0), font=font)
        sheet.save(a.out / f'_flagged-{s // 6 + 1:02d}.png', optimize=True)

    print(f'{len(done)} crops in {a.out}')
    if grown:
        print('GROWN to keep lines whole:', ', '.join(grown))
    if cut_off:
        print('STILL CUT, lines run past the box:', ', '.join(cut_off))
    if context:
        print('  Check _flagged-*.png: blue = your box, red = box used. Widen cut ones; "erase" any neighbour a grown box picked up.')
    if failed:
        print('FAILED:\n  ' + '\n  '.join(failed))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
