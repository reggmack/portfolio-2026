// Explain an overflow: print the box chain from an element up to <body> at a given viewport width.
// usage: node --experimental-websocket tools/why.mjs <page.html> <width> "<text the element starts with>" | --widest
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import path from 'node:path';

const [page, width, needle] = process.argv.slice(2);
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9900 + Math.floor(Math.random() * 90);
const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', `--remote-debugging-port=${PORT}`, '--hide-scrollbars',
  '--window-size=1440,900', '--user-data-dir=' + path.resolve('tools/.chrome-profile-why'), 'about:blank']);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) { await sleep(200); try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pending = new Map();
ws.addEventListener('message', (m) => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Page.enable');
await send('Page.navigate', { url: pathToFileURL(path.resolve(page)).href });
await sleep(2500);
await send('Emulation.setDeviceMetricsOverride', { width: +width, height: 900, deviceScaleFactor: 1, mobile: false });
await sleep(400);
const r = await send('Runtime.evaluate', { returnByValue: true, expression: `(() => {
  let el;
  if (${JSON.stringify(needle)} === '--widest') {
    // the deepest element whose right edge sticks out of the viewport the most
    let best = 0;
    for (const e of document.body.querySelectorAll('*')) { const b = e.getBoundingClientRect(); if (b.right - innerWidth > best || (b.right - innerWidth === best && best > 0)) { best = b.right - innerWidth; el = e; } }
  } else {
    el = [...document.querySelectorAll('p,h1,h2,h3,h4,li,dd,dt,span,a,td,th')].find(e => e.textContent.trim().startsWith(${JSON.stringify(needle)}));
  }
  if (!el) return 'not found';
  const lines = [];
  for (let e = el; e && e !== document.body; e = e.parentElement) {
    const cs = getComputedStyle(e), b = e.getBoundingClientRect();
    lines.push(e.tagName.toLowerCase() + '.' + [...e.classList].join('.') + '  w=' + Math.round(b.width) + ' right=' + Math.round(b.right) +
      '  [display ' + cs.display + (cs.flexDirection && cs.display.includes('flex') ? ' ' + cs.flexDirection : '') + ', width ' + cs.width + ', max ' + cs.maxWidth + ', flex ' + cs.flex + ', minW ' + cs.minWidth + ']');
  }
  return lines.join('\\n');
})()` });
console.log(r.result.value);
ws.close(); chrome.kill();
