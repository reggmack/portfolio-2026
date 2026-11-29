// Layout check across viewport widths, via the Chrome DevTools protocol.
// Reports: horizontal page scroll, text that sticks out of its box, and the clearance between
// neighbouring project cards when one shows its hover panel and the other its focus ring.
// usage: node --experimental-websocket tools/layoutcheck.mjs <page.html> [widths...]
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import path from 'node:path';

const [page, ...ws_] = process.argv.slice(2);
const widths = ws_.length ? ws_.map(Number) : [1440, 1280, 1024, 960, 900, 800, 768, 767, 600, 480, 390, 360, 320];
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9400 + Math.floor(Math.random() * 500);
const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', `--remote-debugging-port=${PORT}`, '--hide-scrollbars',
  '--window-size=1440,900', '--user-data-dir=' + path.resolve('tools/.chrome-profile-lc'), 'about:blank']);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === 'page'); } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pending = new Map();
ws.addEventListener('message', (m) => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const evaluate = async (expr) => (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result.value;

await send('Page.enable');
await send('Page.navigate', { url: pathToFileURL(path.resolve(page)).href });
await sleep(2500);

const CHECK = `(() => {
  const out = { pageScroll: document.documentElement.scrollWidth - innerWidth, overflow: [], cards: null };
  const scrollers = el => { for (let p = el.parentElement; p; p = p.parentElement) { const o = getComputedStyle(p).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
  // text that runs past the inner edge of the nearest box that has a background or border
  for (const el of document.querySelectorAll('h1,h2,h3,h4,p,dt,dd,li,a,button,span')) {
    if (!el.getClientRects().length || scrollers(el)) continue;
    if (el.closest('.site-menu, dialog:not([open]), .visually-hidden, .skip-link')) continue;
    let box = el.parentElement;
    while (box && box !== document.body) {
      const cs = getComputedStyle(box);
      if (cs.backgroundColor !== 'rgba(0, 0, 0, 0)' || parseFloat(cs.borderLeftWidth) > 0) break;
      box = box.parentElement;
    }
    if (!box || box === document.body) continue;
    const r = el.getBoundingClientRect(), b = box.getBoundingClientRect();
    const range = document.createRange(); range.selectNodeContents(el); const t = range.getBoundingClientRect();
    const right = Math.max(r.right, t.width ? t.right : 0);
    if (right > b.right + 1 && el.children.length === 0) out.overflow.push((el.textContent || '').trim().slice(0, 40) + ' (+' + Math.round(right - b.right) + 'px)');
  }
  // project cards: hover panel and focus ring outset vs. the gap to the neighbour
  const cards = [...document.querySelectorAll('.card-project')].map(c => c.getBoundingClientRect());
  if (cards.length > 1) {
    const pad = parseFloat(getComputedStyle(document.querySelector('.card-project')).getPropertyValue('--card-pad')) || 0;
    const ring = pad + 3;            // focus ring: offset = pad, width 3px
    let minH = Infinity, minV = Infinity;
    for (let i = 0; i < cards.length; i++) for (let j = 0; j < cards.length; j++) {
      if (i === j) continue;
      const a = cards[i], b = cards[j];
      const sameRow = a.top < b.bottom && b.top < a.bottom, sameCol = a.left < b.right && b.left < a.right;
      if (sameRow && b.left >= a.right) minH = Math.min(minH, b.left - a.right);
      if (sameCol && b.top >= a.bottom) minV = Math.min(minV, b.top - a.bottom - 4);   // hover lifts 4px
    }
    const need = pad + ring;
    out.cards = { pad, gapH: isFinite(minH) ? Math.round(minH) : null, gapV: isFinite(minV) ? Math.round(minV) : null, need,
      ok: (!isFinite(minH) || minH > need) && (!isFinite(minV) || minV > need) };
  }
  return out;
})()`;

for (const w of widths) {
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: 900, deviceScaleFactor: 1, mobile: false });
  await sleep(350);
  const r = await evaluate(CHECK);
  const cards = r.cards ? ` | cards: gap ${r.cards.gapH ?? '-'}/${r.cards.gapV ?? '-'} need >${r.cards.need} ${r.cards.ok ? 'ok' : 'OVERLAP'}` : '';
  console.log(`${String(w).padStart(4)}px  page scroll ${r.pageScroll > 0 ? 'YES +' + r.pageScroll : 'no'}${cards}` +
    (r.overflow.length ? `\n        overflow: ${[...new Set(r.overflow)].slice(0, 6).join(' · ')}` : ''));
}
ws.close(); chrome.kill();
