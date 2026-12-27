// The panel beside the clothes: name, price, colours, sizes, cart and the photo viewer.
// Both rails use it: the 3D one on wide screens and the photo one on phones.
export function makePanel({ stage, current, hold, dye, busy, leave, delay = 0 }) {
const $ = id => document.getElementById('rail-' + id), taka = n => '৳' + Number(n).toLocaleString('en-US', { maximumFractionDigits: 2 });
let timer;
// only the words: cheap enough to change while the clothes are still moving
function title() { const it = current(); $('name').textContent = it.p.name; $('price').textContent = taka(it.p.price); $('photos').hidden = false; stockText(it); }
function show() {
  const it = current(), p = it.p; $('colors').style.setProperty('--wall-now', p.wall);
  const write = () => { title(); $('what').classList.remove('swap'); };
  clearTimeout(timer); if (delay) { $('what').classList.add('swap'); timer = setTimeout(write, delay); } else write();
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
function stockText(it) { const n = it.size==null ? null : it.p.sizes[it.size][1]; $('stock').textContent = $('vstock').textContent = n==null ? (it.p.color ? `${it.p.color}. Choose your size` : 'Choose your size') : n===0 ? 'Sold out in this size' : n<4 ? `Only ${n} left` : 'In stock'; }
/* ---------- add to cart: the garment leaves its hanger ---------- */
let sending = false;
async function addToCart(say) {
  const it = current(); hold();
  if (it.size==null) { say('Choose a size first'); const box = viewer.open ? $('vsizes') : $('sizes'); box.classList.remove('ask'); void box.offsetWidth; box.classList.add('ask'); return false; }
  if (busy(it) || sending) return false;
  sending = true; stage.classList.add('sending');
  try {
    const body = new FormData(); body.append('size', it.p.sizes[it.size][0]); body.append('quantity', 1);
    const res = await fetch(it.p.add, { method:'POST', body, headers:{ Accept:'application/json', 'X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value } });
    const out = await res.json();
    if (!out.ok) { say(out.message); return false; }
    it.reply = out; leave(it);
    return true;
  } catch { say('Could not reach the shop. Please try again.'); return false; }
  finally { sending = false; stage.classList.remove('sending'); }
}
const tell = id => text => { $(id).textContent = text; };
$('add').onclick = () => addToCart(tell('stock'));
function land(it) {
  document.querySelectorAll('.js-cart-count').forEach(e => { e.textContent = it.reply.cart_count; e.classList.remove('hit'); void e.offsetWidth; e.classList.add('hit'); });
  document.querySelectorAll('.js-cart-total').forEach(e => { e.textContent = taka(it.reply.cart_total); });
  $('live').textContent = `${it.p.name} added to your cart`; if (current()===it) $('stock').textContent = 'Added to your cart';
}

const viewer = $('viewer'), shot = $('shot');
function openPhoto(it) { if (current()!==it || viewer.open) return; fillViewer(it); viewer.showModal(); hold(1e9); }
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
function look(x,y,z,label) { shot.style.backgroundSize = z*100+'%'; shot.style.backgroundPosition = `${x}% ${y}%`; shot.setAttribute('aria-label', `${current().p.name}: ${label}`); }
$('photos').onclick = () => { hold(60); openPhoto(current()); };
$('vclose').onclick = () => viewer.close();
viewer.addEventListener('click', e => { if (e.target===viewer) viewer.close(); });
viewer.addEventListener('close', () => hold(4));
$('vadd').onclick = async () => { if (await addToCart(tell('vstock'))) viewer.close(); };

return { show, title, fillViewer, openPhoto, land, viewer, taka };
}
