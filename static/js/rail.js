// The clothing rail on the home page: garments hang side-on, turn to face you one by one,
// twirl on a click, and leave their hanger when they go into the cart.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { buildPhotoGarment } from 'mf/garment';

// The designs come from the page (Firestore data). Each has its colours, and each colour
// its own photo, price and sizes as [name, how many left].
const DESIGNS = JSON.parse(document.getElementById('rail-data').textContent);
const taka = n => '৳' + Number(n).toLocaleString('en-US', { maximumFractionDigits: 2 });
const stage = document.getElementById('rail'), $ = id => document.getElementById('rail-' + id), calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
const mix = (a,b,t) => a + (b-a)*t;
// Phones get a lighter rail: simpler shapes, smaller photos, a smaller shadow and quicker moves.
const LITE = matchMedia('(max-width:820px), (pointer:coarse)').matches, QUICK = LITE ? 1.6 : 1;
const dress = (design, c) => ({ ...design, ...c, cutout: LITE ? c.small : c.cutout, detail: LITE ? 72 : 120 });
const hang = async p => { const g = await buildPhotoGarment(p, metal, wood); g.textures.forEach(t => renderer.initTexture(t)); return g; };

/* ---------- scene ---------- */
const canvas = $('c'), renderer = new THREE.WebGLRenderer({ canvas, antialias:true, powerPreference:'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, LITE ? 1.75 : 2));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = LITE ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = !LITE;
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.0;
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(24, 1, .1, 40);
const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .42;
const wallMat = new THREE.MeshStandardMaterial({ roughness:.95, envMapIntensity:.25, color:'#dcdad5', emissive:'#dcdad5', emissiveIntensity:.5 });
const wall = new THREE.Mesh(new THREE.PlaneGeometry(40, 20), wallMat); wall.position.z = -.62; wall.receiveShadow = true; scene.add(wall);
const key = new THREE.SpotLight('#fff1de', 66, 0, .27, 1, 2); key.position.set(-2.3, 3.1, 5.2); key.castShadow = true;
key.shadow.mapSize.setScalar(LITE ? 1024 : 2048); key.shadow.radius = 7; key.shadow.bias = -.0006; key.shadow.normalBias = .02; key.shadow.camera.near = 2; key.shadow.camera.far = 11;
scene.add(key, key.target);
const fill = new THREE.DirectionalLight('#dfe8ff', .55); fill.position.set(3, 1.5, 4); scene.add(fill);
const rim = new THREE.DirectionalLight('#ffffff', 1.1); rim.position.set(3, 2, -.4); scene.add(rim);
const metal = new THREE.MeshStandardMaterial({ color:'#d9bd86', metalness:1, roughness:.24 });
const wood = new THREE.MeshPhysicalMaterial({ color:'#a8743f', roughness:.42, clearcoat:.5, clearcoatRoughness:.3 });
const RAIL = 1.06, NECK = .8;
const railG = new THREE.CylinderGeometry(.021, .021, 40, 24); railG.rotateZ(Math.PI/2);
const rail = new THREE.Mesh(railG, metal); rail.position.y = RAIL; rail.castShadow = true; scene.add(rail);

function tagTexture(p) {
  const c = document.createElement('canvas'); c.width = 256; c.height = 384; const x = c.getContext('2d');
  x.fillStyle = '#e53637'; x.fillRect(0,0,256,384); x.fillStyle = '#7d1516'; x.beginPath(); x.arc(128,42,13,0,7); x.fill();
  x.fillStyle = '#fff'; x.textAlign = 'center'; const label = taka(p.price); x.font = `900 ${label.length > 5 ? 70 : 88}px "Nunito Sans",sans-serif`; x.fillText(label,128,226);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
async function makeItem(design) {
  const p = dress(design, design.colors[0]);
  const root = new THREE.Group(), spin = new THREE.Group(), g = await hang(p);
  // the hook stays over the rail; everything under it turns
  const R = .036, pts = [];
  for (let a = -.35; a <= Math.PI; a += .2) pts.push(new THREE.Vector3(0, Math.sin(a)*R, -Math.cos(a)*R));
  pts.push(new THREE.Vector3(0,-.03,R*.95), new THREE.Vector3(0,-.075,.004), new THREE.Vector3(0, NECK-RAIL+.005, 0));
  const hook = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 60, .0062, 10), metal); hook.castShadow = true;
  const tag = new THREE.Group(), card = new THREE.Mesh(new THREE.PlaneGeometry(.076,.114), new THREE.MeshStandardMaterial({ map:tagTexture(p), roughness:.6, side:THREE.DoubleSide })); card.position.y = -.1; card.castShadow = true;
  const str = new THREE.Mesh(new THREE.CylinderGeometry(.0015,.0015,.07,6), new THREE.MeshStandardMaterial({ color:'#f3f2ee' })); str.position.y = -.03; tag.add(card, str);
  tag.position.set(p.bottom ? .225 : .3, p.bottom ? -.03 : -.17, .155);
  g.cloth.add(tag);
  spin.position.y = NECK - RAIL; spin.add(g.cloth, g.hanger); root.add(hook, spin); root.position.y = RAIL; scene.add(root);
  return { design, p, ci:0, made:[g], root, spin, ...g, tag, x:0, vx:0, z:0, rot:REST, vr:0, seed:items.length*2.3, swing:0, vs:0, tw:0, open:0, fly:-1, on:true, size:null };
}
const REST = -1.31;
// The wall is a light shade of the garment's own colour. White cloth gets a grey wall so it does not fade into it.
function wallFor(hex, [r,g,b]) {
  const { h, s, l } = new THREE.Color(hex || `rgb(${r},${g},${b})`).getHSL({}, THREE.SRGBColorSpace), white = l>.9, grey = white || s<.12 || l<.13;
  return '#' + new THREE.Color().setHSL(h, grey ? .04 : Math.min(.5, .18 + s*.4), white ? .74 : l>.62 ? .9 : .84, THREE.SRGBColorSpace).getHexString();
}
let items = [], list = [], act = 0, scroll = 0, auto = true, wait = 0, view = { w:4, h:2.5 };

/* ---------- layout ---------- */
const STEP = .56, gap = () => Math.max(.16, list[act].p.w/2 - .3);
const baseX = i => (i - (list.length-1)/2) * STEP;
function wantScroll() { if (view.w < 2.8) return -baseX(act); const span = (list.length-1)/2*STEP + gap() + .25, room = Math.max(0, span - view.w/2); return Math.max(-room, Math.min(room, -baseX(act))); }
function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight; if (w!==size.w || h!==size.h) { size = { w, h }; renderer.setSize(w, h, false); } cam.aspect = w/h;
  const phone = w <= 820, box = stage.getBoundingClientRect(), under = $('nav').getBoundingClientRect().bottom - box.top + (phone ? 26 : 34);
  // on phones the whole garment ends above its name, however short the screen is
  buyTop = Math.min(buyTop, stage.querySelector('.buy').getBoundingClientRect().top - box.top); const room = buyTop - under - 6;
  view.h = Math.max(phone ? 1.72*h/Math.max(170, room) : 2.9, 1.52/cam.aspect); view.w = view.h*cam.aspect;
  const cy = RAIL + under/h*view.h - view.h/2, d = view.h/2/Math.tan(cam.fov*Math.PI/360); cam.position.set(0, cy, d); cam.lookAt(0, cy, 0); cam.updateProjectionMatrix(); target = wantScroll();
}
let size = {}, target = 0, ready = false, buyTop = 1e5; addEventListener('resize', () => { buyTop = 1e5; if (ready) resize(); });
new ResizeObserver(() => { if (ready && canvas.clientWidth <= 820) resize(); }).observe(stage.querySelector('.buy')); // a longer name takes more room

