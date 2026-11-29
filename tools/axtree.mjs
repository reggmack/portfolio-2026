// Print what Chrome exposes to assistive tech for elements matching a CSS selector.
// usage: node --experimental-websocket tools/axtree.mjs <page.html> "<css selector>"
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
const [page, selector] = process.argv.slice(2);
const PORT = 9500 + Math.floor(Math.random() * 400);
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', '--disable-gpu',
  `--remote-debugging-port=${PORT}`, '--user-data-dir=' + path.resolve('tools/.chrome-profile-ax'), 'about:blank']);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) { await sleep(200); try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pending = new Map();
ws.addEventListener('message', (m) => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Page.enable'); await send('DOM.enable'); await send('Accessibility.enable');
await send('Page.navigate', { url: pathToFileURL(path.resolve(page)).href });
await sleep(2500);
const { root } = await send('DOM.getDocument', { depth: -1 });
const { nodeIds } = await send('DOM.querySelectorAll', { nodeId: root.nodeId, selector });
for (const nodeId of nodeIds) {
  const { nodes } = await send('Accessibility.getPartialAXTree', { nodeId, fetchRelatives: false });
  for (const n of nodes) {
    if (n.ignored) { console.log('(ignored)'); continue; }
    const props = (n.properties || []).filter((p) => ['checked', 'disabled', 'focusable'].includes(p.name)).map((p) => `${p.name}=${p.value.value}`).join(' ');
    console.log(`${n.role?.value}  "${n.name?.value ?? ''}"  ${props}`);
  }
}
ws.close(); chrome.kill();
