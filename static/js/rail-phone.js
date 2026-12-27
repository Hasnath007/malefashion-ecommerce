// The clothing rail on phones: the real photos hang from the rail, one at a time.
// The browser's own scrolling moves them, so a swipe is as smooth as the phone itself.
import { makePanel } from 'mf/panel';

const DESIGNS = JSON.parse(document.getElementById('rail-data').textContent);
const stage = document.getElementById('rail'), $ = id => document.getElementById('rail-' + id), strip = $('strip');
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, thrifty = navigator.connection?.saveData;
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

const items = DESIGNS.map(design => {
  const slide = document.createElement('div'), cloth = document.createElement('button'), img = document.createElement('img');
  slide.className = 'slide' + (design.bottom ? ' is-bottom' : ''); cloth.type = 'button'; cloth.className = 'cloth'; img.alt = design.name; img.draggable = false; img.decoding = 'async';
  cloth.setAttribute('aria-label', `${design.name}: see the photo`); cloth.append(img); slide.append(cloth); strip.append(slide);
  const it = { design, p: dress(design, 0), ci: 0, size: null, slide, cloth, img, busy: false };
  img.onerror = () => { if (!img.src) return; slide.remove(); items.splice(items.indexOf(it), 1); list = list.filter(x => x !== it); act = Math.min(act, list.length - 1); if (list.length) settle(true); };
  cloth.onclick = () => panel.openPhoto(it);
  return it;
});
let list = items, act = 0;
const load = it => { if (it && !it.img.src) it.img.src = it.p.cutout; };

const panel = makePanel({ stage, current: () => list[act], hold() {}, dye, busy: it => it.busy, leave });

function settle() {
  const it = list[act]; [0, 1, -1, 2].forEach(k => load(list[act + k])); stage.style.backgroundColor = it.p.wall; $('count').textContent = `${act + 1} / ${list.length}`; panel.show();
  // once somebody stays with a garment, its other colours are fetched, so they change at a touch
  clearTimeout(settle.t); if (!thrifty) settle.t = setTimeout(() => it.design.colors.forEach(c => { new Image().src = c.cutout; }), 1200);
}
// a small swing on the hanger as the garment arrives
const swing = (it, way) => { if (!calm) it.slide.animate([0, 3.2, -2, 1.1, -.5, 0].map(a => ({ rotate: `${a * way}deg` })), { duration: 1100, easing: 'ease-out' }); };
let waiting = false;
strip.addEventListener('scroll', () => {
  if (waiting) return; waiting = true;
  requestAnimationFrame(() => { waiting = false; const i = Math.max(0, Math.min(list.length - 1, Math.round(strip.scrollLeft / strip.clientWidth))); if (i === act) return; const way = Math.sign(i - act); act = i; settle(); swing(list[i], way); });
}, { passive: true });
function go(i) { const n = list.length, to = (i + n) % n; load(list[to]); strip.scrollTo({ left: to * strip.clientWidth, behavior: calm || Math.abs(to - act) > 1 ? 'instant' : 'smooth' }); }
$('prev').onclick = () => go(act - 1); $('next').onclick = () => go(act + 1);
addEventListener('resize', () => strip.scrollTo({ left: act * strip.clientWidth, behavior: 'instant' }));

function choose(c) {
  [...$('nav').children].forEach(b => { const on = b.textContent === c; b.setAttribute('aria-pressed', on); if (on) $('nav').scrollTo({ left: b.offsetLeft - $('nav').clientWidth / 2 + b.offsetWidth / 2, behavior: 'smooth' }); });
  list = c === 'All' ? [...items] : items.filter(it => it.design.category === c); items.forEach(it => { it.slide.hidden = !list.includes(it); });
  act = 0; strip.scrollTo({ left: 0, behavior: 'instant' }); settle(); swing(list[0], 1);
}
['All', ...new Set(DESIGNS.map(d => d.category))].forEach(c => { const b = document.createElement('button'); b.type = 'button'; b.textContent = c; b.onclick = () => choose(c); $('nav').append(b); });

// Another colour: the garment turns once on its hanger and comes round in the new cloth.
async function dye(it, i) {
  if (i === it.ci || it.busy) return; it.busy = true;
  const p = dress(it.design, i), size = it.size == null ? null : it.p.sizes[it.size][0];
  try {
    await photo(p.cutout);
    if (!calm && !panel.viewer.open) await it.cloth.animate([{ scale: '1 1' }, { scale: '0 1' }], { duration: 130, easing: 'ease-in' }).finished;
    it.img.src = p.cutout; it.p = p; it.ci = i; const k = p.sizes.findIndex(([name, left]) => name === size && left); it.size = k < 0 ? null : k;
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
choose('All'); $('load').classList.add('done');