/* ---------- product panel ---------- */
const wallC = new THREE.Color('#dcdad5');
function show() {
  const it = list[act], p = it.p; wallC.set(p.wall); stage.style.setProperty('--wall-now', p.wall); $('what').classList.add('swap');
  clearTimeout(show.t); show.t = setTimeout(() => {
    $('name').textContent = p.name; $('price').textContent = taka(p.price); $('photos').hidden = false; stockText(it); $('what').classList.remove('swap');
  }, calm ? 0 : LITE ? 110 : 210);
  sizeButtons($('sizes'), it); colourButtons($('colors'), it);
}
function sizeButtons(box, it) {
  box.replaceChildren(...it.p.sizes.map(([name, left], i) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = name; b.disabled = !left; b.setAttribute('aria-pressed', it.size===i);
    b.onclick = () => { it.size = i; hold(); stage.querySelectorAll('.sizes').forEach(x => [...x.children].forEach((c,j) => c.setAttribute('aria-pressed', j===i))); stockText(it); }; return b; }));
}
function colourButtons(box, it) {
  box.hidden = it.design.colors.length < 2;
  box.replaceChildren(...it.design.colors.map((c,i) => { const b = document.createElement('button'); b.type = 'button'; b.title = c.color; b.setAttribute('aria-label', c.color); b.setAttribute('aria-pressed', i===it.ci); b.style.setProperty('--dye', c.hex);
    b.onclick = () => dye(it, i); return b; }));
}
// Another colour of the same design: the garment twirls and comes round in the new cloth.
async function dye(it, i) {
  if (i===it.ci || it.dyeing || it.fly>=0) return; it.dyeing = true; hold(12);
  const p = dress(it.design, it.design.colors[i]), size = it.size==null ? null : it.p.sizes[it.size][0];
  try {
    const g = it.made[i] ??= await hang(p); p.w ??= it.p.w; g.wall ??= wallFor(p.hex, g.colour);
    if (!calm && !viewer.open) { it.vr += 14; await new Promise(done => setTimeout(done, 240)); }
    it.spin.remove(it.cloth, it.hanger); it.spin.add(g.cloth, g.hanger); g.cloth.add(it.tag);
    Object.assign(it, { cloth:g.cloth, hanger:g.hanger, twist:g.twist, sway:g.sway, ci:i, p }); p.wall = g.wall;
    const k = p.sizes.findIndex(([name, left]) => name===size && left); it.size = k<0 ? null : k;
    if (list[act]===it) { show(); if (viewer.open) fillViewer(it); }
  } catch { if (list[act]===it) $('stock').textContent = 'This colour could not be loaded'; }
  finally { it.dyeing = false; }
}
function stockText(it) { const n = it.size==null ? null : it.p.sizes[it.size][1]; $('stock').textContent = $('vstock').textContent = n==null ? (it.p.color ? `${it.p.color}. Choose your size` : 'Choose your size') : n===0 ? 'Sold out in this size' : n<4 ? `Only ${n} left` : 'In stock'; }
function go(i, center=true) { const n = list.length; i = (i+n)%n; if (i===act && list[act].on) return; list[act].on = false; act = i; const it = list[i]; it.on = true; if (center) target = wantScroll(); wait = 0; show(); }
const hold = (s=9) => { wait = -s; };

