// The clothing rail on phones: one garment faces you in its real photo, the others hang
// side-on around it. A swipe turns the next one to the front. Nothing is drawn in 3D here:
// the turned pictures were made beforehand (tools/make_turns.mjs), so the phone only moves them.
import { makePanel } from 'mf/panel';

const DESIGNS = JSON.parse(document.getElementById('rail-data').textContent);
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
const stage = document.getElementById('rail'), $ = id => document.getElementById('rail-' + id), strip = $('strip'), row = document.createElement('div');
row.className = 'clothes'; strip.append(row);
// The wall behind the clothes is two sheets: the new colour fades in over the old one. Fading a
// ready sheet costs the phone almost nothing; repainting the whole screen in every step did.
const walls = [0, 1].map(() => { const w = document.createElement('div'); w.className = 'wall'; return w; }); stage.prepend(...walls);
let wallColour = '';
function paintWall(colour) {
  if (colour === wallColour) return; const first = !wallColour; wallColour = colour; const [old, fresh] = walls; walls.reverse();
  old.style.zIndex = -2; fresh.style.zIndex = -1; fresh.style.backgroundColor = colour; fresh.getAnimations().forEach(a => a.cancel());
  if (!calm && !first) fresh.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 350, easing: 'ease' });
}
const thrifty = navigator.connection?.saveData;
stage.classList.add('is-flat');

