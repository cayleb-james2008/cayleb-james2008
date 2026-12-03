#!/usr/bin/env python3
"""Turn guide.json + cropped diagrams into a print-ready visual guide.

Usage: python3 -I build.py guide.json IMG_DIR OUT_DIR --manifest WORK/manifest.json [--paper letter|a4]

Writes OUT_DIR/guide.pdf, guide.html, preview/page-NN.png and preview/sheet-N.png.
Pages are laid out by measuring real boxes in headless Chromium (Playwright).
Exit code 1 means the guide is not ready: bad data, clipped layout, or manual pages unaccounted for.
guide.json is described in references/format.md.
"""
import argparse, base64, html, json, math, re, sys
from pathlib import Path
from PIL import Image

PAPER = {'letter': (816, 1056, '8.5in', '11in'), 'a4': (794, 1123, '210mm', '297mm')}
PAD, GAP, HDR = 40, 10, 36
INK, MUTE, RULE, SOFT = '#111418', '#4A4F55', '#CFCAC3', '#F4F1ED'


def e(x):
    return html.escape(str(x), quote=True)


def page_set(spec):
    """[1, "3-6"] -> {1, 3, 4, 5, 6}"""
    out = set()
    for item in spec:
        a, _, b = str(item).partition('-')
        out.update(range(int(a), int(b or a) + 1))
    return out


def validate(g, imgdir):
    errs = []
    for k in ('title', 'source', 'phases', 'steps', 'non_step_pages'):
        if k not in g:
            errs.append(f'missing top-level "{k}"')
    if errs:
        return errs
    hw, tools = g.get('hardware', {}), g.get('tools', {})
    refs = []
    numbers = [s.get('n') for s in g['steps']]
    if numbers != list(range(1, len(numbers) + 1)):
        errs.append('step "n" values must run 1, 2, 3 ... in order')
    for s in g['steps']:
        w = f"step {s.get('n')}"
        for k in ('title', 'do', 'source_pages'):
            if not s.get(k):
                errs.append(f'{w}: missing "{k}"')
        for k in ('parts', 'tools', 'images'):
            if k not in s:
                errs.append(f'{w}: missing "{k}" (use [] if there are none)')
        for key, qty in s.get('parts', []):
            if key not in hw:
                errs.append(f'{w}: part "{key}" is not in "hardware"')
            if not isinstance(qty, int) or qty < 1:
                errs.append(f'{w}: quantity for "{key}" must be a whole number, 1 or more')
        errs += [f'{w}: tool "{t}" is not in "tools"' for t in s.get('tools', []) if t not in tools]
        if s.get('size') not in (None, 'half', 'full'):
            errs.append(f'{w}: "size" must be "half" or "full"')
        refs += s.get('images', [])
    in_phases = [n for p in g['phases'] for n in p['steps']]
    if sorted(in_phases) != sorted(numbers):
        errs.append('every step must be in exactly one phase')
    refs += [x.get('image') for x in list(hw.values()) + list(tools.values()) + g.get('boxes', [])]
    refs += [g.get('cover_image'), g.get('final_image')]
    for name in sorted({r for r in refs if r}):
        if Path(name).name != name or not (imgdir / f'{name}.png').is_file():
            errs.append(f'image "{name}" not found in {imgdir}')
    colours = [g.get('accent', '#B03F00')] + [t.get(k, INK) for t in tools.values() for k in ('color', 'text')]
    errs += [f'colour "{c}" must look like #1F5E99' for c in colours if not re.fullmatch('#[0-9a-fA-F]{6}', c)]
    return errs


def tally(g):
    """Compare what the steps use with what the manual says is in the box."""
    uses = {k: [] for k in g.get('hardware', {})}
    for s in g['steps']:
        for key, qty in s['parts']:
            uses[key].append((s['n'], qty))
    out = {}
    for key, part in g.get('hardware', {}).items():
        listed, used, short_at, running = part.get('listed'), sum(q for _, q in uses[key]), None, 0
        for n, q in uses[key]:
            running += q
            if listed is not None and running > listed and short_at is None:
                short_at = n
        out[key] = dict(name=part['name'], listed=listed, used=used, short_at=short_at, uses=uses[key])
    return out


