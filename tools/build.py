"""Build the portfolio site from the Figma export.

    python -I -X utf8 tools/build.py

Reads  figma-export/figma-tree.json  (made by figma-export.js in the Figma tab)
Writes index.html, resume.html, work/*.html and assets/css/generated.css

Each page is generated from its desktop frame. The matching mobile (390) frame
is paired with it node by node, and every difference becomes a rule inside
@media (max-width: 767.98px). So both sizes share one HTML document, as the
"Build notes - Responsive & mobile" frame asks.

Semantics come from the A11y annotation layers (heading levels) and the
yellow build notes (landmarks, lists, dialogs, tables, figure, dl, ol).
Hand-written styles (reset, focus, hover/pressed states, dialogs, menu)
live in assets/css/base.css.
"""
import base64
import difflib
import html
import json
import os
import re
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORT = os.path.join(ROOT, 'figma-export')
TREE = json.load(open(os.path.join(EXPORT, 'figma-tree.json'), encoding='utf8'))
FRAMES = {f['tree']['id']: f for f in TREE['frames']}
BY_NAME = {f['tree']['name']: f['tree'] for f in TREE['frames']}

# ---------------------------------------------------------------- site map
PAGES = [
    # desktop, mobile, file, annotations, <title>, meta description
    ('1:10', '19:5016', 'index.html', '17:3891',
     'Reginald McDonald | Accessibility & UX Designer',
     'Portfolio of Reginald McDonald, UI/UX designer and accessibility specialist with 9+ years in digital accessibility. CPWA, WAS, CPACC and DHS Trusted Tester.'),
    ('9:37', '19:5733', 'resume.html', '17:4044',
     'Resume | Reginald McDonald',
     'Resume of Reginald McDonald, accessibility contractor and UI/UX designer, with roles at Meta (via Level Access), Hyatt, CVS, Hilton and Prime Therapeutics.'),
    ('14:864', '19:5898', 'work/medicaid-portal-audits.html', '17:4163',
     'Medicaid Portal Accessibility Audits | Reginald McDonald',
     'Case study: full-cycle manual accessibility audits for state Medicaid portals, from testing scope to remediation validation, with VPATs and ACRs.'),
    ('14:1144', '19:6178', 'work/meta-design-system.html', '17:4246',
     'Meta Design System Accessibility | Reginald McDonald',
     'Case study: making Meta Design System components and patterns accessible and compliant, and preparing teams for the European Accessibility Act.'),
    ('14:1405', '19:6439', 'work/hyatt-customer-journey.html', '17:4329',
     'Hyatt Customer Journey Compliance | Reginald McDonald',
     'Case study: embedding accessibility across every step of Hyatt’s customer journey and working through compliance during a high-visibility lawsuit.'),
    ('14:2748', '19:6798', 'work/cvs-accessibility-qa.html', '17:4578',
     'CVS Accessibility in QA | Reginald McDonald',
     'Case study: equipping CVS engineering QA teams with accessibility acceptance criteria for manual and automated testing of websites and apps.'),
    ('14:1764', '19:7050', 'work/hilton-accessibility-program.html', '17:4412',
     'Hilton Enterprise Accessibility Program | Reginald McDonald',
     'Case study: overseeing Hilton’s enterprise accessibility compliance and monitoring program and contributing front-end code solutions.'),
    ('14:2249', '19:7294', 'work/ai-code-accessibility-audit.html', '17:4495',
     'AI-Generated Code Accessibility Audit | Reginald McDonald',
     'Case study: auditing a dialog Google Gemini built from a one-line prompt, documenting where it got accessibility wrong, and fixing it in code.'),
    ('14:3184', '19:7513', 'work/hilton-monitoring-plan.html', '17:4661',
     'Hilton Compliance & Monitoring Plan | Reginald McDonald',
     'A five-step plan for auditing, fixing and monitoring accessibility across Hilton’s product teams, with monthly scans and reporting up to executives.'),
]
MENU_ID = '19:8081'

# Mockups in the work samples are drawings of UI. Where a sample shows the *fixed* version,
# expose the controls the way the fix describes (desktop layer IDs; mobile twins are paired).
MOCKUP_GROUPS = {
    # CVS "AFTER" card: the time slots are a radio group labelled "Time"; 9:20 is picked, Full is unavailable
    '14:2830': {'label': '14:2840', 'role': 'radiogroup',
                'members': ['14:2841', '14:2842', '14:2843', '14:2844', '14:2845',
                            '14:2846', '14:2847', '14:2848', '14:2849']},
}
MOCKUP_ROLES = {
    '14:2842': {'role': 'radio', 'aria-checked': 'false'},
    '14:2845': {'role': 'radio', 'aria-checked': 'true'},
    '14:2847': {'role': 'radio', 'aria-checked': 'false'},
    '14:2849': {'role': 'radio', 'aria-checked': 'false', 'aria-disabled': 'true'},
}
MOCKUP_DECOR = {'14:2841', '14:2843', '14:2844', '14:2846', '14:2848'}
SITE_URL = 'https://reggmack.github.io/portfolio-2026/'
RESUME_PDF = 'RMCResume.pdf'   # Download PDF buttons on the Resume page

# frame name (desktop or mobile) -> page file
PAGE_OF = {}
for d, m, f, *_ in PAGES:
    PAGE_OF[FRAMES[d]['tree']['name']] = f
    PAGE_OF[FRAMES[m]['tree']['name']] = f

IMAGES = {
    '8bf15b7136': 'thumb-medicaid.png', 'fe91b5187b': 'thumb-meta.png',
    'ffca0a355c': 'thumb-hyatt.png', '047a4ba764': 'thumb-cvs.png',
    '0168607c30': 'thumb-hilton.png', 'c9cdd516e1': 'thumb-ai-audit.png',
    'f9af60fed7': 'thumb-hilton-plan.png', '47fa9c144d': 'cpwa.png',
    'ec478706ef': 'thumb-ai-audit.png',   # AI audit preview, refreshed in Figma 2026-11-29 (old: c9cdd516e1)
    '064848663f': 'was.png', '86ca991990': 'cpacc.png',
    '1ff0d0c96f': 'trusted-tester.png', 'f7fabfc7e4': 'badge-ms-70-480.png',
    'a1ae645f16': 'diploma-2011-web-development.png',
    '5615447d9b': 'diploma-2010-web-design.png',
    '68bc12528b': 'diploma-2005-computer-networking.png',
    '8b3ad01c0c': 'diploma-2003-graphic-design.png',
    '2f43768642': 'gemini-output.png',
}
def image_file(h):
    """File for an image fill. Images not in IMAGES (e.g. a refreshed preview in a new export)
    are written from the export as assets/img/fig-<hash>.png instead of failing the build."""
    if h in IMAGES:
        return IMAGES[h]
    full = next(k for k in TREE['images'] if k.startswith(h))
    raw = base64.b64decode(TREE['images'][full])
    name = 'fig-%s.%s' % (h, 'png' if raw[:8] == bytes([137, 80, 78, 71, 13, 10, 26, 10]) else 'jpg')
    path = os.path.join(ROOT, 'assets', 'img', name)
    if not os.path.exists(path):
        open(path, 'wb').write(raw)
    return name

IMG_SIZE = {}
for h, b in TREE['images'].items():
    import base64
    raw = base64.b64decode(b[:64])
    IMG_SIZE[h[:10]] = struct.unpack('>II', raw[16:24])

# Text with no prototype link that still has to be a link (from the build notes)
TEXT_LINKS = {
    'Case studies': 'home#work', 'About': 'home#about', 'Contact': 'home#contact',
    'View case studies': 'home#work', 'Get in touch': 'home#contact',
    'Resume': 'resume.html', '← Back to case studies': 'home#work',
}
SECTION_IDS = {'Selected Work': 'work', 'About': 'about'}

# ---------------------------------------------------------------- helpers
def esc(s):
    return html.escape(s, quote=True)

def num(v):
    v = round(v, 3)
    return ('%g' % v)

def px(v):
    return '0' if abs(v) < 0.005 else num(v) + 'px'

def rem(v):
    return ('%g' % round(v / 16, 5)) + 'rem'

def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')

def kids(n):
    return [c for c in n.get('children', []) if not c.get('hidden')]

def texts_in(n):
    if n['type'] == 'TEXT':
        return [n]
    out = []
    for c in kids(n):
        out += texts_in(c)
    return out

def has_image(n):
    return isinstance(n.get('fills'), list) and any(
        f['type'] == 'IMAGE' and f.get('visible', True) for f in n['fills'])

def solid(paint):
    c = paint['color']
    op = paint.get('opacity', 1)
    if op is None or op >= 0.999:
        return c
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    return 'rgba(%d,%d,%d,%s)' % (r, g, b, num(op))

