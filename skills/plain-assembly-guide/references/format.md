# File formats

Two JSON files, both written by you. Keep them in the working folder, not in the skill.

## crops.json

```json
{
  "accent": "#D64C08",
  "crops": [
    {"name": "s01", "page": 7, "box": [0.09, 0.55, 0.90, 0.86]},
    {"name": "s09", "page": 18, "box": [0.19, 0.15, 0.86, 0.91], "erase": [[0.09, 0.86, 0.33, 0.95]]},
    {"name": "box9", "page": 5, "box": [0.39, 0.55, 0.83, 0.75], "grow": false, "wipe": [[0.8, 0, 1, 0.1]]},
    {"name": "cover", "page": 1, "box": [0.10, 0.17, 0.84, 0.73], "style": "raw", "max": 700}
  ]
}
```

| Key | Meaning |
|---|---|
| `page` | PDF page number (1-based), not the number printed on the page |
| `box` | `[left, top, right, bottom]` as fractions of the page. Read them off `grid/p-NNN.png` |
| `erase` | Page areas to blank before cutting: tool icons, headers, a neighbouring drawing |
| `wipe` | Areas to blank on the finished crop (fractions of the crop) for leftover specks |
| `grow` | Default true: the box stretches so no line is sliced. Set false where drawings touch |
| `style` | `lineart` (default) darkens faint lines and recolors colored marks. `raw` for photos |
| `max` | Longest side in pixels. 900 for step diagrams, 200 to 260 for part and tool icons |

## guide.json

```json
{
  "title": "Shelf unit, plain English",
  "subtitle": "Maker and model",
  "doc_id": "MODEL-123",
  "tagline": "The 20-page manual as 8 steps.",
  "accent": "#B03F00",
  "cover_image": "cover",
  "source": {"name": "the maker's assembly instructions", "revision": "Rev 2", "support": "phone or URL as printed"},
  "non_step_pages": ["1-4", 20],
  "hardware": {"cam": {"name": "Cam lock", "listed": 26, "image": "hw_cam"}},
  "tools": {
    "PH2": {"name": "PH2 Phillips", "color": "#111418", "image": "tl_ph2"},
    "H6": {"name": "H6 hex key", "color": "#FFCC33", "text": "#111418"},
    "H3?": {"name": "H3 hex (likely)", "color": "#1F5E99", "list": false}
  },
  "boxes": [{"label": "1 · Roof", "image": "box1"}],
  "before_you_start": ["Your own advice. Printed as yours, not the maker's."],
  "issues": [{"title": "Silver screws come up short", "text": "Steps 3 and 7 need 55. The list says 52."}],
  "trackers": [{"title": "Cam locks: all 26", "total": 26,
                "items": [{"step": 5, "label": "left wall", "add": 8}, {"step": 9, "label": "the rest", "add": 18}]}],
  "phases": [{"name": "The base", "steps": [1, 2]}],
  "steps": [
    {"n": 1, "title": "Level the base", "source_pages": [7], "parts": [], "tools": ["PH2"], "images": ["s01"],
     "do": ["Set the base near its final spot.", "Turn the feet until it reads level."],
     "warn": "Something wrong or unclear in the manual that bites here.",
     "tip": "Your advice. Printed with 'not in manual'.",
     "check": "8 of 26 cams locked",
     "optional": false}
  ],
  "final_image": "done",
  "final_checks": ["Sits level, no rocking"],
  "leftovers_note": "A small spares bag is extra."
}
```

Required: `title`, `source`, `phases`, `steps`, `non_step_pages`, and on every step `n`, `title`, `source_pages`, `do`, `parts`, `tools`, `images`. Everything else is optional; leave out what the manual does not have.

- `parts` is `[["cam", 8], ["bolt", 4]]`, keys from `hardware`.
- `listed` is the quantity the manual's parts list gives. Use `null` if it gives none.
- All text is printed literally; no HTML or Markdown.
- `size`: layout picks half or full page by itself. Set `"full"` to give a detailed drawing a whole page. Order of images is the reading order.
- `page_label` overrides the printed "manual p." reference if the printed page numbers differ from PDF page numbers (for example `"p.4A"`).
