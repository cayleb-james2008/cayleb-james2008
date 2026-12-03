---
name: plain-assembly-guide
description: Use when someone has an assembly, installation or setup manual that is hard to follow (a PDF, scans, or photos of the pages) and wants it simplified, made visual, or turned into step-by-step instructions for the people doing the job, including when they only say the instructions are confusing, vague, a mess, or way too long.
---

# Plain assembly guide

Turn a bad manual into a printable guide: numbered steps with a checkbox, the parts and quantity to grab, the tool, short actions, cleaned-up diagrams, and a page listing where the manual is wrong or unclear.

**Core principle: change the presentation, never the facts.** Someone will drill, cut or lift glass based on this. Every number, tool and picture must trace back to a manual page, and anything you added must say it is yours.

## Quick reference

Scripts live in this skill's `scripts/` folder. `WORK` and `OUT` are new folders outside the skill. `-I` keeps Python from importing anything planted next to a downloaded file.

| Step | Command | Then look at |
|---|---|---|
| Render | `python3 -I scripts/pages.py MANUAL.pdf WORK` (or a folder of photos) | `WORK/sheets/` |
| Crop | `python3 -I scripts/crop.py crops.json WORK/pages WORK/img` | `_review-*`, `_flagged-*` |
| Build | `python3 -I scripts/build.py guide.json WORK/img OUT --manifest WORK/manifest.json` (`--paper a4` outside the US) | `OUT/preview/sheet-*` |

Both JSON files are described in [references/format.md](references/format.md). Read it before writing them.

Needs Python with Pillow, numpy, pypdf and Playwright with Chromium, plus poppler (`pdftoppm`) or pypdfium2. Install what is missing before starting.

## Workflow

1. **Render, then read every page as a picture.** Many manuals are scans or drawings whose text layer is missing or garbled, so extracted text cannot be trusted. Start with the sheets; open the full page wherever there are quantities, dimensions, arrows, or left and right parts.
2. **Write `guide.json` while reading.** Keep the manual's order. One step per physical action group; split a step that needs more than about five bullets. Every manual page goes into a step's `source_pages` or into `non_step_pages`; the build fails otherwise, which is how skipped pages get caught.
3. **Crop.** Take box coordinates from the `grid/` images. Check `_review` for the wrong or missing drawing and `_flagged` for boxes that were grown or are still cutting a line.
4. **Build.** Fix everything under `NOT READY`. The `PARTS vs STEPS` list is a finding about the manual: first re-check your own counts against those pages, then put real shortages and never-used parts into `issues`, and warn at the step where a part runs out.
5. **Verify words against drawings.** After the build, go step by step with the source page open next to your bullets: counts, direction, left or right, which tool, and any small action drawn in a corner. Do this as a separate pass, not from memory of step 2.
6. **Look at the finished pages.** The layout checks catch clipped text, not a wrong picture under a right caption.

## Writing the steps

- Start each bullet with the verb. One action each, plain words, the manual's own part names and numbers.
- `do` and `warn` hold only what the manual shows or gets wrong. Your advice goes in `tip` or `before_you_start`, which print as not from the maker.
- When the manual contradicts itself, show both versions, say which you would try and why, and mark it "likely". Do not pick one silently.
- Unknown stays unknown. A dimension with no unit or no dimension line is reported that way, not filled in.
- Cutting, drilling and anything else that cannot be undone gets a plain warning to confirm first.
- Add a `check` or `trackers` entry where a count can be confirmed (fasteners locked so far).

## Where manuals hide trouble

Check each of these and list what you find in `issues`:

- Steps use more of a part than the parts list gives, or a listed part or tool never appears
- The tool named does not fit the fastener drawn
- The same part gets different tools in different steps
- Several fasteners listed with no hint which hole takes which
- Units that look wrong (a foot mark on what must be inches), numbers floating with no dimension line, odd notation
- Mirrored parts that are easy to swap

## Common mistakes

| Mistake | What to do instead |
|---|---|
| A caption drops a small action drawn in the last picture (trim a tab, peel a film) | Step 5: reread the page for every caption |
| Your own tip sits among the maker's instructions | Move it to `tip` |
| A crop slices the end off a part | Read `_flagged`; widen the box, or `erase` the neighbour |
| A shortage or leftover count typed by hand | Use the build's tally |
| Saying the guide is checked when only the build ran | Name what you looked at and what you could not verify |

## Handing it over

- Deliver `OUT/guide.pdf`. It is already marked as an unofficial version that defers to the original.
- Say in a few lines: page count, the manual's problems you found, anything inferred, and that it has not been tried on the physical product.
- The drawings belong to the manufacturer. The guide is for the people doing the job; before it or any cropped diagram goes somewhere public (a repo, a portfolio, a website), tell the user that and let them decide.