def rgba(lst):
    r, g, b, a = lst
    return 'rgba(%d,%d,%d,%s)' % (round(r * 255), round(g * 255), round(b * 255), num(a))

def alt_of(n):
    for a in n.get('annotations') or []:
        a = str(a)
        if a.startswith('Alt text:'):
            v = a[len('Alt text:'):].strip()
            if v.startswith('alt=""'):
                return ''
            return v.strip('“”"')
    return None

WEIGHT = {'Regular': 400, 'Medium': 500, 'Semi Bold': 600, 'Bold': 700}

def font_css(seg):
    fam, _, style = seg['font'].partition(' ')
    if seg['font'].startswith('Roboto Mono'):
        fam, style = 'Roboto Mono', seg['font'][len('Roboto Mono '):]
    st = {
        'font-family': 'var(--mono)' if fam == 'Roboto Mono' else 'var(--sans)',
        'font-weight': str(WEIGHT.get(style, 400)),
        'font-size': rem(seg['size']),
    }
    lh = seg['lh']
    if lh == 'auto':
        st['line-height'] = 'normal'
    elif lh.endswith('%'):
        st['line-height'] = num(float(lh[:-1]) / 100)
    else:
        st['line-height'] = num(float(lh[:-2]) / seg['size'])
    ls = seg['ls']
    v = float(re.sub(r'[^\d.\-]', '', ls) or 0)
    if v:
        st['letter-spacing'] = (num(v / 100) + 'em') if ls.endswith('%') else px(v)
    col = (seg.get('color') or '').split(',')[0]
    if col:
        st['color'] = col
    if seg.get('case') == 'UPPER':
        st['text-transform'] = 'uppercase'
    if seg.get('deco') == 'UNDERLINE':
        st['text-decoration'] = 'underline'
    elif seg.get('deco') == 'STRIKETHROUGH':
        st['text-decoration'] = 'line-through'
    return st

# ---------------------------------------------------------------- CSS of one node
MAIN = {'MIN': 'flex-start', 'CENTER': 'center', 'MAX': 'flex-end', 'SPACE_BETWEEN': 'space-between'}
CROSS = {'MIN': 'flex-start', 'CENTER': 'center', 'MAX': 'flex-end', 'BASELINE': 'baseline'}

def is_section(n, p):
    return p is not None and p.get('_root')

def node_css(n, p, bp):
    """CSS declarations for node n inside parent p at breakpoint bp ('d' or 'm')."""
    s = {}
    t = n['type']
    is_text = t == 'TEXT'
    img = has_image(n)
    # ---- own layout
    if n.get('layout') and not is_text:
        s['display'] = 'flex'
        s['flex-direction'] = 'row' if n['layout'] == 'HORIZONTAL' else 'column'
        if n.get('wrap') == 'WRAP':
            s['flex-wrap'] = 'wrap'
        if n.get('wrap') == 'WRAP' and n['main'] == 'SPACE_BETWEEN':
            rg = wrap_row_gap(n)
            if rg:
                s['gap'] = '%s 0' % px(rg)
        elif n.get('wrap') == 'WRAP':
            rg = wrap_row_gap(n)
            if rg is not None and abs(rg - n['gap']) > 0.5:
                s['gap'] = '%s %s' % (px(rg), px(n['gap']))
            elif n['gap']:
                s['gap'] = px(n['gap'])
        elif n['gap'] and n['main'] != 'SPACE_BETWEEN':
            s['gap'] = px(n['gap'])
        pt, pr, pb, pl = n['pad']
        if n.get('_gutter') and bp == 'd':
            s['padding'] = '%s var(--pad-x) %s' % (px(pt), px(pb))
        elif any(n['pad']):
            s['padding'] = ' '.join(px(v) for v in (pt, pr, pb, pl))
        if n['main'] != 'MIN':
            s['justify-content'] = MAIN[n['main']]
        s['align-items'] = CROSS.get(n['cross'], 'flex-start')
    elif kids(n) and not is_text and not img:
        s['position'] = 'relative'
    if (n.get('layout') == 'HORIZONTAL' and n.get('wrap') != 'WRAP' and len(kids(n)) >= 4
            and not n.get('_table_row') and not is_card_row(n) and n['main'] != 'SPACE_BETWEEN'
            and all(k.get('sizeH') != 'FIXED' for k in kids(n))):
        s['flex-wrap'] = 'wrap'
        if n['gap']:
            s['gap'] = px(n['gap'])
    if bp == 'd' and is_two_column(n):
        s['flex-wrap'] = 'wrap'
        s['gap'] = '32px %s' % px(n['gap'])
    if bp == 'd' and is_card_row(n):
        for k in ('flex-direction', 'justify-content', 'flex-wrap'):
            s.pop(k, None)
        s['display'] = 'grid'
        # columns never narrower than 90% of the Figma card (max 240px), so the designed size keeps its column count
        s['grid-template-columns'] = 'repeat(auto-fit, minmax(%s, 1fr))' % px(min(240, int(kids(n)[0]['w'] * 0.9)))
        s['align-items'] = 'start' if n['cross'] == 'MIN' else 'stretch'
    # ---- size / position inside the parent
    W, H = n.get('w', 0), n.get('h', 0)
    sh, sv = n.get('sizeH'), n.get('sizeV')
    if p is None:
        pass
    elif p.get('layout'):
        horiz = p['layout'] == 'HORIZONTAL'
        pt, pr, pb, pl = p['pad']
        inner_w = p['w'] - pl - pr
        inner_h = p['h'] - pt - pb
        if horiz:
            if sh == 'FILL':
                s['flex'] = '1 1 0'
                s['min-width'] = '0'
            elif sh == 'FIXED' and p.get('wrap') == 'WRAP' and W > 120 and not img:
                # card in a wrapping grid: same number per row as in Figma, sharing the row width
                gap = p['gap']
                per_row = max(1, int((inner_w + gap) / (W + gap) + 0.02))   # how many fit, as in Figma
                if per_row * (W + gap) - gap >= inner_w * 0.9:
                    s['flex'] = '1 1 calc((100%% - %spx) / %d)' % (num((per_row - 1) * gap), per_row)
                else:
                    s['flex'] = '0 1 ' + px(W)   # cards don't fill the row in Figma: keep their width
                # never narrower than 85% of the Figma card (max 240px): fewer per row on small screens instead
                s['min-width'] = 'min(100%%, %s)' % px(min(240, W * 0.85))
            elif sh == 'FIXED':
                if W > 120 and not img:
                    s['flex'] = '0 1 ' + px(W)
                    s['min-width'] = '0'
                    if p.get('sizeH') == 'HUG':
                        s['width'] = px(W)
                else:
                    s['flex'] = '0 0 ' + px(W)
                    if img:
                        s['width'] = px(W)
            else:
                wrapping = p.get('wrap') == 'WRAP'
                s['flex'] = '0 1 auto' if (is_text or (kids(n) and not wrapping)) else '0 0 auto'
                if kids(n) and not is_text and not wrapping and has_fixed_desc(n):
                    s['min-width'] = '0'   # may shrink below its fixed-width child (which then wraps)
                if p.get('wrap') == 'WRAP' and not is_text:
                    s['max-width'] = '100%'
            if sv == 'FILL':
                s['align-self'] = 'stretch'
            elif sv == 'FIXED' and not is_text:
                if n.get('layout'):
                    s['min-height'] = px(H)
                elif not img:
                    s['height'] = px(H)
        else:
            if sh == 'FILL' or (-1.5 < W - inner_w < 4.5 and W > 40 and p.get('sizeH') != 'HUG'):
                if img:
                    s['width'] = '100%'
                else:
                    s['align-self'] = 'stretch'
            elif sh == 'FIXED':
                s['width'] = px(W)
                s['max-width'] = '100%'
            elif not is_text and kids(n):
                s['max-width'] = '100%'   # hug box: never wider than its parent (WCAG 1.4.10 reflow)
            if sv == 'FILL':
                s['flex'] = '1 1 0'
            elif sv == 'FIXED' and not is_text:
                if n.get('layout'):
                    s['min-height'] = px(H)
                elif not img:
                    s['height'] = px(H)
            s['flex-shrink'] = '0'
    else:
        # absolute positioning inside a frame without auto layout
        s['position'] = 'absolute'
        s['left'] = px(n['x'] - p['x'])
        s['top'] = px(n['y'] - p['y'])
        s['width'] = px(W)
        if not is_text and not img:
            s['height'] = px(H)
    if p is not None and bp == 'd' and is_card_row(p):
        for k in ('width', 'flex', 'max-width'):
            s.pop(k, None)
        s['min-width'] = '0'
    if p is not None and bp == 'd' and is_two_column(p):
        # wraps under its neighbour once it would get narrower than this
        s['min-width'] = 'min(100%%, %dpx)' % (320 if W >= 400 else min(int(W), 240))
        if W >= max(k['w'] for k in kids(p)):
            s['flex'] = '1 1 320px'   # the wider column fills what's left, so sub-pixel rounding can't force a wrap
    if img:
        h = next(f for f in n['fills'] if f['type'] == 'IMAGE')
        s['object-fit'] = 'contain' if h.get('scaleMode') == 'FIT' else 'cover'
        if h.get('scaleMode') == 'CROP':
            s['object-position'] = 'top'
        s['aspect-ratio'] = '%s / %s' % (num(W), num(H))
        s['height'] = 'auto'
        if s.get('position') == 'absolute':
            s['max-width'] = 'none'   # positioned images may overhang their frame, as in Figma
        s['display'] = 'block'
    # ---- paint (vectors are cropped images: no CSS paint)
    if t == 'VECTOR':
        return s
    fills = n.get('fills') if isinstance(n.get('fills'), list) else []
    if not is_text:
        bgs = [f for f in fills if f.get('visible', True) and f['type'] == 'SOLID']
        if bgs:
            s['background-color'] = solid(bgs[-1])
        grads = [f for f in fills if f.get('visible', True) and f['type'].startswith('GRADIENT')]
        if grads and grads[-1].get('stops'):
            st = grads[-1]['stops']
            s['background-image'] = 'linear-gradient(180deg, %s)' % ', '.join(
                '%s %s%%' % (rgba(x['color']), num(x['pos'] * 100)) for x in st)
    strokes = [f for f in n.get('strokes') or [] if f.get('visible', True) and f['type'] == 'SOLID']
    if strokes and not is_text:
        col = solid(strokes[-1])
        sw = n.get('strokeWeight')
        style = 'dashed' if n.get('dash') else 'solid'
        if isinstance(sw, dict):
            for side, key in (('top', 't'), ('right', 'r'), ('bottom', 'b'), ('left', 'l')):
                if sw.get(key):
                    s['border-' + side] = '%s %s %s' % (px(sw[key]), style, col)
        elif sw:
            s['border'] = '%s %s %s' % (px(sw), style, col)
    r = n.get('radius')
    if t == 'ELLIPSE':
        s['border-radius'] = '50%'
    elif isinstance(r, list):
        if any(r):
            s['border-radius'] = ' '.join(px(v) for v in r)
    elif r:
        s['border-radius'] = '999px' if r >= 500 else px(r)
    if n.get('opacity') is not None and n['opacity'] < 1:
        s['opacity'] = num(n['opacity'])
    sh_ = []
    for e in n.get('effects') or []:
        if e['type'] in ('DROP_SHADOW', 'INNER_SHADOW') and e.get('color'):
            o = e.get('offset') or {'x': 0, 'y': 0}
            sh_.append('%s%s %s %s %s %s' % ('inset ' if e['type'] == 'INNER_SHADOW' else '',
                                              px(o['x']), px(o['y']), px(e.get('radius') or 0),
                                              px(e.get('spread') or 0), rgba(e['color'])))
    if sh_:
        s['box-shadow'] = ', '.join(sh_)
    if n.get('overflow') == 'HORIZONTAL':
        s['overflow-x'] = 'auto'
    elif (n.get('clip') and not n.get('layout') and kids(n)) or (img and r):
        s['overflow'] = 'hidden'
    elif n.get('clip') and r and fill_touches_edge(n):
        s['overflow'] = 'clip'   # rounded corners clip the filled child, as Figma does
    if bp == 'm' and n.get('_order') is not None:
        s['order'] = str(n['_order'])
    if n.get('rotation'):
        s['transform'] = 'rotate(%sdeg)' % num(-n['rotation'])
    # ---- text
    if is_text:
        segs = n.get('segs') or []
        if segs:
            s.update(font_css(base_seg(n)))
        if not n['text'].strip():
            s['min-height'] = px(H)
        if segs and single_line(n) and p is not None and not p.get('layout'):
            s['white-space'] = 'nowrap'
        al = {'CENTER': 'center', 'RIGHT': 'right', 'JUSTIFIED': 'justify'}.get(n.get('align'))
        if al:
            s['text-align'] = al
    return s

