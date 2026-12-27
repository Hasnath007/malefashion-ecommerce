// Turns one cut-out product photo into a garment that can hang and spin.
// The outline of the photo gives the shape; the photo itself is the front, unlit by
// tone mapping, so the colour on the rail is the colour in the photo.
import * as THREE from 'three';

const loader = new THREE.TextureLoader();
const load = async url => { const t = await loader.loadAsync(url); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; };

function distances(mask, w, h, cell) {
  const d = new Float32Array(w * h), big = 1e6, g = Math.SQRT2;
  for (let i = 0; i < d.length; i++) d[i] = mask[i] ? big : 0;
  const at = (x, y) => x < 0 || y < 0 || x >= w || y >= h ? 0 : d[y * w + x];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (d[y * w + x]) d[y * w + x] = Math.min(d[y * w + x], at(x - 1, y) + 1, at(x, y - 1) + 1, at(x - 1, y - 1) + g, at(x + 1, y - 1) + g);
  for (let y = h - 1; y >= 0; y--) for (let x = w - 1; x >= 0; x--) if (d[y * w + x]) d[y * w + x] = Math.min(d[y * w + x], at(x + 1, y) + 1); // the hem is left out: it hangs open at full depth
  return d.map(v => v * cell);
}

function shape(img, p, meta) {
  const nx = p.detail || 120, ny = Math.round(nx * meta.h / meta.w), cv = document.createElement('canvas'); cv.width = nx; cv.height = ny;
  const c = cv.getContext('2d', { willReadFrequently: true }); c.imageSmoothingQuality = 'high'; c.drawImage(img, 0, 0, nx, ny);
  const px = c.getImageData(0, 0, nx, ny).data, mask = new Uint8Array(nx * ny); for (let i = 0; i < mask.length; i++) mask[i] = px[i * 4 + 3] > 70 ? 1 : 0;
  const W = p.w, H = W * meta.h / meta.w, D = p.depth || .125, R = p.round || .16, dist = distances(mask, nx, ny, W / nx);
  let z = dist.map(v => { const k = 1 - Math.min(1, v / R); return D * Math.sqrt(1 - k * k); });
  for (let pass = 0; pass < Math.max(1, Math.round(5 * (nx / 170) ** 2)); pass++) { const o = z.slice(); for (let y = 1; y < ny - 1; y++) for (let x = 1; x < nx - 1; x++) { const i = y * nx + x; if (mask[i]) z[i] = [i - 1, i + 1, i - nx, i + nx].reduce((t, k) => t + (mask[k] ? o[k] : o[i]), o[i] * 4) / 8; } }
  // pull the outer ring of points to just outside the outline, where front and back meet; the photo itself cuts the exact edge
  const alpha = i => px[i * 4 + 3], ex = new Float32Array(mask.length), ey = new Float32Array(mask.length);
  for (let y = 1; y < ny - 1; y++) for (let x = 1; x < nx - 1; x++) { const i = y * nx + x; if (mask[i]) continue; let k = 0, sx = 0, sy = 0;
    for (let dy = -1; dy < 2; dy++) for (let dx = -1; dx < 2; dx++) { const j = i + dy * nx + dx; if (!mask[j]) continue; const t = Math.max(0, Math.min(1, (127 - alpha(i)) / Math.max(1, alpha(j) - alpha(i))) - .55); sx += dx * t; sy += dy * t; k++; }
    if (k) { ex[i] = sx / k; ey[i] = sy / k; } }
  const pos = [], uv = [], back = [], idx = [], n = nx * ny;
  for (const s of [1, -1]) for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) {
    const i = y * nx + x, u = (x + .5 + ex[i]) / nx, v = (y + .5 + ey[i]) / ny;
    pos.push((u - meta.ax) * W, (p.top || 0) - v * H, s * z[y * nx + x]); uv.push(u, 1 - v); back.push(s < 0 ? 1 : 0);
  }
  for (let y = 0; y < ny - 1; y++) for (let x = 0; x < nx - 1; x++) {
    const a = y * nx + x, b = a + 1, c = a + nx, d = c + 1; if (!(mask[a] || mask[b] || mask[c] || mask[d])) continue;
    idx.push(a, c, b, b, c, d, a + n, b + n, c + n, b + n, d + n, c + n);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setAttribute('aBack', new THREE.Float32BufferAttribute(back, 1));
  g.setIndex(idx); g.computeVertexNormals(); return g;
}

