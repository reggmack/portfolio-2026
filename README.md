# Reginald McDonald — portfolio site

Plain HTML + CSS + a little JS, built from the Figma file "Portfolio" (file key `Dc8DtWlfLCWJB50zBwasYh`).
One HTML document per page serves both designed sizes: desktop (1440) and mobile (390), with one
breakpoint at 768px and fluid sizing in between.

## Pages

| File | Figma desktop / mobile frame |
|---|---|
| `index.html` | Home — Desktop `1:10` / Home — Mobile `19:5016` |
| `resume.html` | Resume — Desktop `9:37` / Mobile `19:5733` |
| `work/medicaid-portal-audits.html` | `14:864` / `19:5898` |
| `work/meta-design-system.html` | `14:1144` / `19:6178` |
| `work/hyatt-customer-journey.html` | `14:1405` / `19:6439` |
| `work/cvs-accessibility-qa.html` | `14:2748` / `19:6798` |
| `work/hilton-accessibility-program.html` | `14:1764` / `19:7050` |
| `work/ai-code-accessibility-audit.html` | `14:2249` / `19:7294` |
| `work/hilton-monitoring-plan.html` | `14:3184` / `19:7513` |

The certificate, diploma and badge dialogs (`<dialog>`) are on Home and Resume. The mobile menu is on every page.

## How it's built

The pages are **generated** — don't hand-edit `*.html` or `assets/css/generated.css`.

1. In the Figma tab in Chrome, run `Desktop\RegRez\Portfolio-Tools\figma-export.js` in the console
   (it doesn't use the Figma MCP quota). Put the downloads in `figma-export/`.
2. `python -I -X utf8 tools/build.py`

`tools/build.py` pairs each desktop frame with its mobile frame layer by layer. Desktop styles are the
base, and mobile differences go in `@media (max-width: 767.98px)`. Semantics come from the A11y
annotation layers (heading levels) and the yellow build notes (skip link, landmarks, lists, `<dl>`,
`<ol>`, `<figure>`, real `<table>`s in scroll regions, dialogs, menu).

Hand-written files: `assets/css/base.css` (reset, focus ring, hover/pressed states from the
"Interaction states" sheet, dialogs, menu) and `assets/js/site.js` (dialogs, menu, table scroll hint).

### Checking against Figma

- `FIGMA_DEBUG=1 python -I -X utf8 tools/build.py`: debug build that tags elements with their Figma layer IDs.
- `tools/measure.sh <page> <1440|390> <d|m> <frame id>`: lists layers whose rendered box differs from Figma by more than 3px.
- `tools/shoot.sh <page> <width> <height> <out.png>` and `tools/cmp.sh`: full-page screenshots and side-by-side comparisons with the Figma shots.

- `node --experimental-websocket tools/layoutcheck.mjs <page>`: checks 13 widths (1440 down to 320) for sideways scrolling,
  text running out of its box, and space between project cards when hovered/focused (WCAG 1.4.10 reflow).
- `node --experimental-websocket tools/keytest.mjs <page> <dialog id>`: real Tab / Shift+Tab / Escape presses in a dialog.
- `node --experimental-websocket tools/why.mjs <page> <width> "<text>" | --widest`: explains an overflow (box chain).
- `node --experimental-websocket tools/axtree.mjs <page> "<css selector>"`: what Chrome exposes to screen readers (role, name, states).
- `node --experimental-websocket tools/focusshot.mjs <page> "<text>" <out.png> [width]`: Tabs to an element and screenshots its focus ring.

Rebuild without `FIGMA_DEBUG` before publishing.

The local `figma-export/figma-tree.json` also carries the Figma edits from 2026-11-29 (case-study grid gap 48,
mobile row gap 48, "How I work" titles that wrap), so it matches the Figma file without a re-export.

## Deploy (GitHub Pages)

Push the folder to a repo, then Settings → Pages → deploy from the branch root. `.nojekyll` is included.

`RMCResume.pdf` is the file behind the Resume page's Download PDF button (`RESUME_PDF` in `tools/build.py`). It is
exported from `Desktop\RegRez\RegRez-Nov26\RMCResume-Nov26-web.docx`, a copy of the resume without the phone
number, with a document title and alt text on the certification icons.

`SITE_URL` in `tools/build.py` (used for canonical and `og:` URLs) is `https://reggmack.github.io/portfolio-2026/`. Change it
if the site lives at a different address, then rebuild.

`figma-export/` (about 30 MB) is git-ignored: it stays on your computer for rebuilding and is never pushed.