def is_chip(p):
    """A pill/tag frame that hugs one text label: its text never wraps."""
    if not p or not p.get('layout') or p.get('sizeH') == 'FIXED' or p.get('_in_wrap'):
        return False   # chips in a wrapping list may wrap their text on very narrow screens
    ks = kids(p)
    painted = solid_bg(p) or p.get('strokes')
    return painted and len([k for k in ks if k['type'] == 'TEXT']) == 1 and len(ks) <= 2

def fill_touches_edge(n):
    """A child with a fill or image sits against the frame's edge (so it covers the rounded corner)."""
    sw = n.get('strokeWeight') if isinstance(n.get('strokeWeight'), (int, float)) else 0
    for c in kids(n):
        painted = has_image(c) or any(f.get('visible', True) and f['type'] == 'SOLID'
                                      for f in (c.get('fills') if isinstance(c.get('fills'), list) else []))
        if not painted or c['type'] == 'TEXT':
            continue
        tol = sw + 0.6
        if (c['x'] - n['x'] <= tol or c['y'] - n['y'] <= tol or
                n['x'] + n['w'] - c['x'] - c['w'] <= tol or n['y'] + n['h'] - c['y'] - c['h'] <= tol):
            return True
    return False

def has_fixed_desc(n):
    for c in kids(n):
        if c.get('sizeH') == 'FIXED' and c.get('w', 0) > 120 or has_fixed_desc(c):
            return True
    return False

def is_two_column(n):
    """A side-by-side pair of wide columns (title | body, main | sidebar)."""
    if n.get('layout') != 'HORIZONTAL' or n.get('wrap') == 'WRAP' or n['main'] == 'SPACE_BETWEEN':
        return False
    ks = kids(n)
    return len(ks) == 2 and all(k['w'] >= 300 for k in ks) and n['gap'] >= 40

def mark_wrap_children(n):
    if is_table(n):
        for r in kids(n):
            r['_table_row'] = True
    for c in n.get('children', []):
        if n.get('wrap') == 'WRAP':
            c['_in_wrap'] = True
        mark_wrap_children(c)

def is_card_row(n):
    """A horizontal row of 3+ same-width cards (pillars, certificate cards, summary strip, outcomes)."""
    if n.get('layout') != 'HORIZONTAL' or n.get('wrap') == 'WRAP':
        return False
    ks = kids(n)
    if len(ks) < 3 or any(k['type'] not in ('FRAME', 'INSTANCE') for k in ks):
        return False
    if any(abs(k['w'] - ks[0]['w']) > 2 or k['w'] < 200 for k in ks):
        return False
    return all(solid_bg(k) or k.get('strokes') for k in ks)

def single_line(n):
    g = base_seg(n)
    lh = g['lh']
    if lh == 'auto':
        line = g['size'] * 1.21
    elif lh.endswith('%'):
        line = g['size'] * float(lh[:-1]) / 100
    else:
        line = float(lh[:-2])
    return chr(10) not in n['text'] and n['h'] < line * 1.5

def wrap_row_gap(n):
    """Figma's counter-axis spacing is not in the export: derive it from child positions."""
    pos, size = ('y', 'h') if n['layout'] == 'HORIZONTAL' else ('x', 'w')
    items = sorted(kids(n), key=lambda c: c[pos])
    if not items:
        return None
    end = items[0][pos] + items[0][size]
    for c in items[1:]:
        if c[pos] >= end - 0.5:          # starts below everything in the first row
            return max(0, c[pos] - end)
        end = max(end, c[pos] + c[size])
    return None

def base_seg(n):
    segs = n['segs']
    return max(segs, key=lambda g: g['e'] - g['s'])

RESET = {'width': 'auto', 'height': 'auto', 'min-height': '0', 'max-width': 'none',
         'flex': '0 1 auto', 'flex-shrink': '1', 'align-self': 'auto', 'gap': '0',
         'padding': '0', 'position': 'static', 'left': 'auto', 'top': 'auto',
         'flex-wrap': 'nowrap', 'min-width': 'auto', 'border-radius': '0',
         'box-shadow': 'none', 'background-color': 'transparent', 'border': '0',
         'border-top': '0', 'border-right': '0', 'border-bottom': '0', 'border-left': '0',
         'justify-content': 'flex-start', 'opacity': '1', 'overflow': 'visible',
         'overflow-x': 'visible', 'text-align': 'left', 'letter-spacing': 'normal',
         'text-transform': 'none', 'text-decoration': 'none', 'transform': 'none',
         'aspect-ratio': 'auto', 'background-image': 'none', 'white-space': 'normal'}

def fluid_type(cd, cm):
    """Big type scales between the two designed sizes (clamp, per the build notes)."""
    fd, fm = cd.get('font-size'), cm.get('font-size')
    if not fd or not fm or fd == fm:
        return
    d = float(fd[:-3]) * 16
    m = float(fm[:-3]) * 16
    if d >= 28 and m < d:
        cd['font-size'] = 'clamp(%s, %svw, %s)' % (fm, num(d / 14.4), fd)