// A light shade of the garment's own colour. White cloth gets a grey wall so it does not fade into it.
function wallFor(hex) {
  const [r, g, b] = (/^#[0-9a-f]{6}$/i.test(hex) ? hex : '#dcdad5').match(/[0-9a-f]{2}/gi).map(v => parseInt(v, 16) / 255);
  const hi = Math.max(r, g, b), lo = Math.min(r, g, b), d = hi - lo, l = (hi + lo) / 2, s = d ? d / (1 - Math.abs(2 * l - 1)) : 0;
  const h = !d ? 0 : 60 * (hi === r ? ((g - b) / d + 6) % 6 : hi === g ? (b - r) / d + 2 : (r - g) / d + 4), white = l > .9, grey = white || s < .12 || l < .13;
  return `hsl(${h.toFixed(0)} ${((grey ? .04 : Math.min(.5, .18 + s * .4)) * 100).toFixed(0)}% ${white ? 74 : l > .62 ? 90 : 84}%)`;
}
const dress = (design, i) => ({ ...design, ...design.colors[i], wall: wallFor(design.colors[i].hex) });
const photo = async url => { const img = new Image(); img.src = url; await img.decode(); return img; };

/* ---------- the garments: the photo, four steps of a turn, and the side view ---------- */
const STEPS = [15, 30, 45, 60], SIDE = 75, rad = d => d * Math.PI / 180;
const cell = d => (Math.cos(rad(d)) + .5 * Math.sin(rad(d))) * 1.04; // width of each picture, in photo widths
const seen = d => Math.cos(rad(d)) + .24 * Math.sin(rad(d));         // how wide the garment looks at that angle
const TOTAL = STEPS.reduce((t, d) => t + cell(d), 0);
const layer = (tag, name) => { const e = document.createElement(tag); e.className = name; e.draggable = false; return e; };

const items = DESIGNS.map(design => {
  const slide = layer('div', 'slide' + (design.bottom ? ' is-bottom' : '')), hanger = layer('div', 'hanger'), cloth = layer('button', 'cloth'), front = layer('div', 'front'), img = layer('img', ''), side = layer('img', 'side');
  cloth.type = 'button'; cloth.setAttribute('aria-label', design.name); img.alt = design.name; side.alt = '';
  const steps = STEPS.map(() => layer('i', 'step')); front.append(img); cloth.append(side, ...steps.toReversed(), front); hanger.append(cloth); slide.append(hanger); row.append(slide);
  const it = { design, p: dress(design, 0), ci: 0, size: null, slide, hanger, cloth, img, front, side, steps, ratio: 0, turned: false, busy: false };
  img.onload = () => { it.ratio = img.naturalWidth / img.naturalHeight; fit(it); draw(); };
  side.onload = () => { it.ratio ||= side.naturalWidth / side.naturalHeight / (cell(SIDE) / 1.04); fit(it); draw(); };
  img.onerror = () => { if (!img.src) return; slide.remove(); items.splice(items.indexOf(it), 1); const at = list.indexOf(it); list = list.filter(x => x !== it); if (!list.length) return; if (at < act) act--; act = Math.min(act, list.length - 1); place(); settle(); };
  cloth.onclick = () => { if (dragged) return; const d = Math.round(away(list.indexOf(it))); if (d) go(d); else panel.openPhoto(it); };
  return it;
});
let touch = null, gliding = 0, unsettled = false;
let list = items, act = 0, pos = 0, box = { w: 0, h: 0 };
// Six or more garments go round without an end, so there is always one on either side.
const ring = () => list.length > 5, wrap = i => ((i % list.length) + list.length) % list.length;
const away = i => { const n = list.length, d = i - pos; return ring() ? ((d + n / 2) % n + n) % n - n / 2 : d; };
const near = k => ring() || (act + k >= 0 && act + k < list.length) ? list[wrap(act + k)] : null;

function fit(it) { // as tall as the space allows, but never wider than most of the screen
  if (!it.ratio || !box.w) return; const free = box.h - parseFloat(getComputedStyle(it.hanger).paddingTop), h = Math.min(free, box.w * .7 / it.ratio), w = h * it.ratio; it.cloth.style.width = `${w}px`; it.cloth.style.height = `${h}px`;
  const put = (e, d) => { e.style.width = `${w * cell(d)}px`; e.style.left = `${w * (1 - cell(d)) / 2}px`; }; put(it.side, SIDE); let x = 0;
  it.steps.forEach((e, i) => { put(e, STEPS[i]); e.style.backgroundSize = `${w * TOTAL}px 100%`; e.style.backgroundPosition = `${-x * w}px 0`; x += cell(STEPS[i]); });
}
const load = it => { if (it && !it.img.src) { it.img.src = it.p.cutout; it.img.decode().catch(() => {}); } };
const loadSide = it => { if (it?.p.side && !it.side.src) it.side.src = it.p.side; };
function loadTurn(it) {
  if (!it?.p.turn || it.turned) return; it.turned = true; const url = it.p.turn;
  photo(url).then(() => { if (it.p.turn !== url) return; it.steps.forEach(e => { e.style.backgroundImage = `url(${url})`; }); it.ready = true; draw(); if (!touch && !gliding) warmUp(); }).catch(() => { it.turned = false; });
}

/* ---------- drawing: everything follows one number, the place on the rail ---------- */
function show(e, seeing, stretch) {
  const o = seeing > .995 ? 1 : +seeing.toFixed(3), key = o ? `${o} ${stretch.toFixed(4)}` : ''; if (e.key === key) return; e.key = key;
  e.style.visibility = o ? 'visible' : 'hidden'; if (o) { e.style.opacity = o; e.style.transform = `scaleX(${stretch.toFixed(4)})`; }
}
function draw() {
  const first = Math.min(box.w * .375, 230), next = Math.min(box.w * .125, 78);
  list.forEach((it, i) => {
    const d = away(i), a = Math.abs(d), x = a <= 1 ? a * first : first + (a - 1) * next, on = it.ratio && x - 90 < box.w / 2;
    if (on && a < 1.6 !== it.close) { it.close = a < 1.6; it.slide.classList.toggle('is-close', it.close); }
    if (on !== it.on) { it.on = on; it.slide.style.visibility = on ? '' : 'hidden'; it.slide.classList.toggle('is-near', !!on); } if (!on) { [it.front, it.side, ...it.steps].forEach(e => show(e, 0, 1)); return; }
    const t = Math.min(1, a), turn = SIDE * t * t * (3 - 2 * t);
    it.slide.style.transform = `translate3d(${(Math.sign(d) * x).toFixed(2)}px,0,0) scale(${(1 - .12 * t).toFixed(4)})`; it.slide.style.zIndex = 50 - Math.round(a * 8);
    // the two pictures nearest to this angle, one melting into the other
    const has = [[0, it.front, it.img.naturalWidth], ...STEPS.map((s, k) => [s, it.steps[k], it.ready]), [SIDE, it.side, it.side.naturalWidth]].filter(q => q[2]);
    let k = has.length - 1; while (k > 0 && has[k][0] > turn) k--; const lo = has[k], hi = has[k + 1];
    const part = hi ? Math.max(0, Math.min(1, ((turn - lo[0]) / (hi[0] - lo[0]) - .2) / .6)) : 0;
    [it.front, it.side, ...it.steps].forEach(e => { if (e === lo?.[1]) show(e, part >= 1 ? 0 : 1, seen(turn) / seen(lo[0])); else if (e === hi?.[1]) show(e, part, seen(turn) / seen(hi[0])); else show(e, 0, 1); });
  });
}

const panel = makePanel({ stage, current: () => list[act], hold() {}, dye, busy: it => it.busy, leave });

// While the clothes move only the words and the wall change; settle() does the rest once they rest.
function announce() { const it = list[act]; paintWall(it.p.wall); stage.classList.toggle('long-name', it.p.name.length > 22); $('count').textContent = `${act + 1} / ${list.length}`; panel.title(); }

// A phone unpacks a picture the first time it is drawn, which used to hold up the first turn of
// a garment. So while the rail rests, the next ones are drawn once, too faint to see.
function warmUp() {
  clearTimeout(warmUp.t); const queue = [1, -1, 2, -2].map(near).filter((it, i, all) => it && all.indexOf(it) === i);
  const next = () => {
    if (touch || gliding) return; const it = queue.shift(); if (!it) return;
    const cold = [[it.front, it.img.naturalWidth], [it.side, it.side.naturalWidth], ...it.steps.map(e => [e, it.ready])].filter(([e, there]) => there && !e.key && e.warm !== it.p.cutout).map(q => q[0]);
    cold.forEach(e => { e.warm = it.p.cutout; e.key = 'warm'; e.style.visibility = 'visible'; e.style.opacity = .004; });
    if (cold.length) requestAnimationFrame(() => requestAnimationFrame(() => cold.forEach(e => { if (e.key === 'warm') show(e, 0, 1); })));
    warmUp.t = setTimeout(next, cold.length ? 90 : 0);
  };
  warmUp.t = setTimeout(next, 120);
}
function settle() {
  unsettled = false; const it = list[act], far = Math.min(5, 1 + Math.ceil(Math.max(0, box.w / 2 + 90 - box.w * .375) / Math.max(1, Math.min(box.w * .125, 78))));
  load(it); for (let k = 1; k <= far; k++) { loadSide(near(k)); loadSide(near(-k)); if (!near(k)?.p.side) load(near(k)); if (!near(-k)?.p.side) load(near(-k)); }
  [1, -1, 2, -2].forEach(k => load(near(k))); [0, 1, -1, 2, -2].forEach(k => { loadSide(near(k)); loadTurn(near(k)); });
  announce(); panel.show(); list.forEach(x => { const say = x === it ? `${x.design.name}: see the photo` : x.design.name; if (x.said !== say) { x.said = say; x.cloth.setAttribute('aria-label', say); } }); warmUp();
  // once somebody stays with a garment, its other colours are fetched, so they change at a touch
  clearTimeout(settle.t); if (!thrifty) settle.t = setTimeout(() => it.design.colors.forEach(c => { new Image().src = c.cutout; }), 1200);
}
// a small swing on the hanger as the garment arrives
const swing = (it, way) => { if (!calm) it.hanger.animate([0, 1.6, -.5, 0].map(a => ({ rotate: `${a * way}deg` })), { duration: 750, easing: 'ease-in-out' }); };

/* ---------- moving: the rail follows the finger, then glides once to exactly one garment ---------- */
let dragged = false;
const stop = () => { cancelAnimationFrame(gliding); gliding = 0; };
function place() { stop(); pos = act; draw(); }
function glide(to, ms) {
  stop(); const from = pos, begun = performance.now(); if (calm || Math.abs(to - from) < .002) { pos = act; draw(); if (unsettled) settle(); return; }
  const tick = now => { const t = Math.min(1, Math.max(0, now - begun) / ms); pos = from + (to - from) * (1 - (1 - t) ** 3); if (t < 1) gliding = requestAnimationFrame(tick); else { gliding = 0; pos = act; } draw(); if (!gliding && unsettled) settle(); };
  gliding = requestAnimationFrame(tick);
}
// k garments further (or back); the rail always takes the short way there
function go(k, ms = 380) {
  const n = list.length, to = ring() ? wrap(act + k) : Math.max(0, Math.min(n - 1, act + k)), base = act; if (to === act) return glide(pos + away(act), 240);
  act = to; unsettled = true; announce(); const goal = pos + away(to); if (Math.abs(goal - pos) > 4) { place(); settle(); } else glide(goal, ms); swing(list[act], Math.sign(k) || Math.sign(to - base));
}
strip.addEventListener('pointerdown', e => {
  dragged = false; if (!e.isPrimary || e.button) return;
  touch = { id: e.pointerId, x: e.clientX, y: e.clientY, start: pos, on: false, last: e.clientX, t: e.timeStamp, v: 0 };
});
strip.addEventListener('pointermove', e => {
  if (!touch || e.pointerId !== touch.id) return; const dx = e.clientX - touch.x;
  if (!touch.on) { if (Math.abs(dx) < 8 || Math.abs(dx) < Math.abs(e.clientY - touch.y)) return; stop(); touch.on = dragged = true; clearTimeout(warmUp.t); touch.x = e.clientX; touch.start = pos; touch.home = pos + away(act); try { strip.setPointerCapture(e.pointerId); } catch {} return; }
  const dt = e.timeStamp - touch.t; if (dt > 0) { touch.v = touch.v * .5 + (e.clientX - touch.last) / dt * .5; touch.last = e.clientX; touch.t = e.timeStamp; }
  // a pull never goes past the next garment, and a short row resists at its ends
  let p = Math.max(touch.home - 1, Math.min(touch.home + 1, touch.start - dx / Math.min(box.w * .5, 300))); const end = list.length - 1;
  if (!ring()) { if (p < 0) p *= .3; if (p > end) p = end + (p - end) * .3; } pos = p; cancelAnimationFrame(touch.frame); touch.frame = requestAnimationFrame(draw);
});
function release(e) {
  if (!touch || e.pointerId !== touch.id) return; const { on, v, t, home, frame } = touch; touch = null; if (!on) return; cancelAnimationFrame(frame);
  const off = pos - home, speed = e.timeStamp - t > 90 ? 0 : -v, k = Math.abs(speed) > .3 && Math.abs(off) > .18 ? (Math.sign(speed) === Math.sign(off) ? Math.sign(off) : 0) : Math.abs(off) > .3 ? Math.sign(off) : 0;
  if (k && (ring() || (act + k >= 0 && act + k < list.length))) go(k, 320); else glide(home, 240);
}
strip.addEventListener('pointerup', release); strip.addEventListener('pointercancel', release);
const turnTo = k => go(!ring() && (act + k < 0 || act + k >= list.length) ? -k * (list.length - 1) : k);
$('prev').onclick = () => turnTo(-1); $('next').onclick = () => turnTo(1);
strip.addEventListener('keydown', e => { if (e.key === 'ArrowRight') turnTo(1); if (e.key === 'ArrowLeft') turnTo(-1); });
// a turned phone changes the sizes, never the place on the rail
new ResizeObserver(() => { const w = strip.clientWidth, h = strip.clientHeight; if (w === box.w && h === box.h) return; box = { w, h }; items.forEach(fit); draw(); }).observe(strip);

function choose(c) {
  [...$('nav').children].forEach(b => { const on = b.textContent === c; b.setAttribute('aria-pressed', on); if (on) $('nav').scrollTo({ left: b.offsetLeft - $('nav').clientWidth / 2 + b.offsetWidth / 2, behavior: 'smooth' }); });
  list = c === 'All' ? [...items] : items.filter(it => it.design.category === c); items.forEach(it => { it.slide.hidden = !list.includes(it); });
  act = 0; touch = null; place(); settle(); swing(list[0], 1);
}
['All', ...new Set(DESIGNS.map(d => d.category))].forEach(c => { const b = document.createElement('button'); b.type = 'button'; b.textContent = c; b.onclick = () => choose(c); $('nav').append(b); });

// Another colour: the garment turns once on its hanger and comes round in the new cloth.
async function dye(it, i) {
  if (i === it.ci || it.busy) return; it.busy = true;
  const p = dress(it.design, i), size = it.size == null ? null : it.p.sizes[it.size][0];
  try {
    await photo(p.cutout);
    if (!calm && !panel.viewer.open) await it.cloth.animate([{ scale: '1 1' }, { scale: '0 1' }], { duration: 130, easing: 'ease-in' }).finished;
    it.p = p; it.ci = i; it.ready = it.turned = false; it.side.removeAttribute('src'); it.img.src = p.cutout; const k = p.sizes.findIndex(([name, left]) => name === size && left); it.size = k < 0 ? null : k;
    if (!calm && !panel.viewer.open) it.cloth.animate([{ scale: '0 1' }, { scale: '1 1' }], { duration: 190, easing: 'ease-out' });
    if (list[act] === it) { settle(); if (panel.viewer.open) panel.fillViewer(it); }
  } catch { if (list[act] === it) $('stock').textContent = 'This colour could not be loaded'; }
  finally { it.busy = false; }
}

// Added to the cart: the garment leaves its hanger, flies to the cart, and a new one drops in.
async function leave(it) {
  if (calm || panel.viewer.open) return panel.land(it);
  it.busy = true; const a = it.cloth.getBoundingClientRect(), b = (document.querySelector('.offcanvas__cart, .js-cart-count:not([hidden])') || stage).getBoundingClientRect();
  const icon = [...document.querySelectorAll('.js-cart-count')].map(e => e.getBoundingClientRect()).find(q => q.width) || b;
  await it.cloth.animate([{ transform: 'none', opacity: 1 }, { transform: `translate(${icon.x + icon.width / 2 - a.x - a.width / 2}px,${icon.y - a.y - a.height / 2}px) scale(.06)`, opacity: .9 }], { duration: 560, easing: 'cubic-bezier(.5,0,.8,.6)' }).finished;
  panel.land(it); await it.cloth.animate([{ transform: 'translateY(-110%)' }, { transform: 'none' }], { duration: 420, easing: 'cubic-bezier(.2,.9,.3,1.15)' }).finished; it.busy = false;
}

if (!items.length) throw new Error('nothing to hang');
box = { w: strip.clientWidth, h: strip.clientHeight }; choose('All'); $('load').classList.add('done');
