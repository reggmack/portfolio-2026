// Focus an element with real Tab presses and screenshot the area around it.
// usage: node --experimental-websocket tools/focusshot.mjs <page.html> "<text the element starts with>" <out.png> [width]
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
const [page, needle, out, width = '1440'] = process.argv.slice(2);
const PORT = 9600 + Math.floor(Math.random() * 300);
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', '--disable-gpu', '--hide-scrollbars',
  `--remote-debugging-port=${PORT}`, '--user-data-dir=' + path.resolve('tools/.chrome-profile-fs'), 'about:blank']);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) { await sleep(200); try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pending = new Map();
ws.addEventListener('message', (m) => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (e) => (await send('Runtime.evaluate', { expression: e, returnByValue: true })).result.value;
await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: +width, height: 900, deviceScaleFactor: 2, mobile: false });
await send('Page.navigate', { url: pathToFileURL(path.resolve(page)).href });
await sleep(2500);
for (let i = 0; i < 40; i++) {
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
  await sleep(40);
  if (await ev(`(document.activeElement.textContent||'').includes(${JSON.stringify(needle)})`)) break;
}
const r = await ev(`(() => { const b = document.activeElement.getBoundingClientRect(); return { x: b.left, y: b.top + scrollY, w: b.width, h: b.height, text: document.activeElement.textContent.trim() }; })()`);
console.log('focused:', r.text);
const shot = await send('Page.captureScreenshot', { format: 'png', clip: { x: Math.max(0, r.x - 20), y: Math.max(0, r.y - 20), width: r.w + 40, height: r.h + 60, scale: 1 }, captureBeyondViewport: true });
fs.writeFileSync(out, Buffer.from(shot.data, 'base64'));
ws.close(); chrome.kill();