class Guide:
    def __init__(self, g, imgdir, paper):
        self.g, self.imgdir = g, imgdir
        self.w, self.h, self.pw, self.ph = PAPER[paper]
        self.acc = g.get('accent', '#B03F00')
        self.cw = self.w - 2 * PAD
        self.avail = self.h - 2 * PAD - HDR - GAP
        self.half = (self.avail - GAP) // 2
        self.tally = tally(g)
        self.cache = {}

    # ---------- small pieces ----------
    def src(self, name):
        if name not in self.cache:
            data = (self.imgdir / f'{name}.png').read_bytes()
            self.cache[name] = 'data:image/png;base64,' + base64.b64encode(data).decode()
        return self.cache[name]

    def img(self, name, style='', alt='', cls=''):
        return f'<img class="{cls}" data-name="{e(name)}" src="{self.src(name)}" alt="{e(alt)}" style="{style}">'

    def chip(self, key, qty):
        part = self.g['hardware'][key]
        pic = self.img(part['image'], alt=part['name']) if part.get('image') else ''
        return f'<div class="chip">{pic}<div class="qty cond">{qty}×</div><div class="pname">{e(part["name"])}</div></div>'

    def badge(self, key):
        t = self.g['tools'][key]
        return f'<div class="badge cond" style="background:{t.get("color", "#FFFFFF")};color:{t.get("text", INK if "color" not in t else "#FFFFFF")}">{e(t["name"])}</div>'

    def bullets(self, items):
        return '<ul>' + ''.join(f'<li>{e(x)}</li>' for x in items) + '</ul>'

    def notes(self, s):
        o = ''
        if s.get('warn'):
            o += f'<div class="warn"><b>HEADS UP: </b>{e(s["warn"])}</div>'
        if s.get('tip'):
            o += f'<div class="tip"><b>TIP </b><span style="color:{MUTE}">(not in manual): </span>{e(s["tip"])}</div>'
        if s.get('check'):
            o += f'<div class="check cond">CHECKPOINT: {e(s["check"])}</div>'
        return o

    def step_head(self, s):
        pages = s['source_pages']
        label = s.get('page_label') or (f'p.{pages[0]}' if len(pages) == 1 else f'p.{min(pages)}–{max(pages)}')
        opt = '<div class="opt cond">OPTIONAL</div>' if s.get('optional') else ''
        return (f'<div class="shead"><div class="num cond">{s["n"]}</div><h2 class="cond">{e(s["title"])}</h2>{opt}'
                f'<div class="src">manual {e(label)}</div><div class="tick"></div></div>')

    def left(self, s):
        chips = ''.join(self.chip(k, q) for k, q in s['parts'])
        badges = ''.join(self.badge(t) for t in s['tools'])
        return ((f'<div class="stack">{chips}</div>' if chips else '')
                + (f'<div class="badges">{badges}</div>' if badges else '')
                + self.bullets(s['do']) + self.notes(s))

    def top(self, s):
        """Text block above the diagrams on a full-page step."""
        chips = ''.join(f'<div style="width:238px">{self.chip(k, q)}</div>' for k, q in s['parts'])
        badges = ''.join(self.badge(t) for t in s['tools'])
        return ((f'<div class="wrap">{chips}</div>' if chips else '')
                + (f'<div class="badges">{badges}</div>' if badges else '')
                + self.bullets(s['do']) + self.notes(s))

    def pics(self, s, w, h):
        names = s['images']
        if not names:
            return '<div class="pics"></div>'
        sizes = [Image.open(self.imgdir / f'{n}.png').size for n in names]

        def score(cols):
            rows = math.ceil(len(names) / cols)
            cw, ch = (w - GAP * (cols - 1)) / cols, (h - GAP * (rows - 1)) / rows
            return sum(iw * ih * min(cw / iw, ch / ih) ** 2 for iw, ih in sizes)

        cols = max(range(1, len(names) + 1), key=score)
        rows = math.ceil(len(names) / cols)
        cells = ''.join(self.img(n, alt=f'{s["title"]}, view {i + 1}', cls='dia') for i, n in enumerate(names))
        return (f'<div class="pics" style="grid-template-columns:repeat({cols},minmax(0,1fr));'
                f'grid-template-rows:repeat({rows},minmax(0,1fr))">{cells}</div>')

    def css(self):
        return f'''
@page {{ size: {self.pw} {self.ph}; margin: 0 }}
* {{ box-sizing: border-box }}
body {{ margin:0; background:#fff; color:{INK}; font-family: Arial, Helvetica, 'Liberation Sans', sans-serif; -webkit-print-color-adjust:exact; print-color-adjust:exact }}
.cond {{ font-family: 'Arial Narrow', 'Liberation Sans Narrow', 'Roboto Condensed', Arial, sans-serif }}
h1,h2,h3,ul {{ margin:0 }}
.page {{ width:{self.w}px; height:{self.h}px; padding:{PAD}px; display:flex; flex-direction:column; gap:{GAP}px; overflow:hidden; break-after:page }}
.page > * {{ flex:none }}
.hdr {{ height:{HDR}px; display:flex; justify-content:space-between; align-items:flex-end; gap:12px; border-bottom:4px solid {INK}; padding-bottom:4px; white-space:nowrap }}
.hdr b {{ font-size:23px; text-transform:uppercase; overflow:hidden; text-overflow:ellipsis; min-width:0 }}
.hdr span {{ font-size:13px; color:{MUTE} }}
.sec {{ font-size:28px }}
.step {{ display:flex; flex-direction:column; gap:8px; overflow:hidden }}
.step.half {{ height:{self.half}px; border-bottom:1px solid {RULE} }}
.step.full {{ height:{self.avail}px }}
.step > * {{ flex:none }}
.step > .cols, .step > .pics {{ flex:1; min-height:0 }}
.shead {{ height:44px; display:flex; align-items:center; gap:12px }}
.num {{ width:44px; height:44px; flex:none; background:{self.acc}; color:#fff; border-radius:8px; display:flex; align-items:center; justify-content:center; font-size:30px; font-weight:700 }}
.shead h2 {{ flex:1; min-width:0; font-size:27px; line-height:1.05 }}
.opt {{ border:2px dashed {self.acc}; color:{self.acc}; border-radius:6px; padding:1px 8px; font-size:16px; font-weight:700 }}
.src {{ font-size:13px; color:{MUTE}; white-space:nowrap }}
.tick {{ width:22px; height:22px; flex:none; border:2px solid {INK}; border-radius:4px }}
.cols {{ display:flex; gap:16px; padding-bottom:6px }}
.left {{ width:280px; flex:none; display:flex; flex-direction:column; gap:8px; overflow:hidden }}
.left > * {{ flex:none }}
.cols > .pics {{ flex:1; min-width:0 }}
.pics {{ display:grid; gap:{GAP}px; min-height:0 }}
.pics img {{ width:100%; height:100%; min-width:0; min-height:0; object-fit:contain }}
.col, .top {{ display:flex; flex-direction:column; gap:8px }}
.stack {{ display:flex; flex-direction:column; gap:4px }}
.wrap {{ display:flex; flex-wrap:wrap; gap:8px }}
.chip {{ display:flex; align-items:center; gap:8px; background:{SOFT}; border-radius:6px; padding:3px 8px; min-height:40px }}
.chip img {{ width:34px; height:34px; object-fit:contain }}
.qty {{ font-size:22px; font-weight:700; color:{self.acc}; min-width:34px }}
.pname {{ font-size:14px; font-weight:700; line-height:1.15; min-width:0 }}
.badges {{ display:flex; flex-wrap:wrap; gap:6px }}
.badge {{ border:2px solid {INK}; border-radius:6px; padding:3px 9px; font-size:18px; font-weight:700 }}
ul {{ padding-left:18px; font-size:16px; line-height:1.3 }}
li {{ margin-bottom:5px }}
.warn {{ border:2px solid {self.acc}; border-radius:6px; padding:6px 9px; font-size:16px; line-height:1.3 }}
.warn b {{ color:{self.acc} }}
.tip, .soft {{ background:{SOFT}; border-radius:6px; padding:6px 9px; font-size:16px; line-height:1.35 }}
.check {{ background:{INK}; color:#fff; border-radius:6px; padding:6px 9px; font-size:17px; font-weight:700 }}
.row {{ display:grid; gap:8px }}
.cell {{ border:1px solid {RULE}; border-radius:8px; padding:6px 8px; min-width:0 }}
.big {{ font-size:28px; font-weight:700; color:{self.acc} }}
.line {{ display:flex; align-items:center; gap:12px; border-bottom:1px solid {RULE}; padding:6px 0; font-size:17px }}
'''

    # ---------- blocks for everything after the cover ----------
    def blocks(self):
        g, out = self.g, []

        def add(group, title, body, keep=False, **extra):
            out.append(dict(group=group, title=title, html=body, keep=keep, **extra))

        def heading(group, title, text):
            add(group, title, f'<h2 class="sec cond">{e(text)}</h2>', keep=True)

        def rows(group, title, cells, per):
            for i in range(0, len(cells), per):
                add(group, title, f'<div class="row" style="grid-template-columns:repeat({per},minmax(0,1fr))">{"".join(cells[i:i + per])}</div>')

        kit = 'Before you touch anything'
        if g.get('boxes'):
            heading('kit', kit, "What's in the boxes")
            rows('kit', kit, [
                f'<div class="cell" style="height:132px;overflow:hidden"><div style="font-size:13px;font-weight:700;line-height:1.1;height:30px">{e(b["label"])}</div>'
                + (self.img(b['image'], 'width:100%;height:86px;object-fit:contain', b['label']) if b.get('image') else '')
                + '</div>' for b in g['boxes']], 5)
        if g.get('tools'):
            heading('kit', kit, 'Tools')
            rows('kit', kit, [
                '<div class="cell" style="text-align:center">'
                + (self.img(t['image'], 'width:100%;height:84px;object-fit:contain', t['name']) if t.get('image') else '')
                + f'<div style="font-size:13px;font-weight:700">{e(t["name"])}</div></div>' for t in g['tools'].values() if t.get('list', True)], 5)
        if g.get('before_you_start'):
            add('kit', kit, '<div class="soft"><b>TIPS (ours, not the manufacturer’s)</b>' + self.bullets(g['before_you_start']) + '</div>')

        if self.tally:
            title = 'Hardware count'
            add('hw', title, '<div style="font-size:16px">Big number = what the manual says you get. Smaller print = where it goes. '
                             'An outlined card means the steps call for more than that.</div>', keep=True)
            cards = []
            for key, t in self.tally.items():
                part, short = g['hardware'][key], t['short_at'] is not None
                where = ' · '.join(f'step {n} ({q})' for n, q in t['uses']) or 'not used in any step'
                note = ''
                if short:
                    note = f'Steps need {t["used"]}. Runs short at step {t["short_at"]}.'
                elif t['listed'] is not None and 0 < t['used'] < t['listed']:
                    note = f'{t["listed"] - t["used"]} left over.'
                pic = self.img(part['image'], 'width:40px;height:38px;object-fit:contain', t['name']) if part.get('image') else ''
                cards.append(
                    f'<div class="cell" style="display:flex;align-items:center;gap:8px;padding:3px 8px;{f"border:2px solid {self.acc}" if short else ""}">{pic}'
                    f'<div class="big cond" style="min-width:36px">{"?" if t["listed"] is None else t["listed"]}</div>'
                    f'<div style="line-height:1.15;min-width:0"><div style="font-size:14px;font-weight:700">{e(t["name"])}</div>'
                    f'<div style="font-size:12px;color:{MUTE}">{e(where)}</div>'
                    + (f'<div style="font-size:12px;font-weight:700;color:{self.acc}">{note}</div>' if note else '') + '</div></div>')
            rows('hw', title, cards, 2)

        title = 'Where the manual trips you up'
        for i, issue in enumerate(g.get('issues', []), 1):
            add('issues', title, f'<div class="line" style="align-items:flex-start"><div class="big cond" style="min-width:26px">{i}</div>'
                                 f'<div><div class="cond" style="font-size:21px;font-weight:700">{e(issue["title"])}</div>'
                                 f'<div style="font-size:16px;line-height:1.35">{e(issue["text"])}</div></div></div>')
        for tr in g.get('trackers', []):
            heading('issues', title, tr['title'])
            running, cells = 0, []
            for it in tr['items']:
                running += it['add']
                cells.append(f'<div class="cell" style="border:2px solid {INK};text-align:center"><div style="font-size:14px;font-weight:700">Step {it["step"]}</div>'
                             f'<div style="font-size:13px;color:{MUTE}">{e(it["label"])}</div><div class="cond" style="font-size:32px;font-weight:700">+{it["add"]}</div>'
                             f'<div style="font-size:14px">total <b>{running} / {tr["total"]}</b></div></div>')
            rows('issues', title, cells, 4)

        for s in g['steps']:
            add('steps', '', None, step=s)

        final = 'Final check'
        if g.get('final_image'):
            add('final', final, '<div style="display:flex;justify-content:center">'
                + self.img(g['final_image'], 'width:520px;height:440px;object-fit:contain', 'Finished assembly', 'dia') + '</div>')
        for c in g.get('final_checks', []):
            add('final', final, f'<div class="line"><div class="tick"></div>{e(c)}</div>')
        spare = [f'{t["listed"] - t["used"]}× {t["name"]}' for t in self.tally.values() if t['listed'] and t['listed'] > t['used']]
        if spare or g.get('leftovers_note'):
            add('final', final, '<div class="soft"><b>Leftovers by the manual’s own numbers:</b> '
                + e(', '.join(spare) or 'none') + '. '
                + ('Fewer if you used any to cover a part that ran short. ' if any(t['short_at'] for t in self.tally.values()) else '')
                + e(g.get('leftovers_note', '')) + '</div>')
        return out

    # ---------- layout ----------
    def shell(self, body):
        return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(self.g["title"])}</title><style>{self.css()}</style></head><body>{body}</body></html>'

    def settle(self, page, markup):
        page.set_content(self.shell(markup), wait_until='load')
        page.evaluate('() => Promise.all([...document.images].map(i => i.decode().catch(() => {})))')

    def layout(self, page):
        """Measure every block, choose half or full page per step, and paginate."""
        blocks = self.blocks()
        probe = []
        for i, b in enumerate(blocks):
            if b['group'] == 'steps':
                s = b['step']
                probe.append(f'<div id="L{i}" class="col" style="width:280px">{self.left(s)}</div>')
                probe.append(f'<div id="T{i}" class="top" style="width:{self.cw}px">{self.top(s)}</div>')
            else:
                probe.append(f'<div id="B{i}" style="width:{self.cw}px;display:flow-root">{b["html"]}</div>')
        self.settle(page, ''.join(probe))
        height = lambda i: page.evaluate('id => document.getElementById(id).getBoundingClientRect().height', i)

        problems = []
        room = self.half - 44 - 8 - 6 - 1
        idx = [i for i, b in enumerate(blocks) if b['group'] == 'steps']
        for i in idx:
            s = blocks[i]['step']
            fits = height(f'L{i}') <= room
            size = s.get('size') or ('half' if fits else 'full')
            if size == 'half' and not fits:
                problems.append(f'step {s["n"]}: marked "half" but its text does not fit; remove "size" or trim')
            blocks[i]['size'] = size
        # a half step with no half neighbour gets the whole page
        k = 0
        while k < len(idx):
            if blocks[idx[k]]['size'] == 'half' and k + 1 < len(idx) and blocks[idx[k + 1]]['size'] == 'half':
                k += 2
                continue
            blocks[idx[k]]['size'] = 'full'
            k += 1

        for i, b in enumerate(blocks):
            if b['group'] != 'steps':
                b['h'] = math.ceil(height(f'B{i}'))
                continue
            s = b['step']
            if b['size'] == 'half':
                b['h'] = self.half
                b['html'] = (f'<section class="step half">{self.step_head(s)}<div class="cols"><div class="left" data-step="{s["n"]}">{self.left(s)}</div>'
                             f'{self.pics(s, self.cw - 296, room)}</div></section>')
            else:
                b['h'] = self.avail
                th = height(f'T{i}')
                space = self.avail - 44 - th - 16
                if s['images'] and space < 260:
                    problems.append(f'step {s["n"]}: only {int(space)}px left for diagrams on a full page; split the step')
                b['html'] = (f'<section class="step full" data-step="{s["n"]}">{self.step_head(s)}<div class="top">{self.top(s)}</div>'
                             f'{self.pics(s, self.cw, max(space, 100))}</section>')

        pages, cur = [], None
        for i, b in enumerate(blocks):
            need = b['h']
            if b['keep'] and i + 1 < len(blocks) and blocks[i + 1]['group'] == b['group']:
                need += GAP + blocks[i + 1].get('h', 0)
            if cur is None or cur['group'] != b['group'] or cur['used'] + GAP + need > self.avail:
                cur = dict(group=b['group'], used=-GAP, blocks=[])
                pages.append(cur)
            cur['blocks'].append(b)
            cur['used'] += GAP + b['h']
        return pages, problems

    def cover(self, pages):
        g = self.g
        phase_rows = ''
        for i, ph in enumerate(g['phases'], 1):
            at = [n for n, p in enumerate(pages, 2) if any(b.get('step', {}).get('n') in ph['steps'] for b in p['blocks'])]
            where = f'p.{at[0]}' if len(at) == 1 else f'p.{at[0]}–{at[-1]}'
            first, last = min(ph['steps']), max(ph['steps'])
            span = f'Step {first}' if first == last else f'Steps {first}–{last}'
            phase_rows += (f'<div class="line"><div class="big cond" style="font-size:23px;min-width:24px">{i}</div><div style="flex:1">'
                           f'<div class="cond" style="font-size:22px;font-weight:700">{e(ph["name"])}</div><div style="font-size:13px;color:{MUTE}">{span}</div></div>'
                           f'<div style="font-size:14px;font-weight:700">{where}</div></div>')
        pic = self.img(g['cover_image'], 'width:320px;height:500px;object-fit:contain', g['title'], 'dia') if g.get('cover_image') else ''
        src = g['source']
        has_issues = ' <b>Read “Where the manual trips you up” before you start.</b>' if g.get('issues') else ''
        fine = (f'Unofficial plain-language version of {src["name"]}' + (f' ({src["revision"]})' if src.get('revision') else '')
                + '. If the two disagree, check the original' + (f' or contact the maker: {src["support"]}' if src.get('support') else '') + '.')
        return ('<div class="page">'
                f'<div style="border-bottom:6px solid {INK};padding-bottom:12px"><div style="font-size:17px;font-weight:700;color:{self.acc}">{e(g.get("subtitle", ""))}</div>'
                f'<h1 class="cond" style="margin-top:4px;font-size:62px;line-height:1;text-transform:uppercase">{e(g["title"])}</h1>'
                f'<div style="font-size:19px;margin-top:8px">{e(g.get("tagline", ""))}</div></div>'
                f'<div style="display:flex;gap:24px">{pic}<div style="flex:1;min-width:0">{phase_rows}</div></div>'
                f'<div class="soft"><b>How to read a step:</b> gather the parts in the shaded rows, pick up the tool in the tag, follow the bullets, tick the box by the title.{has_issues}</div>'
                f'<div style="margin-top:auto;font-size:13px;line-height:1.45;color:{MUTE}">{e(fine)}</div></div>')

    def render(self, pages):
        total = len(pages) + 1
        out = [self.cover(pages)]
        for num, p in enumerate(pages, 2):
            if p['group'] == 'steps':
                names = [ph['name'] for b in p['blocks'] for ph in self.g['phases'] if b['step']['n'] in ph['steps']]
                title = ' → '.join(dict.fromkeys(names))
            else:
                title = p['blocks'][0]['title']
            doc = self.g.get('doc_id', '')
            out.append(f'<div class="page"><div class="hdr"><b class="cond">{e(title)}</b><span>{e(doc + " · " if doc else "")}page {num} of {total}</span></div>'
                       + ''.join(b['html'] for b in p['blocks']) + '</div>')
        return ''.join(out)


