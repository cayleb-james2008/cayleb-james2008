#!/usr/bin/env python3
"""Render a manual (PDF, or a folder of photos/scans) to page images for reading and cropping.

Usage: python3 -I pages.py MANUAL.pdf|PHOTO_DIR OUT_DIR [--dpi 200]

Writes OUT_DIR/pages/p-001.png   full resolution, input for crop.py
       OUT_DIR/grid/p-001.png    smaller copy with a 0.0-1.0 grid, for picking crop boxes
       OUT_DIR/sheets/s-001.png  four pages per image, for a fast first read
       OUT_DIR/manifest.json     page count, file hash, whether a text layer exists
"""
import argparse, hashlib, json, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

IMAGE_TYPES = {'.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff', '.bmp'}


def render_pdf(pdf, dpi, dest):
    if shutil.which('pdftoppm'):
        subprocess.run(['pdftoppm', '-r', str(dpi), '-png', str(pdf), str(dest / 'raw')], check=True)
        return sorted(dest.glob('raw-*.png'), key=lambda p: int(p.stem.split('-')[-1]))
    import pypdfium2 as pdfium
    doc, out = pdfium.PdfDocument(str(pdf)), []
    for i in range(len(doc)):
        path = dest / f'raw-{i + 1}.png'
        doc[i].render(scale=dpi / 72).to_pil().save(path)
        out.append(path)
    return out


def text_chars(pdf, pages):
    """Characters of extractable text per page; all zeros means a picture-only manual."""
    try:
        from pypdf import PdfReader
        return [len((p.extract_text() or '').strip()) for p in PdfReader(str(pdf)).pages]
    except Exception:
        return [None] * pages


def gridded(im, height=1400):
    im = im.copy()
    im.thumbnail((height, height), Image.LANCZOS)
    layer = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d, font = ImageDraw.Draw(layer), ImageFont.load_default(size=16)
    for i in range(1, 20):
        f = i / 20
        strong = i % 2 == 0
        colour = (0, 90, 255, 110 if strong else 45)
        x, y = int(f * im.width), int(f * im.height)
        d.line([(x, 0), (x, im.height)], fill=colour)
        d.line([(0, y), (im.width, y)], fill=colour)
        if strong:
            d.text((x + 2, 2), f'{f:.1f}', fill=(0, 60, 200, 255), font=font)
            d.text((2, y + 1), f'{f:.1f}', fill=(0, 60, 200, 255), font=font)
    return Image.alpha_composite(im.convert('RGBA'), layer).convert('RGB')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--dpi', type=int, default=200)
    a = ap.parse_args()
    if not a.source.exists():
        sys.exit(f'not found: {a.source}')
    pages, grid, sheets = (a.out / n for n in ('pages', 'grid', 'sheets'))
    for d in (pages, grid, sheets):
        if d.exists() and any(d.iterdir()):
            sys.exit(f'{d} already has files; give a new, empty OUT_DIR')
        d.mkdir(parents=True, exist_ok=True)

    manifest = {'source': a.source.name}
    if a.source.is_dir():
        files = sorted(p for p in a.source.iterdir() if p.suffix.lower() in IMAGE_TYPES)
        if not files:
            sys.exit('no images in that folder')
        for i, f in enumerate(files, 1):
            ImageOps.exif_transpose(Image.open(f)).convert('RGB').save(pages / f'p-{i:03d}.png')
        manifest['files'] = [f.name for f in files]
        count = len(files)
    else:
        raw = render_pdf(a.source, a.dpi, pages)
        for i, f in enumerate(raw, 1):
            f.rename(pages / f'p-{i:03d}.png')
        count = len(raw)
        manifest['sha256'] = hashlib.sha256(a.source.read_bytes()).hexdigest()
        chars = text_chars(a.source, count)
        manifest['text_chars_per_page'] = chars
        manifest['has_text_layer'] = any(chars)
    manifest['pages'] = count

    thumbs = []
    for i in range(1, count + 1):
        im = Image.open(pages / f'p-{i:03d}.png').convert('RGB')
        gridded(im).save(grid / f'p-{i:03d}.png', optimize=True)
        t = ImageOps.contain(im, (900, 1165), Image.LANCZOS)
        cell = Image.new('RGB', (900, 1200), 'white')
        cell.paste(t, ((900 - t.width) // 2, 35))
        d = ImageDraw.Draw(cell)
        d.rectangle([0, 0, 899, 1199], outline=(0, 0, 200), width=3)
        d.text((10, 4), f'page {i}', fill=(0, 0, 200), font=ImageFont.load_default(size=28))
        thumbs.append(cell)
    for n in range(0, count, 4):
        sheet = Image.new('RGB', (1800, 2400), 'white')
        for j, cell in enumerate(thumbs[n:n + 4]):
            sheet.paste(cell, ((j % 2) * 900, (j // 2) * 1200))
        sheet.save(sheets / f's-{n // 4 + 1:03d}.png', optimize=True)

    (a.out / 'manifest.json').write_text(json.dumps(manifest, indent=1))
    print(f"{count} pages -> {a.out}; text layer: {manifest.get('has_text_layer', 'n/a (photos)')}")


if __name__ == '__main__':
    main()