# ---------------------------------------------------------------- class registry
CLASSES = {}
CSS_RULES = []

def css_text(dct):
    return ';'.join('%s:%s' % kv for kv in dct.items())

def klass(cd, cm):
    """Shared class for one (desktop CSS, mobile CSS) pair."""
    if cm is None:
        mdiff = {}
    else:
        mdiff = {k: v for k, v in cm.items() if cd.get(k) != v}
        for k in cd:
            if k not in cm and k != 'font-size':
                mdiff[k] = RESET.get(k, 'initial')
            elif k == 'font-size' and k not in cm:
                mdiff[k] = 'inherit'
    key = (css_text(cd), css_text(mdiff))
    if key not in CLASSES:
        name = 'f%d' % (len(CLASSES) + 1)
        CLASSES[key] = name
        CSS_RULES.append((name, key[0], key[1]))
    return CLASSES[key]

# ---------------------------------------------------------------- tree pairing
def key_of(n):
    k = n['type'] + '|' + n['name']
    if n['type'] == 'TEXT':
        k += '|' + n['text'][:40]
    elif n['type'] != 'INSTANCE':
        ts = texts_in(n)
        k += '|' + (ts[0]['text'][:24] if ts else '')
    return k

def find_desc(n, key, depth=3):
    """Path from n down to a descendant with this key (for mobile-only wrappers)."""
    if depth == 0:
        return None
    for c in kids(n):
        if key_of(c) == key:
            return [c]
        sub = find_desc(c, key, depth - 1)
        if sub:
            return [c] + sub
    return None