// Read what we need from the cut-out itself: where the neck (or waistband) is, a clean
// piece of cloth for the sides and back, and its average colour.
function measure(img) {
  const w = 220, h = Math.round(w * img.height / img.width), cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  const c = cv.getContext('2d', { willReadFrequently: true }); c.drawImage(img, 0, 0, w, h);
  const d = c.getImageData(0, 0, w, h).data, solid = (x, y) => d[(y * w + x) * 4 + 3] > 200;
  let top = 0; while (top < h - 1 && ![...Array(w).keys()].some(x => solid(x, top))) top++;
  let sx = 0, n = 0; for (let y = top; y < top + h * .05; y++) for (let x = 0; x < w; x++) if (solid(x, y)) { sx += x; n++; }
  const ax = n ? sx / n / w : .5;
  const clean = (x, y, s) => { for (let j = 0; j <= 6; j++) for (let i = 0; i <= 6; i++) { const X = Math.round(x + s * i / 6), Y = Math.round(y + s * j / 6); if (X < 0 || Y < 0 || X >= w || Y >= h || !solid(X, Y)) return false; } return true; };
  // the calmest square of cloth wins: no buttons, print or pocket edge
  let best = null, score = 1e9;
  for (const s of [.17, .12, .08].map(k => k * w)) {
    for (let y = h * .2; y < h * .9; y += h * .035) for (let x = w * .1; x < w * .9; x += w * .035) {
      if (!clean(x, y, s)) continue; let m = 0, q = 0, k = 0;
      for (let j = 0; j < s; j += 2) for (let i = 0; i < s; i += 2) { const o = (Math.round(y + j) * w + Math.round(x + i)) * 4, l = d[o] + d[o + 1] + d[o + 2]; m += l; q += l * l; k++; }
      const v = q / k - (m / k) ** 2; if (v < score) { score = v; best = [x / w, y / h, s / w]; }
    }
    if (best) break;
  }
  const [bx, by, bs] = best || [ax - .04, .5, .08], N = 192, t = document.createElement('canvas'); t.width = t.height = N;
  const tc = t.getContext('2d', { willReadFrequently: true }), side = bs * img.width; tc.drawImage(img, bx * img.width, by * img.height, side, side, 0, 0, N, N);
  const lo = document.createElement('canvas'); lo.width = lo.height = 6; lo.getContext('2d').drawImage(t, 0, 0, 6, 6);
  const big = document.createElement('canvas'); big.width = big.height = N; const bc = big.getContext('2d'); bc.imageSmoothingQuality = 'high'; bc.drawImage(lo, 0, 0, N, N);
  const im = tc.getImageData(0, 0, N, N), lw = bc.getImageData(0, 0, N, N).data, avg = [0, 0, 0];
  for (let i = 0; i < lw.length; i += 4) for (let k = 0; k < 3; k++) avg[k] += lw[i + k] / (N * N);
  // even out the light by brightness only: dark, noisy cloth must not turn into coloured speckles
  const light = (d, i) => d[i] + d[i + 1] + d[i + 2] + 24;
  for (let i = 0; i < lw.length; i += 4) { const k = Math.min(1.35, Math.max(.7, light(im.data, i) / light(lw, i))); for (let c = 0; c < 3; c++) im.data[i + c] = avg[c] * k; }
  tc.putImageData(im, 0, 0);
  const tex = new THREE.CanvasTexture(t); tex.colorSpace = THREE.SRGBColorSpace; tex.wrapS = tex.wrapT = THREE.MirroredRepeatWrapping; tex.anisotropy = 8;
  return { w: img.width, h: img.height, ax, tile: bs, cloth: tex, colour: avg };
}

