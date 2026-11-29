// Keyboard test for the certificate/diploma dialogs, using real key events via the Chrome DevTools protocol.
// usage: node --experimental-websocket tools/keytest.mjs <page.html> <dialog id> [width]
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import path from 'node:path';

const [page, dialogId, width = '1440'] = process.argv.slice(2);
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9333 + Math.floor(Math.random() * 500);
const url = pathToFileURL(path.resolve(page)).href;
const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', `--remote-debugging-port=${PORT}`,
  `--window-size=${width},900`, '--user-data-dir=' + path.resolve('tools/.chrome-profile'), 'about:blank']);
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
const evaluate = async (expr) => (await send('Runtime.evaluate', { expression: expr, returnByValue: true })).result.value;
const key = async (k, shift = false) => {
  const code = { Tab: 9, Escape: 27 }[k];
  const mods = shift ? 8 : 0;
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: k, code: k, windowsVirtualKeyCode: code, modifiers: mods });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code: k, windowsVirtualKeyCode: code, modifiers: mods });
  await sleep(80);
};
const where = () => evaluate(`(() => { const a = document.activeElement; const d = a && a.closest('dialog');
  return (d ? 'IN DIALOG ' : 'OUTSIDE   ') + a.tagName.toLowerCase() + ' "' + (a.getAttribute('aria-label') || a.textContent).trim().replace(/\\s+/g,' ').slice(0, 40) + '"'; })()`);

await send('Page.enable');
await send('Page.navigate', { url });
await sleep(2500);
// open the dialog from its trigger, as a keyboard user would (focus + Enter is equivalent to click)
console.log('trigger:', await evaluate(`(() => { const t = document.querySelector('[data-dialog="${dialogId}"]'); t.focus(); t.click(); return t.getAttribute('aria-label') || t.textContent.trim(); })()`));
await sleep(300);
console.log('open:', await evaluate(`document.getElementById('${dialogId}').open`), '| page inert:', await evaluate(`document.querySelector('body > div').inert`));
console.log('after open      ->', await where());
for (let i = 1; i <= 4; i++) { await key('Tab'); console.log(`Tab ${i}           ->`, await where()); }
for (let i = 1; i <= 3; i++) { await key('Tab', true); console.log(`Shift+Tab ${i}     ->`, await where()); }
await key('Escape');
console.log('Escape: open =', await evaluate(`document.getElementById('${dialogId}').open`), '| page inert:', await evaluate(`document.querySelector('body > div').inert`));
console.log('focus returned  ->', await where());
ws.close(); chrome.kill();