def pair_children(dk, mk):
    """Align desktop and mobile children. Yields (d, m, kind)."""
    out = []
    sm = difflib.SequenceMatcher(None, [key_of(c) for c in dk], [key_of(c) for c in mk], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            for a, b in zip(dk[i1:i2], mk[j1:j2]):
                out.append((a, b, 'pair'))
            continue
        ds, ms = list(dk[i1:i2]), list(mk[j1:j2])
        # mobile wrapper around a desktop node (e.g. table scroll region)
        used_d = set()
        block = []
        for b in ms:
            hit = None
            for a in ds:
                if id(a) in used_d:
                    continue
                path = find_desc(b, key_of(a))
                if path:
                    hit = (a, path)
                    break
            if hit:
                used_d.add(id(hit[0]))
                block.append(('wrap', hit[0], b, hit[1]))
            else:
                block.append(('m', None, b, None))
        # same node moved (e.g. footer copyright): pair by key
        for a in ds:
            if id(a) in used_d:
                continue
            match = next((x for x in block if x[0] == 'm' and key_of(x[2]) == key_of(a)), None)
            if match:
                block[block.index(match)] = ('moved', a, match[2], None)
                a['_moved'] = True
            else:
                block.insert(sum(1 for x in block if x[0] == 'd'), ('d', a, None, None))
        for kind, a, b, path in block:
            if kind == 'wrap':
                out.append((a, b, ('wrap', path)))
            elif kind == 'moved':
                out.append((a, b, 'pair'))
            elif kind == 'm':
                out.append((None, b, 'm'))
            else:
                out.append((a, None, 'd'))
    # keep desktop DOM order; a moved node keeps its desktop slot
    return out

# ---------------------------------------------------------------- page context
class Page:
    def __init__(self, file, headings):
        self.file = file
        self.depth = file.count('/')
        self.headings = headings  # desktop text id -> level
        self.dialogs = []         # desktop dialog frame names used on this page
        self.ids = {}             # text id -> element id
        self.uid = 0
        self.figcaptions = set()

    def rel(self, target):
        """Relative URL from this page to a site path. 'home#x' -> index.html#x."""
        if target.startswith(('http', 'mailto:', '#')):
            return target
        anchor = ''
        if target.startswith('home'):
            anchor = target[4:]
            if self.file == 'index.html':
                return anchor or '#main'
            target = 'index.html'
        elif '#' in target:
            target, a = target.split('#', 1)
            anchor = '#' + a
        if self.file == target and not anchor:
            return '#main'
        return '../' * self.depth + target + anchor

    def new_id(self, base):
        self.uid += 1
        return '%s-%d' % (base, self.uid)

def heading_map(page_frame, ann_frame):
    """Read H1-H4 tags in the A11y annotation layer and map them to text layers."""
    labels = []
    def walk(n):
        if n['type'] == 'TEXT' and re.fullmatch(r'H[1-6]', n['text'].strip()):
            labels.append((int(n['text'].strip()[1]), n['x'], n['y'], n['h']))
        for c in kids(n):
            walk(c)
    walk(ann_frame)
    texts = []
    def walk2(n):
        if n['type'] == 'TEXT':
            texts.append(n)
        for c in kids(n):
            walk2(c)
    walk2(page_frame)
    out = {}
    for lvl, lx, ly, lh in labels:
        cy = ly + lh / 2
        best = None
        for t in texts:
            dx = t['x'] - lx
            if 0 < dx < 90 and t['y'] - 14 <= cy <= t['y'] + t['h'] + 6:
                score = dx + abs(t['y'] - ly) * 0.2
                if best is None or score < best[0]:
                    best = (score, t)
        if best:
            out[best[1]['id']] = lvl
    return out

# ---------------------------------------------------------------- text rendering
ARROW_END = re.compile(r'(\s*[→↗›])$')
ARROW_START = re.compile(r'^([←‹]\s*)')

def text_html(n, page, linked=True):
    """Inner HTML of a text layer: styled runs, links, line breaks, decorative arrows."""
    base = font_css(base_seg(n))
    out = []
    for g in n['segs']:
        chunk = n['text'][g['s']:g['e']]
        h = esc(chunk).replace('\n', '<br>')
        diff = {k: v for k, v in font_css(g).items() if base.get(k) != v}
        if diff:
            h = '<span style="%s">%s</span>' % (css_text(diff), h)
        link = g.get('link')
        if link and linked:
            href = link if isinstance(link, str) else ''
            if href:
                h = link_open(href, page) + h + '</a>'
        out.append(h)
    s = ''.join(out)
    s = ARROW_END.sub(lambda m: '<span aria-hidden="true">%s</span>' % m.group(1), s)
    s = ARROW_START.sub(lambda m: '<span aria-hidden="true">%s</span>' % m.group(1), s)
    return s

def new_tab(href):
    return href.startswith('http')

def link_open(href, page, cls=None, extra=''):
    attrs = ' href="%s"' % esc(page.rel(href))
    if cls:
        attrs += ' class="%s"' % cls
    if new_tab(href):
        attrs += ' target="_blank" rel="noopener"'
    return '<a%s%s>' % (attrs, extra)

NEWTAB_NOTE = '<span class="visually-hidden"> (opens in new tab)</span>'

# ---------------------------------------------------------------- actions
def action_of(n):
    for r in n.get('reactions') or []:
        for a in r['actions']:
            if a['type'] == 'URL' and a.get('url'):
                return ('url', a['url'])
            if a['type'] == 'CLOSE':
                return ('close', None)
            if a['type'] == 'NODE' and a.get('dest'):
                dest = name_of_id(a['dest'])
                if a.get('nav') == 'OVERLAY':
                    return ('dialog', dest)
                if dest in PAGE_OF:
                    return ('page', PAGE_OF[dest])
    return None

_NAMES = {}
def name_of_id(i):
    if not _NAMES:
        def walk(n):
            _NAMES[n['id']] = n['name']
            for c in n.get('children', []):
                walk(c)
        for f in TREE['frames']:
            walk(f['tree'])
    return _NAMES.get(i)

def dialog_dom_id(name):
    return 'dlg-' + slug(name.replace(' — Mobile', ''))

# ---------------------------------------------------------------- table detection
def is_table(n):
    if not n or n['type'] != 'FRAME' or n.get('layout') != 'VERTICAL':
        return False
    rows = kids(n)
    if len(rows) < 2 or any(r.get('layout') != 'HORIZONTAL' for r in rows):
        return False
    k = len(kids(rows[0]))
    if k < 2:
        return False
    w0 = [c['w'] for c in kids(rows[0])]
    for r in rows:
        cs = kids(r)
        if len(cs) != k or any(c['type'] != 'FRAME' for c in cs):
            return False
        if any(abs(a['w'] - b) > 3 for a, b in zip(cs, w0)):
            return False
    # a two-column list of rows (number + text) is a list, not a table, unless it has a header row
    return k >= 3 or bool(header_row(rows[0]))

def header_row(row):
    ts = texts_in(row)
    return ts and all(base_seg(t)['font'].endswith('Semi Bold') for t in ts) and \
        all(t['text'].upper() == t['text'] for t in ts)

# ---------------------------------------------------------------- emitter
class Ctx:
    def __init__(self, page, inter=False, section=None, dialog=False):
        self.page = page
        self.inter = inter      # inside <a>/<button>: phrasing content only
        self.section = section  # name of the top-level section
        self.dialog = dialog
        self.dl = False

    def sub(self, **kw):
        c = Ctx(self.page, self.inter, self.section, self.dialog)
        c.dl = self.dl
        for k, v in kw.items():
            setattr(c, k, v)
        return c

def css_pair(d, pd, m, pm, kind):
    cd = node_css(d, pd, 'd') if d else {'display': 'none'}
    if m:
        cm = node_css(m, pm, 'm')
        if not d:
            cm.setdefault('display', 'block' if m['type'] != 'TEXT' else 'block')
            if 'display' not in cm:
                cm['display'] = 'block'
    else:
        cm = {'display': 'none'}
    if d and m:
        fluid_type(cd, cm)
    if d and m and d.get('_gutter') and m.get('layout'):
        pass
    return cd, cm

def attrs(**kw):
    out = ''
    for k, v in kw.items():
        if v is None or v is False:
            continue
        k = k.rstrip('_').replace('_', '-')
        out += ' %s' % k if v is True else ' %s="%s"' % (k, esc(str(v)))
    return out

DEBUG = os.environ.get('FIGMA_DEBUG') == '1'

def emit(d, pd, m, pm, ctx, tag=None, extra_cls='', extra_attrs=''):
    out = _emit(d, pd, m, pm, ctx, tag, extra_cls, extra_attrs)
    if DEBUG:
        mark = ' data-d="%s" data-m="%s"' % (d['id'] if d else '', m['id'] if m else '')
        out = re.sub(r'^(<[a-z0-9]+)', lambda x: x.group(1) + mark, out, count=1)
    return out

def _emit(d, pd, m, pm, ctx, tag=None, extra_cls='', extra_attrs=''):
    n = d or m
    cd, cm = css_pair(d, pd, m, pm, None)
    cls = klass(cd, cm)
    if extra_cls:
        cls += ' ' + extra_cls
    t = n['type']
    page = ctx.page

    # --- decorative pieces
    deco = 'decorative' in n['name'].lower() or n['name'] in ('Divider', 'Spacer', 'Bar', 'Current page dot')         or bool(d and d['id'] in MOCKUP_DECOR)

    # --- images
    if has_image(n) and not kids(n):
        h = next(f for f in n['fills'] if f['type'] == 'IMAGE')['imageHash'][:10]
        alt = alt_of(n)
        if alt is None:
            alt = ''
        w, hh = IMG_SIZE.get(h, (n['w'], n['h']))
        fname = image_file(h)
        prev = 'preview-' + fname
        if not ctx.dialog and os.path.exists(os.path.join(ROOT, 'assets', 'img', prev)):
            fname, (w, hh) = prev, (560, 436)   # 2x card thumbnail (tools/thumbs.sh)
        src = '../' * page.depth + 'assets/img/' + fname
        lazy = ' loading="lazy"' if (n['y'] > 900 or ctx.dialog) and not DEBUG else ''
        return '<img class="%s" src="%s" alt="%s" width="%d" height="%d"%s decoding="async">' % (
            cls, src, esc(alt), w, hh, lazy)
    if t == 'VECTOR':
        src = '../' * page.depth + 'assets/img/' + vector_png(n)
        if deco:
            return '<img class="%s" src="%s" alt="" aria-hidden="true" width="%s" height="%s">' % (cls, src, num(n['w']), num(n['h']))
        return '<img class="%s" src="%s" alt="" width="%s" height="%s">' % (cls, src, num(n['w']), num(n['h']))

    # --- text
    if t == 'TEXT':
        if d and d['segs'] and single_line(d) and d.get('autoResize') == 'WIDTH_AND_HEIGHT' and d['w'] < 300                 and is_chip(pd) and pd.get('layout') and (not m or single_line(m)):
            cls += ' nw-chip'
        elif d and d['segs'] and single_line(d) and (d.get('sizeH') == 'FIXED' or d.get('autoResize') == 'WIDTH_AND_HEIGHT'):
            cls += ' nw-wide'
        if n.get('segs') and base_seg(n)['font'].startswith('Roboto Mono'):
            cls += ' code'
        if d and d.get('autoResize') != 'WIDTH_AND_HEIGHT':
            cls += ' slack'   # fixed-width text gets 1px of line room (base.css)
        return emit_text(d, m, cls, ctx, tag)

    # --- mobile menu button
    if n['name'] == 'MobileMenuButton':
        return ('<button type="button" class="%s btn btn-navy menu-button" aria-expanded="false" aria-controls="site-menu">%s</button>'
                % (cls, ''.join(emit(None, None, c, m, ctx.sub(inter=True)) for c in kids(m))))

    # --- interactive frames
    act = action_of(d) if d else None
    if act is None and m:
        act = action_of(m)
    if act and act[0] == 'url' and any(any(g.get('link') for g in tt.get('segs', [])) for tt in texts_in(n)):
        act = None  # the text inside already carries the link
    if n['name'] == 'Logo' and not ctx.inter:
        act = act or ('page', 'home')
        if act[0] == 'page':
            act = ('page', 'home')
    if not act and n['name'] == 'Next case study':
        titles = [t['text'] for t in texts_in(n)]
        target = next((f for (_, _, f, _, title, _) in PAGES for t in titles if title.split(' | ')[0] == t), None)
        if target:
            act = ('page', target)
    if not act and n['name'].startswith('Button /'):
        label = ' '.join(x['text'] for x in texts_in(n))
        if label in TEXT_LINKS:
            act = ('page', TEXT_LINKS[label])
    if act and not ctx.inter:
        return emit_interactive(d, pd, m, pm, cls, act, ctx, tag)

    # --- tables
    if is_table(d) or (not d and is_table(m)):
        return emit_table(d, m, cls, ctx)

    # --- lists
    lk = None if ctx.inter else list_kind(d, ctx)
    if lk == 'ul':
        body = emit_children(d, m, ctx, child_tag='li')
        return '<ul class="%s list-reset">%s</ul>' % (cls, body)
    if lk == 'dl':
        body = emit_children(d, m, ctx.sub(dl=True))
        return '<dl class="%s">%s</dl>' % (cls, body)
    if lk == 'ol-rows':
        return emit_ol_rows(d, pd, m, pm, ctx)

    # --- containers
    tag = tag or ('span' if ctx.inter else 'div')
    if ctx.section == 'Nav' and n['name'] == 'Links':
        tag = 'nav'
        extra_attrs += ' aria-label="Main"'
        cls += ' site-nav'
    a = ''
    if deco and not kids(n):
        a = ' aria-hidden="true"'   # includes mockup shapes listed in MOCKUP_DECOR
    elif 'decorative' in n['name'].lower():
        a = ' aria-hidden="true"'
    if not n.get('layout') and kids(n) and n.get('w', 0) >= 200 and not has_image(n):
        cls += ' mockup'
    if n['name'].startswith('Table scroll region'):
        a = ' role="region" tabindex="0"'
        lab = n.get('_label')
        if lab:
            a += ' aria-labelledby="%s"' % lab
        cls += ' table-scroll'
    body = emit_children(d, m, ctx)
    return '<%s class="%s"%s%s>%s</%s>' % (tag, cls, a, extra_attrs, body, tag)

def list_kind(d, ctx):
    """Which children list should this frame become?"""
    if not d:
        return None
    ks = kids(d)
    if ctx.section == 'Selected Work' and d['name'] == 'Grid':
        return 'ul'
    if ks and all(k['name'] == 'Chip' for k in ks) and len(ks) > 3:
        return 'ul'
    if ctx.section == 'What I did' and ks and all(k.get('layout') == 'HORIZONTAL' for k in ks) \
            and all(texts_in(k) and re.fullmatch(r'0\d', texts_in(k)[0]['text']) for k in ks):
        return 'ol-rows'
    if ctx.section == 'Outcomes' and len(ks) >= 2 and all(k['type'] == 'FRAME' for k in ks) \
            and d.get('layout') == 'HORIZONTAL':
        return 'ul'
    if ctx.section == 'Summary strip' and len(ks) >= 2 and all(len(texts_in(k)) == 2 for k in ks):
        return 'dl'
    return None

def emit_children(d, m, ctx, override=None, child_tag=None):
    n = d or m
    if d and m and any(c.get('_moved') for c in kids(d)):
        # a child moved on mobile (e.g. footer copyright): mobile rule sets CSS order
        for i, c in enumerate(kids(m)):
            c['_order'] = i
    pairs = override if override is not None else (
        pair_children(kids(d), kids(m)) if d and m else
        [(c, None, 'd') for c in kids(d)] if d else [(None, c, 'm') for c in kids(m)])
    # label ids for tables: previous text sibling
    prev_text = None
    for a, b, k in pairs:
        node = a or b
        if node['type'] == 'TEXT' and node['name'] != 'Scroll hint':
            prev_text = (a, b)
        target = None
        if isinstance(k, tuple):
            target = k[1][0]
        elif is_table(a) or is_table(b):
            target = node
        if target is not None and prev_text:
            tid = ctx.page.new_id('table-title')
            for x in prev_text:
                if x:
                    x['_id'] = tid
            for x in (a, b, target):
                if x:
                    x['_label'] = tid
            if isinstance(k, tuple):
                b['_label'] = tid
    group = MOCKUP_GROUPS.get(d['id']) if d else None
    if group:
        lab = next((x for x, y, kk in pairs if x and x['id'] == group['label']), None)
        if lab:
            lab['_id'] = ctx.page.new_id('group-label')
            for x, y, kk in pairs:
                if y and x and x['id'] == group['label']:
                    y['_id'] = lab['_id']
    out = []
    in_group = False
    i = 0
    while i < len(pairs):
        a, b, k = pairs[i]
        member = bool(group and a and a['id'] in group['members'])
        if member and not in_group:
            out.append('<div class="mockup-group" role="%s"%s>' % (
                group['role'], (' aria-labelledby="%s"' % lab['_id']) if lab else ''))
            in_group = True
        elif in_group and not member:
            out.append('</div>')
            in_group = False
        # work sample figure: framed sample followed by its caption text
        if a and ctx.section == 'What I did' and a['type'] == 'FRAME' and \
                str(alt_of(a) or '').startswith(('Recreated', 'Audit')) and i + 1 < len(pairs) and \
                (pairs[i + 1][0] or pairs[i + 1][1])['type'] == 'TEXT':
            a2, b2, k2 = pairs[i + 1]
            out.append(emit_figure(a, d, b, m, a2, b2, ctx))
            i += 2
            continue
        out.append(emit_pair(a, d, b, m, ctx, k, child_tag))
        i += 1
    if in_group:
        out.append('</div>')
    return ''.join(out)

def emit_ol_rows(d, pd, m, pm, ctx):
    """Numbered step cards laid out in rows -> one <ol>, cards wrap two per row."""
    rows = pair_children(kids(d), kids(m)) if m else [(r, None, 'd') for r in kids(d)]
    row_gap = d['gap']
    col_gap = kids(d)[0]['gap']
    cd = node_css(d, pd, 'd')
    cd.update({'flex-direction': 'row', 'flex-wrap': 'wrap', 'gap': '%s %s' % (px(row_gap), px(col_gap))})
    cm = node_css(m, pm, 'm') if m else None
    if m:
        cm.update({'flex-direction': 'column', 'flex-wrap': 'nowrap', 'gap': px(m['gap'])})
    cls = klass(cd, cm)
    items = []
    for rd, rm, k in rows:
        cards = pair_children(kids(rd), kids(rm)) if rd and rm else [(c, None, 'd') for c in kids(rd)]
        for a, b, kk in cards:
            icd = node_css(a, rd, 'd')
            icd['flex'] = '1 1 calc(50%% - %s)' % px(col_gap / 2)
            icd['min-width'] = '240px'
            icm = node_css(b, rm, 'm') if b else None
            if icm is not None:
                icm.pop('flex', None)
                icm['align-self'] = 'stretch'
            icls = klass(icd, icm)
            items.append('<li class="%s">%s</li>' % (icls, emit_children(a, b, ctx)))
    return '<ol class="%s list-reset">%s</ol>' % (cls, ''.join(items))

def emit_figure(a, d, b, m, a2, b2, ctx):
    gd = {'display': 'flex', 'flex-direction': 'column', 'gap': px(d['gap']), 'align-self': 'stretch', 'margin': '0'}
    gm = {'display': 'flex', 'flex-direction': 'column', 'gap': px(m['gap']) if m else '0', 'align-self': 'stretch', 'margin': '0'}
    cls = klass(gd, gm)
    inner = emit(a, d, b, m, ctx)
    cap = emit(a2, d, b2, m, ctx, tag='figcaption')
    return '<figure class="%s">%s%s</figure>' % (cls, inner, cap)

def emit_pair(a, pd, b, pm, ctx, kind='pair', child_tag=None):
    if isinstance(kind, tuple):
        # mobile-only wrapper: wrapper exists on both sizes, desktop is a plain block
        path = kind[1]
        return emit_wrapper(a, pd, b, pm, path, ctx)
    return emit(a, pd, b, pm, ctx, tag=child_tag)

def emit_wrapper(a, pd, b, pm, path, ctx):
    """b is the mobile wrapper; path leads to the mobile twin of desktop node a."""
    cm = node_css(b, pm, 'm')
    cd = {'align-self': 'stretch', 'display': 'block'}
    if b['name'].startswith('Table scroll region'):
        cd['overflow-x'] = 'auto'
    cls = klass(cd, cm)
    a_attrs = ''
    if b['name'].startswith('Table scroll region'):
        cls += ' table-scroll'
        a_attrs = ' role="region" tabindex="0"'
        if b.get('_label'):
            a_attrs += ' aria-labelledby="%s"' % b['_label']
    # walk the path: intermediate mobile-only frames are plain wrappers
    inner_parent = b
    for step in path[:-1]:
        inner_parent = step  # (rare) deeper wrappers are flattened
    twin = path[-1]
    inner = emit(a, pd, twin, inner_parent, ctx)
    return '<div class="%s"%s>%s</div>' % (cls, a_attrs, inner)

def emit_text(d, m, cls, ctx, tag=None):
    n = d or m
    page = ctx.page
    act = action_of(n) if n.get('reactions') else None
    raw = n['text']
    if not act and raw in TEXT_LINKS and not ctx.inter and ctx.section in ('Nav', 'Back', None):
        act = ('page', TEXT_LINKS[raw])
    has_link = any(g.get('link') for g in n['segs'])
    inner = text_html(n, page, linked=not ctx.inter)
    lvl = page.headings.get(d['id']) if d else None
    if not lvl and d and ctx.section and not ctx.dialog and is_sample_title(d):
        lvl = 4   # work-sample title, under the "Work sample" h3
    if ctx.dialog and n.get('_dialog_title'):
        lvl = 2
    eid = n.get('_id')
    id_attr = ' id="%s"' % eid if eid else ''
    hidden = ''
    if 'decorative' in n['name'].lower() or raw.strip() in ('→', '↗', '←'):
        hidden = ' aria-hidden="true"'
    # bullet lists written as "• item" lines
    lines = raw.split('\n')
    if not ctx.inter and len(lines) >= 1 and all(l.startswith('• ') for l in lines) and not act:
        items = ''.join('<li>%s</li>' % esc(l[2:]) for l in lines)
        return '<ul class="%s bullets"%s>%s</ul>' % (cls, id_attr, items)
    if act and not ctx.inter and not has_link:
        if act[0] == 'page':
            extra = ''
            if page.file == act[1] or (act[1] == 'resume.html' and page.file == 'resume.html'):
                extra = ' aria-current="page"'
            if raw.startswith('←'):
                act = ('page', 'home#work')
            return '<a class="%s" href="%s"%s%s>%s</a>' % (cls, esc(page.rel(act[1])), id_attr, extra, inner)
        if act[0] == 'url':
            nt = NEWTAB_NOTE if new_tab(act[1]) else ''
            tgt = ' target="_blank" rel="noopener"' if new_tab(act[1]) else ''
            return '<a class="%s" href="%s"%s%s>%s%s</a>' % (cls, esc(act[1]), id_attr, tgt, inner, nt)
    if has_link and not ctx.inter:
        # whole text is one link -> make the element itself the link (bigger target)
        segs = n['segs']
        if len(segs) == 1:
            href = segs[0]['link']
            nt = NEWTAB_NOTE if new_tab(href) else ''
            tgt = ' target="_blank" rel="noopener"' if new_tab(href) else ''
            inner = text_html(n, page, linked=False)
            el = '<a class="%s" href="%s"%s%s>%s%s</a>' % (cls, esc(page.rel(href)), id_attr, tgt, inner, nt)
            if lvl:
                return '<h%d class="hx">%s</h%d>' % (lvl, el, lvl)
            return el
    if lvl and not ctx.inter:
        return '<h%d class="%s"%s>%s</h%d>' % (lvl, cls, id_attr, inner, lvl)
    if ctx.dl and not tag:
        tag = 'dt' if raw.upper() == raw else 'dd'
    tag = tag or ('span' if ctx.inter else 'p')
    roles = MOCKUP_ROLES.get(d['id']) if d else None
    if roles:
        hidden += ''.join(' %s="%s"' % kv for kv in roles.items())
    if n['name'] == 'Scroll hint':
        cls += ' scroll-hint'
    return '<%s class="%s"%s%s>%s</%s>' % (tag, cls, id_attr, hidden, inner, tag)

def is_sample_title(t):
    g = base_seg(t)
    return g['font'].endswith('Semi Bold') and 33 <= g['size'] <= 34

def emit_interactive(d, pd, m, pm, cls, act, ctx, tag=None):
    n = d or m
    page = ctx.page
    kind, val = act
    words = [t for t in texts_in(n) if 'decorative' not in t['name'].lower() and t['text'].strip() not in ('→', '↗')]
    if kind == 'dialog':
        page.dialogs.append(val.replace(' — Mobile', ''))
    # one label: the frame itself is the control
    if len(words) <= 1:
        inner = emit_children(d, m, ctx.sub(inter=True))
        label = words[0]['text'] if words else ''
        if kind == 'close':
            return '<button type="button" class="%s btn-outline" data-close>%s</button>' % (cls, inner)
        if kind == 'dialog':
            return '<button type="button" class="%s" data-dialog="%s" aria-haspopup="dialog">%s</button>' % (
                cls, dialog_dom_id(val), inner)
        href = val if kind == 'url' else val
        extra = ''
        if kind == 'page' and href == page.file:
            extra = ' aria-current="page"'
        btn = ' logo' if n['name'] == 'Logo' else ''
        if n['name'].startswith('Button /'):
            btn = ' btn ' + ('btn-dark' if solid_bg(n) == '#141414' else 'btn-navy' if solid_bg(n) == '#14365f' else 'btn-outline')
        if kind == 'url' and 'Download' in label:
            # the resume PDF is served from the site itself (Figma links the Drive copy)
            return '<a class="%s%s" href="%s" aria-label="Download résumé (PDF)">%s</a>' % (
                cls, btn, esc(page.rel(RESUME_PDF)), inner)
        if kind == 'url':
            nt = NEWTAB_NOTE if new_tab(href) else ''
            tgt = ' target="_blank" rel="noopener"' if new_tab(href) else ''
            return '<a class="%s%s" href="%s"%s%s>%s%s</a>' % (cls, btn, esc(href), tgt, extra, inner, nt)
        return '<a class="%s%s" href="%s"%s>%s</a>' % (cls, btn, esc(page.rel(href)), extra, inner)
    # several texts: card with one stretched link on its title
    heads = [t for t in words if d and page.headings.get(t['id'])]
    if kind == 'dialog':
        tgt = next((t for t in words if t['name'] == 'Link' or t['text'].rstrip().endswith('→')), None)
        tgt = tgt or (heads[0] if heads else words[0])
    else:
        tgt = heads[0] if heads else max(words, key=lambda t: base_seg(t)['size'])
    title = heads[0]['text'] if heads else max(words, key=lambda t: base_seg(t)['size'])['text']
    tgt['_stretch'] = (kind, val, title)
    if m:
        twin = find_twin(m, tgt)
        if twin:
            twin['_stretch'] = tgt['_stretch']
    body = emit_children(d, m, ctx.sub(stretch=tgt['id']))
    tag = tag or 'div'
    kind_cls = 'card-project' if n['name'] == 'ProjectCard' else 'card-tint' if n['name'] in ('Cert', 'Exam') else 'card-text' if n['name'] == 'Degree' else 'card-lift'
    return '<%s class="%s card-link %s">%s</%s>' % (tag, cls, kind_cls, body, tag)

def solid_bg(n):
    f = [x for x in n.get('fills') or [] if x.get('visible', True) and x['type'] == 'SOLID']
    return f[-1]['color'] if f else None

def find_twin(m, t):
    for x in texts_in(m):
        if x['name'] == t['name'] and x['text'] == t['text']:
            return x
    return None

_orig_emit_text = emit_text
def emit_text(d, m, cls, ctx, tag=None):  # noqa: F811  (wrap with stretched-link support)
    n = d or m
    st = n.get('_stretch')
    if not st:
        return _orig_emit_text(d, m, cls, ctx, tag)
    kind, val, title = st
    page = ctx.page
    inner = text_html(n, page, linked=False)
    lvl = page.headings.get(d['id']) if d else None
    if kind == 'dialog':
        label = re.sub(r'\s*[→↗]$', '', n['text'])
        if n['text'] != title:
            lab = '%s: %s' % (label, title)
        else:
            lab = None
        ctrl = '<button type="button" class="stretch" data-dialog="%s" aria-haspopup="dialog"%s>%s</button>' % (
            dialog_dom_id(val), (' aria-label="%s"' % esc(lab)) if lab else '', inner)
    else:
        href = page.rel(val) if kind == 'page' else val
        extra = ''
        if any(t['text'] == 'NEXT CASE STUDY' for t in texts_in(find_parent_card(n) or n)):
            extra = ' aria-label="Next case study: %s"' % esc(n['text'])
        tgt = ' target="_blank" rel="noopener"' if kind == 'url' and new_tab(val) else ''
        ctrl = '<a class="stretch" href="%s"%s%s>%s</a>' % (esc(href), extra, tgt, inner)
    if lvl:
        return '<h%d class="%s">%s</h%d>' % (lvl, cls, ctrl, lvl)
    return '<p class="%s">%s</p>' % (cls, ctrl)

PARENTS = {}
def find_parent_card(n):
    return PARENTS.get(n['id'])

def index_parents(n, card=None):
    if n.get('reactions') or n['name'] == 'Next case study':
        card = n
    for c in n.get('children', []):
        if card:
            PARENTS[c['id']] = card
        index_parents(c, card)

def emit_table(d, m, cls, ctx):
    n = d or m
    rows_d = kids(d) if d else [None] * len(kids(m))
    rows_m = kids(m) if m else [None] * len(kids(d))
    lab = n.get('_label') or (m or {}).get('_label')
    out = ['<table class="%s fig-table"%s>' % (cls, (' aria-labelledby="%s"' % lab) if lab else '')]
    head = header_row(rows_d[0] or rows_m[0])
    for i, (rd, rm) in enumerate(zip(rows_d, rows_m)):
        rcd, rcm = css_pair(rd, d, rm, m, None)
        rcls = klass(rcd, rcm)
        if i == 0 and head:
            out.append('<thead>')
        if (i == 1 and head) or (i == 0 and not head):
            out.append('<tbody>')
        out.append('<tr class="%s">' % rcls)
        cells_d = kids(rd) if rd else [None] * len(kids(rm))
        cells_m = kids(rm) if rm else [None] * len(kids(rd))
        for cd_, cm_ in zip(cells_d, cells_m):
            ccd, ccm = css_pair(cd_, rd, cm_, rm, None)
            ccls = klass(ccd, ccm)
            tag = 'th' if (i == 0 and head) else 'td'
            sc = ' scope="col"' if tag == 'th' else ''
            body = emit_children(cd_, cm_, ctx)
            out.append('<%s class="%s"%s>%s</%s>' % (tag, ccls, sc, body, tag))
        out.append('</tr>')
        if i == 0 and head:
            out.append('</thead>')
    out.append('</tbody></table>')
    return ''.join(out)

# ---------------------------------------------------------------- vectors (cropped from frame screenshots)
SHOTS = {f['tree']['id']: f['shot'] for f in TREE['frames']}
VECTOR_OWNER = {}

def vector_png(n):
    return 'vec-%s.png' % n['id'].replace(':', '-').replace(';', '_')

def read_png(path):
    data = open(path, 'rb').read()
    pos, chunks = 8, []
    w = h = None
    while pos < len(data):
        ln = struct.unpack('>I', data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if typ == b'IHDR':
            w, h, bd, ct = struct.unpack('>IIBB', body[:10])
            assert bd == 8 and ct in (2, 6), (bd, ct)
            bpp = 3 if ct == 2 else 4
        elif typ == b'IDAT':
            chunks.append(body)
        pos += 12 + ln
    raw = zlib.decompress(b''.join(chunks))
    stride = w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[i]; i += 1
        line = bytearray(raw[i:i + stride]); i += stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        rows.append(line); prev = line
    return w, h, bpp, rows

def write_png(path, w, h, bpp, rows):
    raw = b''.join(b'\x00' + bytes(r) for r in rows)
    ct = 2 if bpp == 3 else 6
    def chunk(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ct, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    open(path, 'wb').write(png)

def crop_vectors():
    cache = {}
    for f in TREE['frames']:
        def walk(n):
            if n['type'] == 'VECTOR' and not n.get('hidden'):
                shot = os.path.join(EXPORT, f['shot'])
                if not os.path.exists(shot):
                    return
                if shot not in cache:
                    cache[shot] = read_png(shot)
                w, h, bpp, rows = cache[shot]
                x0, y0 = int(n['x']) - 1, int(n['y']) - 1
                x1, y1 = int(n['x'] + n['w']) + 2, int(n['y'] + n['h']) + 2
                x0, y0 = max(x0, 0), max(y0, 0)
                part = [r[x0 * bpp:x1 * bpp] for r in rows[y0:y1]]
                write_png(os.path.join(ROOT, 'assets', 'img', vector_png(n)), x1 - x0, y1 - y0, bpp, part)
                n['w'], n['h'] = x1 - x0, y1 - y0
                n['x'], n['y'] = x0, y0
            for c in n.get('children', []):
                walk(c)
        walk(f['tree'])

# ---------------------------------------------------------------- page assembly
def mark_gutters(d, m):
    """Sections with 120px side padding use the fluid page gutter."""
    for sd in kids(d):
        if sd.get('layout') and sd['pad'][1] == 120 and sd['pad'][3] == 120:
            sd['_gutter'] = True

def section_tag(name):
    return {'Nav': 'header', 'Contact': 'footer'}.get(name, 'section')

def emit_page(spec):
    did, mid, file, aid, title, desc = spec
    d, m = FRAMES[did]['tree'], FRAMES[mid]['tree']
    page = Page(file, heading_map(d, FRAMES[aid]['tree']))
    index_parents(d)
    index_parents(m)
    mark_gutters(d, m)
    d['_root'] = True
    m['_root'] = True
    root_cls = klass({'display': 'flex', 'flex-direction': 'column', 'min-height': '100vh',
                      'background-color': solid_bg(d)}, None)
    parts = []
    main_open = False
    for a, b, k in pair_children(kids(d), kids(m)):
        n = a or b
        name = n['name']
        ctx = Ctx(page, section=name)
        if name == 'Nav':
            parts.append(emit(a, d, b, m, ctx, tag='header', extra_attrs=''))
            parts[-1] = parts[-1].replace('</header>', menu_panel(page) + '</header>', 1)
            parts.append('<main id="main" tabindex="-1" class="%s">' % klass(
                {'display': 'flex', 'flex-direction': 'column', 'flex': '1 0 auto'}, None))
            main_open = True
            continue
        if name == 'Contact':
            if main_open:
                parts.append('</main>')
                main_open = False
            parts.append(emit(a, d, b, m, ctx, tag='footer', extra_attrs=' id="contact"'))
            continue
        sid = SECTION_IDS.get(name) if file == 'index.html' else None
        extra = ' id="%s"' % sid if sid else ''
        parts.append(emit(a, d, b, m, ctx, tag='section' if heading_inside(a, page) else 'div', extra_attrs=extra))
    if main_open:
        parts.append('</main>')
    # Links frame in the header is the main nav landmark
    html_body = ''.join(parts)
    dialogs = ''.join(emit_dialog(nm, page) for nm in dict.fromkeys(page.dialogs))
    return page, root_cls, html_body, dialogs, title, desc

def heading_inside(n, page):
    if not n:
        return False
    return any(page.headings.get(t['id']) for t in texts_in(n))

def emit_dialog(name, page):
    d = BY_NAME[name]
    m = BY_NAME.get(name + ' — Mobile')
    dom = dialog_dom_id(name)
    # title = first text inside "Title"
    for n in (d, m):
        if not n:
            continue
        top = next((c for c in kids(n) if c['name'] == 'Top'), None)
        tt = next((c for c in kids(top) if c['name'] == 'Title'), None) if top else None
        if tt and kids(tt):
            kids(tt)[0]['_dialog_title'] = True
            kids(tt)[0]['_id'] = dom + '-title'
    ctx = Ctx(page, section='Dialog', dialog=True)
    cd = node_css(d, None, 'd')
    cm = node_css(m, None, 'm') if m else None
    cls = klass(cd, cm)
    body = emit_children(d, m, ctx)
    return '<dialog id="%s" class="%s site-dialog" aria-labelledby="%s-title">%s</dialog>' % (dom, cls, dom, body)

def menu_panel(page):
    m = FRAMES[MENU_ID]['tree']
    ctx = Ctx(page, section='Menu')
    cm = node_css(m, None, 'm')
    cls = klass({'display': 'none'}, cm)
    out = []
    for c in kids(m):
        if c['name'] == 'Top':
            # logo + close
            cc = node_css(c, m, 'm')
            items = []
            for x in kids(c):
                if x['name'] == 'Logo':
                    items.append(emit(None, None, x, c, ctx))
                else:
                    xc = klass({'display': 'none'}, dict(node_css(x, c, 'm'), display='flex'))
                    items.append('<button type="button" class="%s btn-outline menu-close">%s</button>' % (
                        xc, ''.join(emit(None, None, y, x, ctx.sub(inter=True)) for y in kids(x))))
            out.append('<div class="%s">%s</div>' % (klass({'display': 'none'}, dict(cc, display='flex')), ''.join(items)))
        elif c['name'].startswith('Links'):
            lc = klass({'display': 'none'}, dict(node_css(c, m, 'm'), display='flex'))
            lis = []
            for x in kids(c):
                act = action_of(x)
                label = texts_in(x)[0]['text']
                href = {'Case studies': 'home#work', 'Resume': 'resume.html', 'About': 'home#about',
                        'Contact': 'home#contact'}[label]
                xc = klass({'display': 'none'}, dict(node_css(x, c, 'm'), display='flex'))
                cur = ' aria-current="page"' if href == page.file else ''
                inner = ''.join(emit(None, None, y, x, ctx.sub(inter=True)) for y in kids(x))
                lis.append('<li><a class="%s menu-link" href="%s"%s>%s</a></li>' % (xc, esc(page.rel(href)), cur, inner))
            out.append('<ul class="%s menu-list">%s</ul>' % (lc, ''.join(lis)))
        else:
            out.append(emit(None, None, c, m, ctx))
    return ('<div class="menu-scrim" hidden></div><nav id="site-menu" class="%s site-menu" aria-label="Main" hidden>%s</nav>'
            % (cls, ''.join(out)))

HEAD = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{site}og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Reginald McDonald — I design for access, clarity and inclusion.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{site}og-image.png">
<meta name="theme-color" content="#141414">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
<link rel="icon" href="{up}favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{up}apple-touch-icon.png">
<link rel="manifest" href="{up}site.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Roboto+Mono&display=swap">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&text=%E2%86%90%E2%86%92%E2%86%BA%E2%9C%95%E2%86%97&display=swap">
<link rel="stylesheet" href="{up}assets/css/base.css">
<link rel="stylesheet" href="{up}assets/css/generated.css">
<script src="{up}assets/js/site.js" defer></script>
</head>
<body>
<a class="skip-link" href="#main">Skip to main content</a>
<div class="{root}">
'''

MEASURE = '''<script>
addEventListener('load', function () { document.fonts.ready.then(function () { setTimeout(function () {
  var out = [];
  document.querySelectorAll('[data-d],[data-m]').forEach(function (el) {
    var r = el.getBoundingClientRect();
    if (!r.width && !r.height) return;
    out.push([el.dataset.d, el.dataset.m, Math.round(r.left), Math.round(r.top + scrollY), Math.round(r.width), Math.round(r.height)]);
  });
  if (window.parent !== window) { parent.postMessage(JSON.stringify(out), '*'); return; }
  var pre = document.createElement('pre'); pre.id = 'measure'; pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
}, 300); }); });
</script>'''

def write_css():
    out = ['/* Generated by tools/build.py from the Figma export. Do not edit by hand. */']
    mob = []
    for name, dcss, mcss in CSS_RULES:
        if dcss:
            out.append('.%s{%s}' % (name, dcss))
        if mcss:
            mob.append('.%s{%s}' % (name, mcss))
    out.append('@media (max-width: 767.98px){\n' + '\n'.join(mob) + '\n}')
    os.makedirs(os.path.join(ROOT, 'assets', 'css'), exist_ok=True)
    open(os.path.join(ROOT, 'assets', 'css', 'generated.css'), 'w', encoding='utf8').write('\n'.join(out) + '\n')

def main():
    for f in TREE['frames']:
        mark_wrap_children(f['tree'])
    crop_vectors()
    for spec in PAGES:
        page, root_cls, body, dialogs, title, desc = emit_page(spec)
        up = '../' * page.depth
        url = SITE_URL + ('' if page.file == 'index.html' else page.file)
        doc = HEAD.format(title=esc(title), desc=esc(desc), url=url, site=SITE_URL, up=up, root=root_cls)
        doc += body + '\n</div>\n' + dialogs
        if DEBUG:
            doc += MEASURE
        doc += '\n</body>\n</html>\n'
        path = os.path.join(ROOT, page.file)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'w', encoding='utf8').write(doc)
        print('wrote', page.file, len(doc), 'bytes,', len(page.headings), 'headings,', len(set(page.dialogs)), 'dialogs')
    write_css()
    print(len(CSS_RULES), 'classes')

if __name__ == '__main__':
    main()