CHECK_JS = '''pad => [...document.querySelectorAll('.page')].map((p, i) => {
  const r = p.getBoundingClientRect(), bad = [], small = [];
  const spill = [...p.querySelectorAll('*')].find(el => { const b = el.getBoundingClientRect();
    return b.width && (b.bottom > r.bottom - pad + 1.5 || b.right > r.right - pad + 1.5); });
  if (spill) bad.push('content spills past the margin (' + (spill.className || spill.tagName) + ')');
  for (const el of p.querySelectorAll('.left, .step'))
    if (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)
      bad.push('text is cut off' + (el.dataset.step ? ' in step ' + el.dataset.step : ''));
  for (const img of p.querySelectorAll('img.dia')) {
    const s = Math.min(img.clientWidth / img.naturalWidth, img.clientHeight / img.naturalHeight);
    const long = Math.max(img.naturalWidth, img.naturalHeight) * s;
    if (long < 170) small.push(img.dataset.name + ' prints only ' + Math.round(long) + 'px');
    if (s > 1.7) small.push(img.dataset.name + ' is enlarged ' + s.toFixed(1) + 'x and may blur');
  }
  return {page: i + 1, bad: [...new Set(bad)], small};
})'''


def contact_sheets(shots, dest):
    for n in range(0, len(shots), 6):
        sheet = Image.new('RGB', (1560, 1360), (120, 120, 120))
        for j, path in enumerate(shots[n:n + 6]):
            im = Image.open(path).convert('RGB')
            im.thumbnail((500, 660), Image.LANCZOS)
            sheet.paste(im, ((j % 3) * 520 + 10, (j // 3) * 680 + 10))
        sheet.save(dest / f'sheet-{n // 6 + 1}.png', optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('guide', type=Path)
    ap.add_argument('images', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--manifest', type=Path, required=True, help='manifest.json written by pages.py')
    ap.add_argument('--paper', choices=PAPER, default='letter')
    a = ap.parse_args()
    g = json.loads(a.guide.read_text(encoding='utf-8'))
    errs = validate(g, a.images)
    if errs:
        sys.exit('guide.json problems:\n  ' + '\n  '.join(errs))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit('Playwright is required: pip install playwright && playwright install chromium')

    guide = Guide(g, a.images, a.paper)
    preview = a.out / 'preview'
    preview.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': guide.w, 'height': guide.h})
        page.route(re.compile(r'^https?://'), lambda route: route.abort())
        pages, problems = guide.layout(page)
        markup = guide.render(pages)
        guide.settle(page, markup)
        report = page.evaluate(CHECK_JS, PAD)
        (a.out / 'guide.html').write_text(guide.shell(markup), encoding='utf-8')
        shots = []
        for i, el in enumerate(page.query_selector_all('.page'), 1):
            shots.append(preview / f'page-{i:02d}.png')
            el.screenshot(path=str(shots[-1]))
        page.pdf(path=str(a.out / 'guide.pdf'), print_background=True, prefer_css_page_size=True)
        browser.close()
    contact_sheets(shots, preview)

    from pypdf import PdfReader
    printed = len(PdfReader(str(a.out / 'guide.pdf')).pages)
    if printed != len(report):
        problems.append(f'PDF has {printed} pages but the layout has {len(report)}')
    problems += [f'page {r["page"]}: {m}' for r in report for m in r['bad']]

    total = json.loads(a.manifest.read_text())['pages']
    seen = page_set(g['non_step_pages']) | {n for s in g['steps'] for n in s['source_pages']}
    missing, extra = sorted(set(range(1, total + 1)) - seen), sorted(seen - set(range(1, total + 1)))
    if missing:
        problems.append(f'manual pages not in any step or in non_step_pages: {missing}')
    if extra:
        problems.append(f'page numbers the manual does not have: {extra}')
    for tr in g.get('trackers', []):
        got = sum(i['add'] for i in tr['items'])
        if got != tr['total']:
            problems.append(f'tracker "{tr["title"]}": items add to {got}, total says {tr["total"]}')

    print(f'{printed} pages -> {a.out / "guide.pdf"} ({(a.out / "guide.pdf").stat().st_size / 1e6:.1f} MB)')
    print('\nPARTS vs STEPS (findings to report to the user, not build errors):')
    odd = [t for t in guide.tally.values() if t['listed'] != t['used']]
    for t in odd:
        short = f', runs short at step {t["short_at"]}' if t['short_at'] else ''
        print(f'  {t["name"]}: listed {t["listed"]}, steps use {t["used"]}{short}')
    if not odd:
        print('  all counts match' if guide.tally else '  no hardware list in guide.json')
    small = [f'page {r["page"]}: {m}' for r in report for m in r['small']]
    if small:
        print('\nLOOK AT THESE DIAGRAMS:\n  ' + '\n  '.join(small))
    bare = [s['n'] for s in g['steps'] if not s['images']]
    if bare:
        print(f'\nSteps with no diagram: {bare}')
    if problems:
        print('\nNOT READY:\n  ' + '\n  '.join(problems))
        sys.exit(1)
    print(f'\nLayout checks passed. Now look at {preview}/sheet-*.png: the checks cannot tell if a diagram is the wrong one.')


if __name__ == '__main__':
    main()
