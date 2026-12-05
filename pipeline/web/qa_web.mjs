// Проверка 3D-просмотра «как видит человек»: страница открывается в настоящем Chrome без окна,
// считаются ошибки консоли и снимаются кадры всех точек обзора днём и вечером, двери и «сесть».
//
//   node pipeline/web/qa_web.mjs <папка web> <папка для результатов>
//
// Нужны Node 22+ и Chrome (или Chromium). Путь к браузеру можно задать переменной CHROME.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const webDir = path.resolve(process.argv[2] || 'web');
const outDir = path.resolve(process.argv[3] || 'qa');
const shotDir = path.join(outDir, 'web');
fs.mkdirSync(shotDir, { recursive: true });

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
               '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary' };
const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const file = path.join(webDir, rel === '/' ? 'index.html' : rel);
  if (!file.startsWith(webDir) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}/`;

const candidates = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium', 'google-chrome', 'chromium', 'chromium-browser',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'].filter(Boolean);
const chromePath = candidates.find((c) => !c.includes('/') && !c.includes('\\') ? true : fs.existsSync(c));
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'kit-chrome-'));
const chrome = spawn(chromePath, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
  '--window-size=1600,1000', '--hide-scrollbars', '--no-first-run', '--no-default-browser-check', '--ignore-gpu-blocklist',
  '--enable-webgl', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const wsBrowser = await new Promise((resolve, reject) => {
  let buf = '';
  const timer = setTimeout(() => reject(new Error('Chrome не запустился')), 20000);
  chrome.stderr.on('data', (d) => {
    buf += d;
    const m = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
    if (m) { clearTimeout(timer); resolve(m[1]); }
  });
  chrome.on('error', reject);
});
const port = new URL(wsBrowser).port;
const target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => { ws.onopen = r; });
let seq = 0;
const waiting = new Map();
const errors = [];
let consoleMessages = 0;
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && waiting.has(msg.id)) { waiting.get(msg.id)(msg); waiting.delete(msg.id); return; }
  if (msg.method === 'Runtime.consoleAPICalled') {
    consoleMessages++;
    if (['error', 'assert'].includes(msg.params.type)) errors.push({ kind: 'console.' + msg.params.type, text: msg.params.args.map((a) => a.value ?? a.description ?? '').join(' ') });
  }
  if (msg.method === 'Runtime.exceptionThrown') errors.push({ kind: 'exception', text: msg.params.exceptionDetails.exception?.description || msg.params.exceptionDetails.text });
  if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') errors.push({ kind: 'log', text: msg.params.entry.text + ' ' + (msg.params.entry.url || '') });
};
const send = (method, params = {}) => new Promise((resolve) => { const id = ++seq; waiting.set(id, resolve); ws.send(JSON.stringify({ id, method, params })); });
const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result?.result?.value;
const settle = () => evaluate('new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 120))))');

for (const m of ['Runtime.enable', 'Log.enable', 'Page.enable', 'Network.enable']) await send(m);
let bytes = 0, resources = 0;
const prev = ws.onmessage;
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.method === 'Network.loadingFinished') { bytes += msg.params.encodedDataLength; resources++; }
  prev(ev);
};
const t0 = Date.now();
await send('Page.navigate', { url: base + '?shot=1' });
let ready = false;
for (let i = 0; i < 300 && !ready; i++) { ready = (await evaluate("document.body && document.body.dataset.ready === '1'")) === true; if (!ready) await new Promise((r) => setTimeout(r, 100)); }
const loadMs = Date.now() - t0;

const shots = [];
async function shot(name) {
  await settle();
  const r = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(shotDir, name + '.png'), Buffer.from(r.result.data, 'base64'));
  shots.push(`web/${name}.png`);
}
let info = null;
if (ready) {
  info = await evaluate('window.__viewer.info()');
  for (const id of info.stops) for (const mode of ['day', 'evening']) {
    await evaluate(`window.__viewer.goStop(${JSON.stringify(id)}); window.__viewer.setMode(${JSON.stringify(mode)})`);
    await shot(`${id}_${mode}`);
  }
  for (const r of info.rooms) for (const yaw of [0, 90, 180, 270]) {       // каждая комната в четыре стороны: ищем чёрные пятна
    await evaluate(`window.__viewer.setMode('evening'); window.__viewer.look(${r.center[0]}, ${r.center[1]}, ${yaw})`);
    await shot(`room_${r.id}_${yaw}`);
  }
  if (info.stops.length) { await evaluate(`window.__viewer.goStop(${JSON.stringify(info.stops[0])}); window.__viewer.setDoors(true)`); await shot('doors_open'); await evaluate('window.__viewer.setDoors(false)'); }
  if (info.seats.length) { await evaluate(`window.__viewer.setMode('day'); window.__viewer.sit(${JSON.stringify(info.seats.includes('SOFA') ? 'SOFA' : info.seats[0])})`); await shot('sit'); }
  await evaluate("window.__viewer.setMode('day'); window.__viewer.setView('orbit')");
  await shot('orbit');
  info = await evaluate('window.__viewer.info()');
}
const result = { ok: ready && errors.length === 0, date: new Date().toISOString().slice(0, 10),
  how: 'Chrome без окна через DevTools Protocol, страница открыта с локального сервера', ready, loadMs,
  resources, bytes: Math.round(bytes), errors, console_messages: consoleMessages, shots,
  stats: info && { triangles: info.triangles, calls: info.calls, textures: info.textures, geometries: info.geometries },
  doors: info ? info.doors : [], seats: info ? info.seats : [] };
fs.writeFileSync(path.join(outDir, 'webcheck.json'), JSON.stringify(result, null, 1));
console.log('WEBCHECK', JSON.stringify({ ok: result.ok, ready, loadMs, errors: errors.length, shots: shots.length, bytes: result.bytes }));
if (errors.length) console.log(JSON.stringify(errors.slice(0, 5), null, 1));
ws.close();
chrome.kill();
server.close();
try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
process.exit(result.ok ? 0 : 1);