function choose(c) {
  [...$('nav').children].forEach(b => b.setAttribute('aria-pressed', b.textContent===c));
  items.forEach(it => { it.on = false; }); list = c==='All' ? items : items.filter(it => it.p.category===c); if (!list.length) { list = items; c = 'All'; }
  list.forEach((it,i) => { if (!it.root.visible) { it.x = view.w/2 + 1 + i*STEP; it.vx = 0; it.root.visible = true; } });
  act = 0; scroll = target = wantScroll(); list[0].on = true; wait = 0; show();
}
['All', ...new Set(DESIGNS.map(p => p.category))].forEach(c => { const b = document.createElement('button'); b.textContent = c; b.onclick = () => choose(c); $('nav').append(b); });
$('prev').onclick = () => { go(act-1); hold(5); }; $('next').onclick = () => { go(act+1); hold(5); };
addEventListener('keydown', e => { if (viewer.open || !onScreen || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return; if (e.key==='ArrowRight') $('next').click(); if (e.key==='ArrowLeft') $('prev').click(); });

/* ---------- add to cart: the garment leaves its hanger ---------- */
let sending = false;
async function addToCart(say) {
  const it = list[act]; hold();
  if (it.size==null) { say('Choose a size first'); const box = viewer.open ? $('vsizes') : $('sizes'); box.classList.remove('ask'); void box.offsetWidth; box.classList.add('ask'); return false; }
  if (it.fly>=0 || it.dyeing || sending) return false;
  sending = true; stage.classList.add('sending');
  try {
    const body = new FormData(); body.append('size', it.p.sizes[it.size][0]); body.append('quantity', 1);
    const res = await fetch(it.p.add, { method:'POST', body, headers:{ Accept:'application/json', 'X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value } });
    const out = await res.json();
    if (!out.ok) { say(out.message); return false; }
    it.reply = out; if (calm || !it.root.visible) land(it); else { it.fly = 0; it.landed = false; }
    return true;
  } catch { say('Could not reach the shop. Please try again.'); return false; }
  finally { sending = false; stage.classList.remove('sending'); }
}
const tell = id => text => { $(id).textContent = text; };
$('add').onclick = () => addToCart(tell('stock'));
function land(it) {
  document.querySelectorAll('.js-cart-count').forEach(e => { e.textContent = it.reply.cart_count; e.classList.remove('hit'); void e.offsetWidth; e.classList.add('hit'); });
  document.querySelectorAll('.js-cart-total').forEach(e => { e.textContent = taka(it.reply.cart_total); });
  $('live').textContent = `${it.p.name} added to your cart`; if (list[act]===it) $('stock').textContent = 'Added to your cart';
}

/* ---------- the real photo: one twirl on the hanger, then the photo opens ---------- */
const viewer = $('viewer'), shot = $('shot');
function reveal() { const it = list[act]; hold(60); if (calm) return openPhoto(it); it.vr += 15; clearTimeout(reveal.t); reveal.t = setTimeout(() => openPhoto(it), 900); }
function openPhoto(it) { if (list[act]!==it || viewer.open) return; fillViewer(it); viewer.showModal(); hold(1e9); }
function fillViewer(it) {
  const p = it.p, url = p.photo;
  $('vname').textContent = p.name; $('vprice').textContent = taka(p.price); $('vmore').href = p.url; $('vabout').textContent = p.about; stockText(it); sizeButtons($('vsizes'), it); colourButtons($('vcolors'), it);
  shot.style.backgroundImage = `url(${url})`; const pic = new Image(); pic.onload = () => { shot.style.aspectRatio = pic.width/pic.height; $('thumbs').hidden = Math.max(pic.width, pic.height) < 900; }; pic.src = url;
  const views = [['Full photo',50,50,1],['Close-up',50,30,2.2],['Fabric',42,58,4]];
  $('thumbs').replaceChildren(...views.map(([label,x,y,z],i) => { const b = document.createElement('button'), pic = document.createElement('i'); b.append(pic, label);
    Object.assign(pic.style, { backgroundImage:`url(${url})`, backgroundSize: z===1 ? 'cover' : z*100+'%', backgroundPosition:`${x}% ${y}%` });
    b.onclick = () => { look(x,y,z,label); [...$('thumbs').children].forEach(c => c.setAttribute('aria-pressed', c===b)); }; b.setAttribute('aria-pressed', !i); return b; }));
  look(...views[0].slice(1), views[0][0]);
}
function look(x,y,z,label) { shot.style.backgroundSize = z*100+'%'; shot.style.backgroundPosition = `${x}% ${y}%`; shot.setAttribute('aria-label', `${list[act].p.name}: ${label}`); }
$('photos').onclick = () => { hold(60); openPhoto(list[act]); };
$('vclose').onclick = () => viewer.close();
viewer.addEventListener('click', e => { if (e.target===viewer) viewer.close(); });
viewer.addEventListener('close', () => hold(4));
$('vadd').onclick = async () => { if (await addToCart(tell('vstock'))) viewer.close(); };

/* ---------- pointer: hover opens, click twirls, drag turns, swipe browses ---------- */
const worldX = e => { const r = canvas.getBoundingClientRect(); return ((e.clientX-r.left)/r.width-.5)*view.w; };
const overRail = e => { const r = canvas.getBoundingClientRect(), y = (e.clientY-r.top)/r.height; return y>.12 && y<.8; };
function pick(e) { const x = worldX(e); if (Math.abs(x-list[act].x) < list[act].p.w/2+.05) return act; let b=-1, bd=.24; list.forEach((it,i) => { const d = Math.abs(it.x-x); if (d<bd) { bd=d; b=i; } }); return b; }
let down = null;
canvas.addEventListener('pointerdown', e => { const i = pick(e); down = { x:e.clientX, last:e.clientX, i, t:e.pointerType, moved:0 }; try { canvas.setPointerCapture(e.pointerId); } catch {} canvas.classList.add('drag'); hold(); });
canvas.addEventListener('pointermove', e => {
  if (down) { const dx = e.clientX-down.last; down.last = e.clientX; down.moved = Math.max(down.moved, Math.abs(e.clientX-down.x)); if (down.t!=='mouse' && !down.done && down.moved>26) { down.done = true; go(act + (e.clientX<down.x ? 1 : -1)); } if (down.i===act && down.t==='mouse') { const it = list[act]; it.rot += dx*.011; it.vr = dx*.35; } return; }
  if (e.pointerType==='mouse' && overRail(e)) { const i = pick(e); if (i>=0) { if (i!==act) go(i,false); hold(3); } }
});
const up = e => { if (!down) return; const d = down; down = null; canvas.classList.remove('drag');
  if (e.type==='pointercancel') return;
  if (d.moved<8) { if (d.i===act) reveal();  else if (d.i>=0) go(d.i); }
  };
canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);

/* ---------- motion ---------- */
let onScreen = true; new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; if (ready) renderer.setAnimationLoop(onScreen ? frame : null); }).observe(stage);
const v3 = new THREE.Vector3(), clock = new THREE.Clock();
function step(dt, t) {
  if (!down && !calm && !document.hidden && scrollY<60) { wait += dt; if (wait>3.4) go(act+1); }
  scroll = mix(scroll, target, 1-Math.exp(-dt*3.4*QUICK));
  for (const it of items) {
    const i = list.indexOf(it), here = i>=0, on = here && it.on;
    const goal = here ? baseX(i) + scroll + Math.sign(i-act)*gap() : -view.w/2-1.6;
    const ax = (goal-it.x)*46*QUICK*QUICK - it.vx*11*QUICK; it.vx += ax*dt; it.x += it.vx*dt;
    if (!here && it.x < -view.w/2-1) it.root.visible = false;
    if (!it.root.visible) continue;
    it.spin.visible = Math.abs(it.x) < view.w/2+.9; // nothing is drawn for clothes past the edge
    it.open = mix(it.open, on?1:0, 1-Math.exp(-dt*4.5*QUICK));
    // turn: a soft spring to the nearest front-facing (or resting) angle
    if (!(down && down.i===act && on && down.t==='mouse')) {
      const face = on ? 0 : REST - Math.atan(it.x/cam.position.z), tgt = face + Math.round((it.rot-face)/(Math.PI*2))*Math.PI*2;
      const free = Math.abs(it.vr)>7; it.vr += ((free?0:(tgt-it.rot)*19*QUICK*QUICK) - it.vr*(free?1.5:5*QUICK))*dt; it.rot += it.vr*dt;
    }
    it.tw = mix(it.tw, -it.vr*.075, 1-Math.exp(-dt*7));
    it.vs += (-it.swing*52 - it.vs*2.6 - ax*.035/(QUICK*QUICK))*dt; it.swing += it.vs*dt; it.swing = Math.max(-.32, Math.min(.32, it.swing));
    const idle = calm ? 0 : Math.sin(t*1.1 + it.seed*1.7)*.008;
    it.root.position.x = it.x; it.root.position.z = it.open*.2; it.root.rotation.z = it.swing + idle;
    it.spin.rotation.y = it.rot; it.twist.value = Math.max(-.55, Math.min(.55, it.tw*.6)) + idle*4; it.sway.value = it.swing*.35;
    it.tag.scale.setScalar(Math.max(.001, it.open));
    it.tag.rotation.z = -it.swing*1.6 + Math.sin(t*1.8+it.seed)*.05 - it.vr*.02;
    if (it.fly>=0) {
      it.fly += dt/1.75; const f = it.fly, c = it.cloth;
      if (f<.55) { const k = f/.55, e = k*k*(3-2*k), s = 1-e*.93;
        v3.set(view.w/2-.35, cam.position.y+view.h/2-.2, .5); it.spin.worldToLocal(v3);
        c.position.set(v3.x*Math.pow(e,1.5), mix(0,v3.y,e)+Math.sin(k*Math.PI)*.12, v3.z*e); c.rotation.y = e*7; c.scale.setScalar(s);
        if (k>.12 && !it.kick) { it.kick = true; it.vs += 1.5; } }
      else { if (!it.landed) { it.landed = true; land(it); } const k = Math.max(0,(f-.68)/.32), e = 1-Math.pow(1-Math.min(1,k),3); c.rotation.y = 0; c.position.set(0,(1-e)*.9,0); c.scale.setScalar(k<=0?.0001:1); }
      if (f>=1) { it.fly=-1; it.kick=false; c.position.set(0,0,0); c.rotation.y=0; c.scale.setScalar(1); it.vs += .7; }
    }
  }
  wallMat.emissive.lerp(wallC, 1-Math.exp(-dt*2.2)); wallMat.color.copy(wallMat.emissive).multiplyScalar(.5); // half its own light, so edges stay clean and shadows soft
  const a = list[act]; key.target.position.x = mix(key.target.position.x, a.x, 1-Math.exp(-dt*3)); key.target.position.y = .1; key.position.x = key.target.position.x-2.3;
}
// While a finger scrolls the page the rail holds still, so the page moves freely.
let scrolled = -1e9, drawn = 0; addEventListener('scroll', () => { scrolled = performance.now(); }, { passive:true });
// A device that cannot keep up gets fewer pixels, then no shadows, until it moves smoothly.
const EASE = [() => renderer.setPixelRatio(Math.min(devicePixelRatio, 1.25)), () => { key.castShadow = false; }, () => renderer.setPixelRatio(1)];
let last = 0, slow = 0, seen = 0;
function keepUp(now) {
  const ms = now-last; last = now; if (!ready || ms>400) return;
  slow += ms; if (++seen<40 && slow<900) return;
  if (slow/seen>26 && EASE.length) EASE.shift()(); slow = seen = 0;
}
function frame(now) {
  if (LITE && now-scrolled<140) { last = now; return; }
  keepUp(now); if (LITE) renderer.shadowMap.needsUpdate = drawn++ % 2 === 0;
  let dt = Math.min(clock.getDelta(), .1); const t = clock.elapsedTime; while (dt>0) { const h = Math.min(dt, 1/90); step(h, t); dt -= h; } renderer.render(scene, cam); }

await document.fonts.load('900 40px "Nunito Sans"').catch(()=>{});
const FIRST = Math.min(LITE ? 3 : 5, DESIGNS.length), fetchPhotos = list => list.forEach(d => { new Image().src = dress(d, d.colors[0]).cutout; });
fetchPhotos(DESIGNS.slice(0, FIRST));
// The rail opens as soon as a few garments are up; the rest slide in from the right as they load.
function open() { list = items; resize(); buyTop = 1e5; items.forEach((it,i) => { it.x = baseX(i) + view.w*.9; }); choose('All'); ready = true; renderer.setAnimationLoop(frame); $('load').classList.add('done'); fetchPhotos(DESIGNS.slice(FIRST)); }
for (const d of DESIGNS) {
  try {
    const it = await makeItem(d); it.made[0].wall = it.p.wall = wallFor(it.p.hex, it.colour); it.on = false; items.push(it);
    if (ready) { const all = $('nav').querySelector('[aria-pressed=true]').textContent; if (all==='All' || all===d.category) { if (list!==items) list.push(it); it.x = view.w/2 + 1.2; target = wantScroll(); } else it.root.visible = false; }
  } catch { /* this photo cannot hang: leave it out */ }
  if (!ready && items.length===FIRST) open();
  // the rest are made in quiet moments, never in the middle of a scroll
  do await new Promise(done => ready && window.requestIdleCallback ? requestIdleCallback(done, { timeout:250 }) : setTimeout(done, ready && LITE ? 60 : 0)); while (LITE && performance.now()-scrolled<200);
}
if (!items.length) throw new Error('nothing to hang');
if (!ready) open();
const shown = new Set(items.map(it => it.p.category)); [...$('nav').children].forEach(b => { if (b.textContent!=='All' && !shown.has(b.textContent)) b.remove(); });
