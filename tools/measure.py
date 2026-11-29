"""Compare rendered element boxes with Figma layer boxes.
usage: python -I -X utf8 tools/measure.py <dom-dump.html> <d|m> <figma frame id> [limit]
Prints the first layers whose position or size is off by more than 3px."""
import json, re, sys, html
dom = open(sys.argv[1], encoding='utf8', errors='replace').read()
m = re.search(r'<pre id="measure">(.*?)</pre>', dom, re.S)
rows = json.loads(html.unescape(m.group(1)))
tree = json.load(open('figma-export/figma-tree.json', encoding='utf8'))
frame = next(f['tree'] for f in tree['frames'] if f['tree']['id'] == sys.argv[3])
idx = {}
def walk(n):
    idx[n['id']] = n
    for c in n.get('children', []): walk(c)
walk(frame)
col = 0 if sys.argv[2] == 'd' else 1
SIZE_ONLY = len(sys.argv) > 5
lim = int(sys.argv[4]) if len(sys.argv) > 4 else 40
bad = []
for r in rows:
    n = idx.get(r[col])
    if not n: continue
    dx, dy, dw, dh = r[2] - n['x'], r[3] - n['y'], r[4] - n['w'], r[5] - n['h']
    if (max(abs(dw), abs(dh)) > 3) if SIZE_ONLY else (max(abs(dx), abs(dy), abs(dw), abs(dh)) > 3):
        bad.append((n['y'], dx, dy, dw, dh, n['type'][:4], n['name'][:40], n.get('text', '')[:30].replace('\n', ' ')))
bad.sort()
print('%d of %d layers off by >3px' % (len(bad), len(rows)))
for b in bad[:lim]:
    print('y%-6g dx%+4d dy%+4d dw%+4d dh%+4d  %s %s | %s' % b)
