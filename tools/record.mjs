// The README's frames, from the seven pieces themselves, without a window (headless Chrome with the GPU).
//   node tools/record.mjs <dive|strip> <piece> [...]   ->  tools/src/<dive|strip>/<piece>/0000.jpg …
// Each piece runs its own dev server; its address is in SERVERS (or in the variable of the same name, in capitals).
// What is recorded, from which moment to which, is in tools/clips.json.
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const SERVERS = { Espacio: 6311, Tiempo: 5193, Destino: 6322, Infinito: 6333, Mente: 6344, Abismo: 5206, Vida: 6355 };
const [kind, ...pieces] = process.argv.slice(2), all = JSON.parse(readFileSync(new URL('./clips.json', import.meta.url)))[kind];

async function chrome(w, h) {
  const port = 30000 + Math.floor(Math.random() * 20000);
  const p = spawn(process.env.CHROME ?? 'C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${join(tmpdir(), `perfil-${port}`)}`, `--window-size=${w},${h}`, '--ignore-gpu-blocklist', '--force_high_performance_gpu', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
  let page;
  for (let i = 0; i < 60 && !page; i++) { await sleep(200); try { page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page'); } catch { /* not up yet */ } }
  const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r));
  let id = 0; const wait = new Map(); ws.onmessage = (e) => { const m = JSON.parse(e.data); wait.get(m.id)?.(m); wait.delete(m.id); };
  const send = (method, params = {}) => new Promise((r) => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  const run = async (expression) => { const m = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (m.result?.exceptionDetails) throw new Error(m.result.exceptionDetails.exception?.description ?? 'eval'); return m.result?.result?.value; };
  return { send, run, close: () => { void send('Browser.close'); return sleep(300); }, p };
}

for (const piece of pieces) {
  const { n, w, h } = all, { de, a, acto } = all[piece], api = piece === 'Tiempo' ? 'prueba' : 'viaje';
  const dir = new URL(`./src/${kind}/${piece}/`, import.meta.url); mkdirSync(dir, { recursive: true });
  const c = await chrome(1600, 900);
  await c.send('Page.navigate', { url: `http://localhost:${process.env[piece.toUpperCase()] ?? SERVERS[piece]}/index.html?debug&cap=${w}x${h}&lang=en&final=frio${piece === 'Abismo' ? '&calidad=0' : ''}` });
  for (let i = 0; i < 300 && !(await c.run(`typeof ${api} !== 'undefined'`).catch(() => false)); i++) await sleep(200);
  if (api === 'viaje') await c.run('(async () => { await viaje.listo?.(); viaje.grabar(); })()');
  await c.run(`window.shot = async (b, t) => {
    let cv;
    if (${api === 'prueba'}) { if (!window.on) { await prueba.foto('${acto}'); window.on = prueba.viaje().find((x) => x[0] === '${acto}')[1]; } prueba.pinta(window.on + b, t); cv = document.querySelector('#scene') ?? document.querySelector('canvas'); }
    else if (viaje.pinta) { viaje.pinta(b, t); cv = document.querySelector('#scene'); }
    else { if (viaje.trae && !window.on) { await viaje.trae([${de}, ${(de + a) / 2}, ${a}]); window.on = 1; } if (viaje.foto) cv = viaje.foto(b, t, false); else return viaje.jpg(b, t, 0.94); }
    return cv.toDataURL('image/jpeg', 0.94);
  }; 0`);
  for (let i = -6; i < n; i++) { // (a few before the first, unseen: some of what is drawn remembers the frame before)
    const q = Math.max(i, 0) / (n - 1), u = await c.run(`shot(${de + (a - de) * q}, ${60 + i / 30})`);
    if (i >= 0) writeFileSync(new URL(`${String(i).padStart(4, '0')}.jpg`, dir), Buffer.from(u.split(',')[1], 'base64'));
  }
  console.log(kind, piece, n); await c.close();
}
process.exit(0);
