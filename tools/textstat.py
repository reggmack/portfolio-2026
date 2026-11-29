"""Median rendered/Figma width ratio for single-line hug text (font metric check).
usage: python -I -X utf8 tools/textstat.py <dom-dump.html> <d|m> <frame id>"""
import json, re, sys, html, statistics
dom = open(sys.argv[1], encoding='utf8', errors='replace').read()
rows = json.loads(html.unescape(re.search(r'<pre id="measure">(.*?)</pre>', dom, re.S).group(1)))
tree = json.load(open('figma-export/figma-tree.json', encoding='utf8'))
frame = next(f['tree'] for f in tree['frames'] if f['tree']['id'] == sys.argv[3])
idx = {}
def walk(n):
    idx[n['id']] = n
    for c in n.get('children', []): walk(c)
walk(frame)
col = 0 if sys.argv[2] == 'd' else 1
small, big = [], []
for r in rows:
    n = idx.get(r[col])
    if n and n['type'] == 'TEXT' and n.get('autoResize') == 'WIDTH_AND_HEIGHT' and n['w'] > 40 and '\n' not in n['text']:
        size = max(n['segs'], key=lambda g: g['e'] - g['s'])['size']
        (big if size >= 28 else small).append(r[4] / n['w'])
print('small text: n=%d median ratio %.4f | big text: n=%d median ratio %.4f' % (
    len(small), statistics.median(small) if small else 0, len(big), statistics.median(big) if big else 0))