export async function buildPhotoGarment(p, metal, wood) {
  const map = await load(p.cutout); await map.image.decode?.().catch(() => {}); // unpacked off the main thread, so nothing stutters
  const meta = measure(map.image), ar = meta.w / meta.h, cloth = meta.cloth;
  p.w = p.bottom ? 1.39 * ar : Math.min(1.42, 1.28 * ar); p.depth = p.bottom ? .1 : .13; p.round = p.bottom ? .13 : .16;
  const twist = { value: 0 }, sway = { value: 0 }, geo = shape(map.image, p, meta);
  const mat = new THREE.MeshBasicMaterial({ map, toneMapped: false, side: THREE.DoubleSide, alphaToCoverage: true });
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, { uTwist: twist, uSway: sway, uCloth: { value: cloth }, uTile: { value: new THREE.Vector2(meta.tile * p.w, meta.tile * p.w) } });
    s.vertexShader = 'attribute float aBack; uniform float uTwist, uSway; varying vec3 vN, vP; varying float vSide, vFace;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      vFace = smoothstep(.35, .75, abs(modelMatrix[2].z) / length(modelMatrix[2].xyz)); vP = position; vSide = max(aBack, 1. - smoothstep(.22, .5, abs(normal.z)));
      float tw = uTwist * position.y * position.y, tc = cos(tw), ts = sin(tw); mat2 tm = mat2(tc, -ts, ts, tc);
      transformed.xz = tm * transformed.xz; transformed.x += uSway * position.y * position.y;
      vec3 bn = normal; bn.xz = tm * bn.xz; vN = mat3(modelMatrix) * bn;`);
    s.fragmentShader = 'uniform sampler2D uCloth; uniform vec2 uTile; varying vec3 vN, vP; varying float vSide, vFace;\n' + s.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
      // seen from the front, the photo's own outline is the edge; from the side the cloth stays closed
      float rim = 1. - smoothstep(.6, .98, diffuseColor.a), edge = clamp((diffuseColor.a - mix(-.8, .5, vFace)) / max(fwidth(diffuseColor.a), .001) + .5, 0., 1.); if (edge < .02) discard; diffuseColor.a = edge;
      vec3 plain = texture2D(uCloth, vec2(vP.x - vP.z, vP.y) / uTile).rgb;
      diffuseColor.rgb = mix(diffuseColor.rgb, plain, gl_FrontFacing ? max(vSide, rim) : 1.);
      float lit = max(0., dot(normalize(vN), vec3(-.33, .3, .895)));
      diffuseColor.rgb *= gl_FrontFacing ? min(1.06, .3 + .782 * lit) : .72; // the inside, seen through a cuff or hem`);
  };
  const g = new THREE.Group(), m = new THREE.Mesh(geo, mat); m.castShadow = true; g.add(m);
  const hanger = new THREE.Group();
  if (p.bottom) {
    const bar = new THREE.CylinderGeometry(.008, .008, .56, 12); bar.rotateZ(Math.PI / 2); bar.translate(0, .06, 0); hanger.add(new THREE.Mesh(bar, metal));
    for (const s of [-1, 1]) { const c = new THREE.BoxGeometry(.045, .1, .12); c.translate(s * .215, .012, 0); const k = new THREE.Mesh(c, wood); k.castShadow = true; hanger.add(k); }
  } else {
    const arm = new THREE.CatmullRomCurve3([[-.3, -.185], [-.17, -.125], [0, -.05], [.17, -.125], [.3, -.185]].map(q => new THREE.Vector3(q[0], q[1], 0)));
    const a = new THREE.Mesh(new THREE.TubeGeometry(arm, 50, .017, 12), wood); a.castShadow = true; hanger.add(a);
  }
  return { cloth: g, hanger, twist, sway, colour: meta.colour, textures: [map, cloth] };
}
