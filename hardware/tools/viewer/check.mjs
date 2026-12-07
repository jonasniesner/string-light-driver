// Headless check of the generated pages: console errors, horizontal overflow, screenshots at 1280 and 400 px.
//   node hardware/tools/viewer/check.mjs <page.html> [--click "<js>"]... [--shots DIR]
// Needs chromium on PATH and Node >= 22 (global WebSocket). Each --click is evaluated after load, in order.
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, basename } from 'node:path';

const args = process.argv.slice(2);
const page = resolve(args[0]);
const clicks = [];
let shots = tmpdir();
for (let i = 1; i < args.length; i++) {
  if (args[i] === '--click') clicks.push(args[++i]);
  else if (args[i] === '--shots') shots = args[++i];
}
const port = 9300 + Math.floor(Math.random() * 500);
const prof = mkdtempSync(join(tmpdir(), 'slv-chrome-'));
const chrome = spawn('chromium', ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`,
  '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--no-first-run', '--hide-scrollbars', 'about:blank'],
  { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page'); } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pending = new Map(); const errors = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  if (m.method === 'Runtime.exceptionThrown') errors.push('exception: ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push('console.error: ' + m.params.args.map((a) => a.value ?? a.description).join(' '));
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') errors.push('log: ' + m.params.entry.text + ' ' + (m.params.entry.url || ''));
});
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const evaluate = async (expr) => (await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
let ok = true;
mkdirSync(shots, { recursive: true });
for (const width of [1280, 400]) {
  await send('Emulation.setDeviceMetricsOverride', { width, height: width > 500 ? 900 : 860, deviceScaleFactor: 1, mobile: width < 500 });
  await send('Page.navigate', { url: 'file://' + page });
  await sleep(6000);
  for (const c of clicks) { const v = await evaluate(c); console.log(`  [${width}] ${c} -> ${JSON.stringify(v)}`); await sleep(800); }
  const ov = await evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth');
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  const f = join(shots, `${basename(page, '.html')}-${width}.png`);
  writeFileSync(f, Buffer.from(shot.result.data, 'base64'));
  console.log(`${width}px: horizontal overflow ${ov}px, screenshot ${f}`);
  if (ov > 0) ok = false;
}
if (errors.length) { ok = false; console.log('ERRORS:\n  ' + errors.join('\n  ')); } else console.log('no console errors');
ws.close(); chrome.kill();
process.exit(ok ? 0 : 1);
