// Makes the turned pictures for the phone rail from the cut-out photos, with the same 3D garment
// the wide-screen rail uses. For every <name>-cut.webp in seed_photos it writes
//   <name>-side.webp  the garment hanging side-on (75 degrees), 1000 px tall
//   <name>-turn.webp  four steps in between (15, 30, 45, 60 degrees) next to each other, 520 px tall
// Needs the shop running on localhost:8000 and Chrome.  node tools/make_turns.mjs [name ...]
import { spawn } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const DIR = join(import.meta.dirname, '..', 'seed_photos'), SITE = 'http://localhost:8000', PORT = 9555;
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const NOT_ON_RAIL = /^(tie|gum|brogue|chelsea|court|loafer|derby|canvas|slide|toe)-/; // these stand on a shelf
const only = process.argv.slice(2);
const names = readdirSync(DIR).filter(f => f.endsWith('-cut.webp')).map(f => f.slice(0, -9)).filter(n => only.length ? only.includes(n) : !NOT_ON_RAIL.test(n));
const sleep = ms => new Promise(r => setTimeout(r, ms));

// runs in the page
async function setup() {
  const THREE = await import('three'), { buildPhotoGarment } = await import('mf/garment');
  const canvas = document.createElement('canvas'), renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true }), plain = new THREE.MeshBasicMaterial();
  window.turn = async (cutout, bottom) => {
    const p = { cutout, bottom, detail: 170 }, g = await buildPhotoGarment(p, plain, plain), scene = new THREE.Scene(), spin = new THREE.Group(), body = g.cloth.children[0];
    body.geometry.computeBoundingBox(); const b = body.geometry.boundingBox, W = p.w, H = W * g.textures[0].image.height / g.textures[0].image.width;
    body.position.x = -(b.min.x + b.max.x) / 2; spin.add(body);
    if (bottom) { const bar = new THREE.Mesh(new THREE.CylinderGeometry(.018, .018, W * .96, 20), new THREE.MeshBasicMaterial({ color: '#a8743f', toneMapped: false })); bar.rotation.z = Math.PI / 2; bar.position.y = .008; spin.add(bar); }
    scene.add(spin);
    const shoot = (deg, height) => { // a cell as wide as the phone page expects: photo width x (cos + .5 sin) x 1.04
      const a = deg * Math.PI / 180, w = W * (Math.cos(a) + .5 * Math.sin(a)) * 1.04, top = H * .04, cam = new THREE.OrthographicCamera(-w / 2, w / 2, top, -H, -5, 5), px = height * 1.04, pw = Math.round(px * w / (H + top));
      renderer.setSize(pw * 2, Math.round(px) * 2, false); renderer.setClearColor(0, 0); spin.rotation.y = -a; renderer.render(scene, cam);
      const c = document.createElement('canvas'); c.width = pw; c.height = Math.round(px); const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(canvas, 0, 0, c.width, c.height); return c;
    };
    const side = shoot(75, 1000), steps = [15, 30, 45, 60].map(d => shoot(d, 520)), row = document.createElement('canvas');
    row.width = steps.reduce((t, c) => t + c.width, 0); row.height = steps[0].height; let x = 0; for (const c of steps) { row.getContext('2d').drawImage(c, x, 0); x += c.width; }
    body.geometry.dispose(); g.textures.forEach(t => t.dispose()); return [side.toDataURL('image/webp', .84), row.toDataURL('image/webp', .78)];
  };
  return true;
}

const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), 'turns-'))}`, '--no-first-run', '--window-size=1200,900', 'about:blank'], { stdio: 'ignore' });
try {
  let page; for (let i = 0; i < 40 && !page; i++) { await sleep(250); try { page = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find(t => t.type === 'page'); } catch {} }
  const ws = new WebSocket(page.webSocketDebuggerUrl), wait = {}; let id = 0; await new Promise(r => { ws.onopen = r; });
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) wait[m.id]?.(m.result); };
  const call = (method, params = {}) => new Promise(r => { wait[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
  const run = async expression => { const r = await call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description); return r.result.value; };
  await call('Page.navigate', { url: SITE }); await sleep(2500); await run(`(${setup})()`);
  let total = 0;
  for (const n of names) {
    const cut = 'data:image/webp;base64,' + readFileSync(join(DIR, `${n}-cut.webp`)).toString('base64'), bottom = /^(jeans|baggy|formal|cargo)/.test(n);
    const [side, row] = (await run(`turn(${JSON.stringify(cut)}, ${bottom})`)).map(u => Buffer.from(u.split(',')[1], 'base64'));
    writeFileSync(join(DIR, `${n}-side.webp`), side); writeFileSync(join(DIR, `${n}-turn.webp`), row); total += side.length + row.length;
  }
  console.log(`${names.length} garments, ${(total / 1e6).toFixed(1)} MB`);
} finally { chrome.kill(); }
