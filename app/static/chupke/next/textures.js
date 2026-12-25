// Textures for the haveli. Patterns are painted on canvases; a few CC0 photo surfaces (see assets/LICENSES.txt)
// are laid over them once they have loaded. Until then, or if they fail, the painted version is shown.
import * as THREE from 'three';

function rng(seed) {
  return () => ((seed = Math.imul(seed ^ (seed >>> 15), 2246822519) + 0x6d2b79f5 | 0) >>> 0) / 4294967296;
}

// ---- photo surfaces --------------------------------------------------------------------------

const PHOTOS = {}, waiting = [];
let loaded = false;
export const ready = Promise.all(['stone', 'stone_n', 'stone_r', 'grain', 'grain_n', 'marble', 'wood'].map((name) => new Promise((done) => {
  const img = new Image();
  img.onload = () => { PHOTOS[name] = img; done(true); };
  img.onerror = () => done(false);
  img.src = new URL(`./assets/${name}.jpg`, import.meta.url).href;
}))).then((all) => { loaded = true; waiting.splice(0).forEach((f) => f()); return all.every(Boolean); });
const whenLoaded = (f) => { if (loaded) f(); else waiting.push(f); };

/** A photo as a repeating texture. It starts as one flat pixel. */
function photo(name, flat, srgb) {
  const c = document.createElement('canvas'); c.width = c.height = 1;
  const g = c.getContext('2d'); g.fillStyle = flat; g.fillRect(0, 0, 1, 1);
  const t = new THREE.Texture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.needsUpdate = true;
  whenLoaded(() => { if (PHOTOS[name]) { t.dispose(); t.image = PHOTOS[name]; t.needsUpdate = true; } });
  return t;
}
export const stone = () => photo('stone', '#cdc6bd', true);
export const stoneNormal = () => photo('stone_n', '#8080ff');
export const stoneRough = () => photo('stone_r', '#d0d0d0');
export const grain = () => photo('grain', '#dbd7d2', true);
export const grainNormal = () => photo('grain_n', '#8080ff');

// ---- helpers ---------------------------------------------------------------------------------

function sheet(w, h, draw) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d', { willReadFrequently: false }), w, h);
  return c;
}

function canvas(w, h, draw, { repeat = false, srgb = true } = {}) {
  const t = new THREE.CanvasTexture(sheet(w, h, draw));
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}

/** Turns a drawing of heights (white is high) into a normal map. Edges wrap. */
function normals(w, h, draw, strength = 2, blur = 1) {
  const src = sheet(w, h, draw), soft = sheet(w, h, (g) => { g.filter = `blur(${blur}px)`; g.drawImage(src, 0, 0); g.filter = 'none'; g.globalCompositeOperation = 'destination-over'; g.drawImage(src, 0, 0); });
  const px = soft.getContext('2d').getImageData(0, 0, w, h).data;
  const t = canvas(w, h, (g) => {
    const out = g.createImageData(w, h), o = out.data, H = (x, y) => px[(((y + h) % h) * w + ((x + w) % w)) * 4] / 255;
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) {
      const dx = (H(x - 1, y) - H(x + 1, y)) * strength, dy = (H(x, y + 1) - H(x, y - 1)) * strength, k = 127.5 / Math.hypot(dx, dy, 1);
      o[i] = 127.5 + dx * k; o[i + 1] = 127.5 + dy * k; o[i + 2] = 127.5 + k; o[i + 3] = 255;
    }
    g.putImageData(out, 0, 0);
  }, { repeat: true, srgb: false });
  return t;
}

function speckle(g, w, h, n, alpha, rand, size = 4) {
  for (let i = 0; i < n; i++) {
    const v = rand() > 0.5 ? 255 : 0, r = 1 + rand() * size;
    g.fillStyle = `rgba(${v},${v},${v},${rand() * alpha})`;
    g.fillRect(rand() * w, rand() * h, r, r * 0.7);
  }
}

/** Soft blotches: age, damp and candle soot. */
function patina(g, w, h, n, color, rand, max = 0.16) {
  for (let i = 0; i < n; i++) {
    const x = rand() * w, y = rand() * h, r = (0.06 + rand() * 0.2) * w, f = g.createRadialGradient(x, y, 0, x, y, r);
    f.addColorStop(0, `rgba(${color},${rand() * max})`); f.addColorStop(1, `rgba(${color},0)`);
    g.fillStyle = f; g.fillRect(x - r, y - r, r * 2, r * 2);
  }
}

function star(g, x, y, r1, r2, points, turn = 0) {
  g.beginPath();
  for (let i = 0; i < points * 2; i++) {
    const a = turn + (i * Math.PI) / points, r = i % 2 ? r2 : r1;
    g[i ? 'lineTo' : 'moveTo'](x + Math.cos(a) * r, y + Math.sin(a) * r);
  }
  g.closePath();
}

function petal(g, x, y, a, len, wide, fill, edge) {
  g.save(); g.translate(x, y); g.rotate(a);
  g.beginPath(); g.moveTo(0, 0);
  g.bezierCurveTo(len * 0.3, -wide, len * 0.85, -wide * 0.9, len, 0);
  g.bezierCurveTo(len * 0.85, wide * 0.9, len * 0.3, wide, 0, 0);
  if (Array.isArray(fill)) { const f = g.createLinearGradient(0, 0, len, 0); f.addColorStop(0, fill[0]); f.addColorStop(1, fill[1]); g.fillStyle = f; } else g.fillStyle = fill;
  g.fill();
  if (edge) { g.strokeStyle = edge; g.lineWidth = Math.max(1, wide * 0.14); g.stroke(); }
  g.restore();
}

function bloom(g, x, y, r, [inner, outer, edge], n = 8, turn = 0) {
  for (let k = 0; k < n; k++) petal(g, x, y, turn + (k * 2 * Math.PI) / n, r, r * (2.3 / n), [inner, outer], edge);
  g.fillStyle = '#e8b64c'; g.beginPath(); g.arc(x, y, r * 0.2, 0, 7); g.fill();
  g.strokeStyle = edge; g.lineWidth = Math.max(1, r * 0.05); g.stroke();
}

// ---- floor: marble slabs with sandstone and slate inlay ---------------------------------------

const SLABS = [[20, 20, 200, 180], [690, 20, 320, 180], [370, 230, 90, 210], [70, 235, 290, 210], [325, 475, 270, 210], [260, 715, 230, 280], [590, 715, 230, 280]];
function inlay(g, cx, cy, S, c) {
  const k = S / 512, ring = (r1, r2, n, col, t = 0) => { g.fillStyle = col; star(g, cx, cy, r1 * k, r2 * k, n, t); g.fill(); };
  g.lineWidth = 9 * k; g.strokeStyle = c.red; g.strokeRect(cx - 218 * k, cy - 218 * k, 436 * k, 436 * k);
  g.lineWidth = 3 * k; g.strokeStyle = c.dark; g.strokeRect(cx - 206 * k, cy - 206 * k, 412 * k, 412 * k);
  ring(196, 146, 8, c.dark, Math.PI / 8); ring(186, 138, 8, c.pale, Math.PI / 8);
  ring(158, 112, 8, c.red, 0); ring(147, 104, 8, c.pale, 0);
  for (let i = 0; i < 8; i++) petal(g, cx, cy, i * Math.PI / 4 + Math.PI / 8, 96 * k, 25 * k, c.blue);
  for (let i = 0; i < 8; i++) petal(g, cx, cy, i * Math.PI / 4, 78 * k, 17 * k, c.red);
  g.fillStyle = c.pale; g.beginPath(); g.arc(cx, cy, 21 * k, 0, 7); g.fill();
  g.fillStyle = c.dark; g.beginPath(); g.arc(cx, cy, 10 * k, 0, 7); g.fill();
}
export function floor() {
  const W = 1024, S = W / 2;
  const draw = (g) => {
    const rand = rng(7), img = PHOTOS.marble;
    g.globalCompositeOperation = 'source-over';
    for (let y = 0; y < 2; y++) for (let x = 0; x < 2; x++) {
      const v = 0.92 + rand() * 0.14;
      g.fillStyle = `rgb(${186 * v},${160 * v},${140 * v})`; g.fillRect(x * S, y * S, S, S);
      inlay(g, (x + 0.5) * S, (y + 0.5) * S, S, { red: '#8c4334', dark: '#33303f', pale: '#cdb49b', blue: '#3f5a73' });
    }
    for (const x of [0, S, W]) for (const y of [0, S, W]) { g.fillStyle = '#33303f'; star(g, x, y, 52, 34, 4); g.fill(); g.fillStyle = '#b78a4e'; star(g, x, y, 32, 20, 4); g.fill(); }
    if (img) {
      g.globalCompositeOperation = 'multiply';
      for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) g.drawImage(img, ...SLABS[(x * 3 + y * 5) % 7], x * S / 2, y * S / 2, S / 2, S / 2);
      g.globalCompositeOperation = 'source-over';
    }
    patina(g, W, W, 26, '30,18,24', rand, 0.2); patina(g, W, W, 10, '255,226,190', rand, 0.1);
    g.strokeStyle = 'rgba(28,18,24,.85)'; g.lineWidth = 5;
    for (const p of [0, S, W]) { g.beginPath(); g.moveTo(p, 0); g.lineTo(p, W); g.moveTo(0, p); g.lineTo(W, p); g.stroke(); }
    speckle(g, W, W, 4200, 0.09, rand, 3);
    g.lineWidth = 1.2; g.strokeStyle = 'rgba(30,18,20,.4)';
    for (let i = 0; i < 7; i++) { let x = rand() * W, y = rand() * W; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 7; k++) g.lineTo(x += (rand() - 0.5) * 60, y += rand() * 34); g.stroke(); }
  };
  const t = canvas(W, W, draw, { repeat: true });
  whenLoaded(() => { draw(t.image.getContext('2d')); t.needsUpdate = true; });
  return t;
}
export function floorNormal() {
  return normals(512, 512, (g, w) => {
    const rand = rng(8), S = w / 2;
    for (let y = 0; y < 2; y++) for (let x = 0; x < 2; x++) {
      const f = g.createLinearGradient(x * S, y * S, x * S + S * (rand() - 0.3), y * S + S), a = 188 + rand() * 20, b = a + 10 + rand() * 24;
      f.addColorStop(0, `rgb(${a},${a},${a})`); f.addColorStop(1, `rgb(${b},${b},${b})`);
      g.fillStyle = f; g.fillRect(x * S, y * S, S, S);
      inlay(g, (x + 0.5) * S, (y + 0.5) * S, S, { red: 'rgba(120,120,120,.35)', dark: 'rgba(90,90,90,.4)', pale: 'rgba(230,230,230,.35)', blue: 'rgba(120,120,120,.35)' });
    }
    patina(g, w, w, 60, '40,40,40', rand, 0.2); patina(g, w, w, 60, '255,255,255', rand, 0.16);
    speckle(g, w, w, 500, 0.35, rand, 3);
    g.strokeStyle = '#000'; g.lineWidth = 5;
    for (const p of [0, S, w]) { g.beginPath(); g.moveTo(p, 0); g.lineTo(p, w); g.moveTo(0, p); g.lineTo(w, p); g.stroke(); }
  }, 1.6, 0.8);
}
export function floorRough() { // green channel: bright is dull
  return canvas(256, 256, (g, w) => {
    const rand = rng(9);
    g.fillStyle = '#8e8e8e'; g.fillRect(0, 0, w, w);
    patina(g, w, w, 40, '255,255,255', rand, 0.5); patina(g, w, w, 26, '30,30,30', rand, 0.5);
    g.strokeStyle = '#fff'; g.lineWidth = 3; for (const p of [0, w / 2, w]) { g.beginPath(); g.moveTo(p, 0); g.lineTo(p, w); g.moveTo(0, p); g.lineTo(w, p); g.stroke(); }
  }, { repeat: true, srgb: false });
}

// ---- carving: a vine in low relief, repeating every 0.8 m --------------------------------------

function vine(g, w, line, flower, leaf) {
  const s = w / 2;
  for (const [ox, oy, flip] of [[0, 0, 1], [s, s, 1], [s, 0, -1], [0, s, -1]]) {
    const cx = ox + s / 2, cy = oy + s / 2;
    g.save(); g.translate(cx, cy); g.scale(flip, 1);
    line(() => { g.beginPath(); for (let i = 0; i <= 40; i++) { const a = -0.9 + i * 0.155, r = s * (0.56 - i * 0.0098); g[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); } });
    for (let i = 0; i < 9; i++) { const a = -0.7 + i * 0.6, r = s * (0.53 - i * 0.036); leaf(Math.cos(a) * r, Math.sin(a) * r, a + (i % 2 ? 0.35 : 2.4), s * 0.17); }
    flower(0, 0, s * 0.2);
    g.restore();
  }
}
export function carving() {
  return canvas(512, 512, (g, w) => {
    const rand = rng(31);
    g.fillStyle = '#b8a08c'; g.fillRect(0, 0, w, w);
    vine(g, w, (p) => { p(); g.lineCap = 'round'; g.strokeStyle = 'rgba(60,30,26,.6)'; g.lineWidth = 19; g.stroke(); p(); g.strokeStyle = '#efe2d0'; g.lineWidth = 9; g.stroke(); },
      (x, y, r) => { g.fillStyle = 'rgba(60,30,26,.5)'; g.beginPath(); g.arc(x, y, r * 1.12, 0, 7); g.fill(); bloom(g, x, y, r, ['#a0604a', '#ecd2b8', '#7a4a3a'], 8); },
      (x, y, a, l) => { petal(g, x, y, a, l * 1.12, l * 0.42, 'rgba(60,30,26,.5)'); petal(g, x, y, a, l, l * 0.3, ['#5c7f74', '#e6dcc6']); });
    patina(g, w, w, 22, '70,40,30', rand, 0.22); speckle(g, w, w, 2400, 0.1, rand, 3);
  }, { repeat: true });
}
export function carvingNormal() {
  return normals(512, 512, (g, w) => {
    g.fillStyle = '#303030'; g.fillRect(0, 0, w, w); g.lineCap = 'round';
    vine(g, w, (p) => [[17, '#666'], [12, '#aaa'], [6, '#eee']].forEach(([lw, c]) => { p(); g.lineWidth = lw; g.strokeStyle = c; g.stroke(); }),
      (x, y, r) => { for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4; petal(g, x, y, a, r, r * 0.29, '#8a8a8a'); petal(g, x, y, a, r * 0.9, r * 0.2, ['#777', '#fff']); } g.fillStyle = '#fff'; g.beginPath(); g.arc(x, y, r * 0.2, 0, 7); g.fill(); },
      (x, y, a, l) => { petal(g, x, y, a, l, l * 0.3, '#888'); petal(g, x, y, a, l * 0.92, l * 0.17, '#e8e8e8'); });
  }, 3.2, 1.6);
}

// ---- painting ----------------------------------------------------------------------------------

/** Floral border that runs around the arches. u follows the arch, v goes from the opening outwards. */
export function border() {
  return canvas(512, 128, (g, w, h) => {
    const rand = rng(41);
    g.fillStyle = '#efdcc0'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#7d2432'; g.fillRect(0, 0, w, 13); g.fillRect(0, h - 13, w, 13);
    g.fillStyle = '#d29a3c'; g.fillRect(0, 13, w, 4); g.fillRect(0, h - 17, w, 4);
    g.strokeStyle = '#3d6b5c'; g.lineWidth = 5; g.beginPath();
    for (let x = 0; x <= w; x += 4) g[x ? 'lineTo' : 'moveTo'](x, h / 2 + Math.sin(x / w * Math.PI * 4) * 20);
    g.stroke();
    for (let i = 0; i < 4; i++) {
      const x = 64 + i * 128, up = i % 2 ? -1 : 1;
      bloom(g, x, h / 2 + up * -9, 27, i % 2 ? ['#8a2130', '#e0705a', '#5a1622'] : ['#27586b', '#7fb0b0', '#17394a'], 7, 0.3);
      for (const s of [-1, 1]) { petal(g, x + s * 36, h / 2 + up * -14 * s, s * 0.9 + (s < 0 ? Math.PI : 0), 25, 8, ['#3d6b5c', '#8fae7e']); petal(g, x + s * 50, h / 2 + up * 4, -s * 0.8 + (s < 0 ? Math.PI : 0), 22, 7, ['#3d6b5c', '#8fae7e']); }
    }
    patina(g, w, h, 18, '90,60,40', rand, 0.28); speckle(g, w, h, 900, 0.14, rand, 3);
  }, { repeat: true });
}

export function frieze() {
  return canvas(1024, 256, (g, w, h) => {
    const rand = rng(43);
    g.fillStyle = '#7a2230'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#d6a24c'; g.fillRect(0, 10, w, 8); g.fillRect(0, h - 18, w, 8);
    for (let i = 0; i < 4; i++) {
      const x = 128 + i * 256, y = h - 34;
      g.fillStyle = '#efdcc0'; g.beginPath(); g.moveTo(x - 100, y + 12); g.bezierCurveTo(x - 104, y - 120, x - 24, y - 120, x, y - 178); g.bezierCurveTo(x + 24, y - 120, x + 104, y - 120, x + 100, y + 12); g.fill();
      g.strokeStyle = '#d6a24c'; g.lineWidth = 6; g.stroke();
      for (let k = -3; k <= 3; k++) petal(g, x, y - 14, -Math.PI / 2 + k * 0.42, 104 - Math.abs(k) * 11, 17, k % 2 ? ['#27586b', '#8ab5b0'] : ['#8a2130', '#e58a70'], '#4b1a20');
      g.fillStyle = '#3d6b5c'; g.beginPath(); g.arc(x, y - 8, 20, 0, 7); g.fill();
      bloom(g, x + 128, 74, 34, ['#d6a24c', '#f3dba6', '#6b2a20'], 8);
    }
    patina(g, w, h, 20, '40,16,20', rand, 0.28); speckle(g, w, h, 1500, 0.12, rand, 3);
  }, { repeat: true });
}

/** Niche fresco: a flowering plant in a gilded cusped frame. */
export function mural() {
  return canvas(768, 1152, (g, w, h) => {
    const rand = rng(21), cx = w / 2;
    const bg = g.createLinearGradient(0, 0, 0, h); bg.addColorStop(0, '#143c4c'); bg.addColorStop(0.7, '#20606a'); bg.addColorStop(1, '#2f7470');
    g.fillStyle = bg; g.fillRect(0, 0, w, h);
    g.fillStyle = 'rgba(214,162,76,.5)';
    for (let y = 20; y < h; y += 58) for (let x = (y / 58 % 2 | 0) * 29 + 14; x < w; x += 58) { star(g, x, y, 6, 2.4, 4); g.fill(); }
    // Three stems from a vase, leaves in pairs, blooms at the ends.
    const base = h - 395;
    const stem = (ax, ay, bx, by, wide) => {
      g.strokeStyle = '#8fb583'; g.lineWidth = wide; g.lineCap = 'round'; g.beginPath(); g.moveTo(cx, base); g.quadraticCurveTo(ax, ay, bx, by); g.stroke();
      for (let k = 1; k < 9; k++) {
        const t = k / 9.5, x = (1 - t) ** 2 * cx + 2 * t * (1 - t) * ax + t * t * bx, y = (1 - t) ** 2 * base + 2 * t * (1 - t) * ay + t * t * by;
        const dir = Math.atan2((1 - t) * (ay - base) + t * (by - ay), (1 - t) * (ax - cx) + t * (bx - ax));
        for (const s of [-1, 1]) petal(g, x, y, dir + s * 0.8, 46 - k * 2, 12, ['#4d8a6a', '#b7cf9c'], '#1f4d42');
      }
    };
    const reds = ['#7e1c2c', '#f08a6c', '#5a1220'], creams = ['#d98d74', '#fff0dc', '#8a4a3c'], golds = ['#c9762c', '#ffd98a', '#7a4016'];
    const ends = [[cx, 300, cx, 215, 60, reds], [cx - 60, 480, cx - 170, 320, 50, creams], [cx + 60, 480, cx + 170, 320, 50, creams], [cx - 80, 600, cx - 240, 500, 46, reds], [cx + 80, 600, cx + 240, 500, 46, reds], [cx - 120, 700, cx - 228, 660, 34, golds], [cx + 120, 700, cx + 228, 660, 34, golds], [cx - 30, 560, cx - 80, 450, 32, golds], [cx + 30, 560, cx + 80, 450, 32, golds]];
    ends.forEach(([a, b, c, d]) => stem(a, b, c, d, 7));
    ends.forEach(([, , x, y, r, c], i) => { bloom(g, x, y, r * 1.18, c, 9, i); bloom(g, x, y, r * 0.66, [c[0], c[1], c[2]], 7, i + 0.4); });
    // Vase
    const v = g.createLinearGradient(cx - 90, 0, cx + 90, 0); v.addColorStop(0, '#7d4a1c'); v.addColorStop(0.35, '#f3cf82'); v.addColorStop(1, '#85501f');
    g.fillStyle = v; g.beginPath(); g.moveTo(cx - 34, base - 8); g.lineTo(cx + 34, base - 8); g.quadraticCurveTo(cx + 18, base + 30, cx + 84, base + 74); g.quadraticCurveTo(cx + 92, base + 140, cx + 30, base + 158); g.lineTo(cx + 48, base + 178); g.lineTo(cx - 48, base + 178); g.lineTo(cx - 30, base + 158); g.quadraticCurveTo(cx - 92, base + 140, cx - 84, base + 74); g.quadraticCurveTo(cx - 18, base + 30, cx - 34, base - 8); g.fill();
    g.strokeStyle = '#4b2410'; g.lineWidth = 4; g.stroke();
    g.fillStyle = '#7e1c2c'; for (let k = -2; k <= 2; k++) { star(g, cx + k * 30, base + 96, 12, 5, 4); g.fill(); }
    // Fresco wear
    patina(g, w, h, 34, '20,14,20', rand, 0.3); patina(g, w, h, 16, '240,215,180', rand, 0.14);
    g.strokeStyle = 'rgba(235,215,190,.35)'; g.lineWidth = 1.5;
    for (let i = 0; i < 12; i++) { let x = rand() * w, y = rand() * h; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 8; k++) g.lineTo(x += (rand() - 0.5) * 50, y += (rand() - 0.3) * 40); g.stroke(); }
    speckle(g, w, h, 4200, 0.13, rand, 4);
  });
}

function weave(g, w, h, rand, a) {
  g.globalAlpha = a;
  for (let y = 0; y < h; y += 2) { g.fillStyle = rand() > 0.5 ? '#000' : '#fff'; g.fillRect(0, y, w, 1); }
  for (let x = 0; x < w; x += 3) { g.fillStyle = rand() > 0.5 ? '#000' : '#fff'; g.fillRect(x, 0, 1, h); }
  g.globalAlpha = 1;
}
export function rug() {
  return canvas(2048, 608, (g, w, h) => {
    const rand = rng(11), red = '#741a28', ink = '#16243f', gold = '#cf9f52', cream = '#ead6ae';
    const band = (i, c) => { g.fillStyle = c; g.fillRect(i, i, w - 2 * i, h - 2 * i); };
    band(0, '#24121c'); band(12, gold); band(18, ink); band(34, cream); band(38, red); band(104, cream); band(108, ink); band(122, gold); band(126, '#84202f');
    const run = (x, y, i) => { bloom(g, x, y, 25, i % 2 ? [gold, cream, ink] : ['#27586b', '#9cc0b4', ink], 8); };
    for (let i = 0, n = 28; i < n; i++) { const x = 71 + i * (w - 142) / (n - 1); for (const y of [71, h - 71]) { run(x, y, i); if (i < n - 1) petal(g, x + 30, y, 0, 14, 6, gold); } }
    for (let i = 1; i < 7; i++) for (const x of [71, w - 71]) run(x, 71 + i * (h - 142) / 7, i);
    // Field: scattered boteh and buds around a row of medallions.
    for (let y = 170, r = 0; y < h - 140; y += 54, r++) for (let x = 170 + (r % 2) * 42; x < w - 150; x += 84) { petal(g, x, y + 14, -1.2 - (r % 2) * 0.7, 34, 11, ['#b0502f', gold], ink); g.fillStyle = cream; g.beginPath(); g.arc(x + 8, y - 4, 3.5, 0, 7); g.fill(); }
    for (let i = 0; i < 5; i++) {
      const x = w / 2 + (i - 2) * 360, y = h / 2, big = i % 2 ? 0.82 : 1;
      g.save(); g.translate(x, y); g.scale(big, big);
      g.fillStyle = ink; star(g, 0, 0, 176, 140, 12); g.fill(); g.lineWidth = 6; g.strokeStyle = gold; g.stroke();
      for (let k = 0; k < 12; k++) petal(g, 0, 0, k * Math.PI / 6, 146, 27, k % 2 ? ['#27586b', '#8cb5ac'] : ['#9b3527', gold], ink);
      g.fillStyle = red; star(g, 0, 0, 82, 62, 12); g.fill(); g.strokeStyle = cream; g.lineWidth = 4; g.stroke();
      bloom(g, 0, 0, 56, [gold, cream, ink], 8); g.restore();
    }
    patina(g, w, h, 16, '10,4,10', rand, 0.25); patina(g, w, h, 8, '255,220,170', rand, 0.1);
    weave(g, w, h, rand, 0.1);
  });
}

/** Curtain cloth: v is 0 at the hem. */
export function cloth() {
  return canvas(256, 512, (g, w, h) => {
    const rand = rng(51);
    g.fillStyle = '#8c1f3a'; g.fillRect(0, 0, w, h);
    for (let y = 26, r = 0; y < h - 90; y += 44, r++) for (let x = (r % 2) * 32 + 16; x < w; x += 64) bloom(g, x, y, 11, ['#c98a34', '#f0c878', '#5d1026'], 6);
    g.fillStyle = '#d6a24c'; g.fillRect(0, h - 78, w, 66); g.fillStyle = '#5d1026'; g.fillRect(0, h - 70, w, 50);
    for (let x = 32; x < w; x += 64) bloom(g, x, h - 45, 20, ['#d6a24c', '#f7e0a4', '#5d1026'], 8);
    weave(g, w, h, rand, 0.06);
  }, { repeat: true });
}

export function wood() {
  const draw = (g, w, h) => {
    const rand = rng(9);
    g.globalCompositeOperation = 'source-over'; g.fillStyle = '#b7a692'; g.fillRect(0, 0, w, h);
    if (PHOTOS.wood) { g.save(); g.rotate(Math.PI / 2); g.globalAlpha = 0.75; g.drawImage(PHOTOS.wood, 0, -w, h, w); g.restore(); }
    g.globalAlpha = 1;
    for (let i = 0; i < 160; i++) { g.fillStyle = `rgba(30,12,4,${rand() * 0.2})`; g.fillRect(rand() * w, 0, 1 + rand() * 3, h); }
  };
  const t = canvas(512, 512, draw, { repeat: true });
  whenLoaded(() => { draw(t.image.getContext('2d'), 512, 512); t.needsUpdate = true; });
  return t;
}

// ---- beyond the arches ---------------------------------------------------------------------------

export function sky() { // stars and moon are separate, so that they stay sharp
  return canvas(1024, 512, (g, w, h) => {
    const rand = rng(17), grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, '#04081c'); grad.addColorStop(0.5, '#0a1740'); grad.addColorStop(0.78, '#1d3a78'); grad.addColorStop(1, '#4a69a6');
    g.fillStyle = grad; g.fillRect(0, 0, w, h);
    g.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 90; i++) { // milky way and thin cloud
      const t = rand(), x = t * w, y = h * (0.62 - 0.3 * t) + (rand() - 0.5) * 90, r = 20 + rand() * 60, f = g.createRadialGradient(x, y, 0, x, y, r);
      f.addColorStop(0, 'rgba(90,120,200,.09)'); f.addColorStop(1, 'rgba(90,120,200,0)'); g.fillStyle = f; g.fillRect(x - r, y - r, 2 * r, 2 * r);
    }
  });
}
export function moon() {
  return canvas(512, 512, (g, w) => {
    const c = w / 2, R = 88, rand = rng(5);
    const halo = g.createRadialGradient(c, c, R * 0.9, c, c, c);
    halo.addColorStop(0, 'rgba(190,212,255,.55)'); halo.addColorStop(0.18, 'rgba(150,182,255,.26)'); halo.addColorStop(0.5, 'rgba(110,150,240,.08)'); halo.addColorStop(1, 'rgba(110,150,240,0)');
    g.fillStyle = halo; g.fillRect(0, 0, w, w);
    g.save(); g.beginPath(); g.arc(c, c, R, 0, 7); g.clip();
    g.fillStyle = '#f6f1e2'; g.fillRect(0, 0, w, w);
    for (let i = 0; i < 26; i++) { const a = rand() * 7, d = rand() * R * 0.85, r = 5 + rand() * 24, x = c + Math.cos(a) * d, y = c + Math.sin(a) * d, f = g.createRadialGradient(x, y, 0, x, y, r); f.addColorStop(0, 'rgba(150,158,185,.42)'); f.addColorStop(1, 'rgba(150,158,185,0)'); g.fillStyle = f; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
    g.restore();
  });
}
/** Leaves: the top half is a palm frond, the bottom half a leafy sprig. */
export function leaves() {
  return canvas(512, 256, (g, w, h) => {
    const rand = rng(61);
    g.strokeStyle = '#7d9468'; g.lineWidth = 5; g.beginPath(); g.moveTo(0, 64); g.lineTo(w - 10, 64); g.stroke();
    for (let x = 14; x < w - 8; x += 15) for (const s of [-1, 1]) petal(g, x, 64, s * (0.95 - x / w * 0.45), 62 * Math.sin(0.35 + x / w * 2.6) ** 0.7, 5.5, ['#4c7355', '#9abb8a']);
    for (let i = 0; i < 150; i++) petal(g, 40 + rand() * (w - 80), 160 + rand() * 66, rand() * 7, 26 + rand() * 14, 8, rand() > 0.4 ? ['#35583f', '#7ba070'] : ['#4a7250', '#a6c08a']);
  });
}

// ---- light ---------------------------------------------------------------------------------------

export function radial(stops) {
  return canvas(128, 128, (g, w) => {
    const r = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    stops.forEach(([p, c]) => r.addColorStop(p, c));
    g.fillStyle = r; g.fillRect(0, 0, w, w);
  });
}
export const pool = () => radial([[0, 'rgba(255,170,84,.85)'], [0.3, 'rgba(255,140,60,.4)'], [0.65, 'rgba(255,120,50,.1)'], [1, 'rgba(255,120,50,0)']]);
export const contact = () => radial([[0, 'rgba(12,4,14,.8)'], [0.45, 'rgba(12,4,14,.5)'], [1, 'rgba(12,4,14,0)']]);

/** What polished metal and marble reflect: night above, lamps around, dark floor below. */
export function room() {
  const t = canvas(256, 128, (g, w, h) => {
    const v = g.createLinearGradient(0, 0, 0, h);
    v.addColorStop(0, '#1a1c3a'); v.addColorStop(0.4, '#5a4a60'); v.addColorStop(0.52, '#8a5a48'); v.addColorStop(0.62, '#3c2630'); v.addColorStop(1, '#150d18');
    g.fillStyle = v; g.fillRect(0, 0, w, h);
    for (const [x, y, r, c] of [[30, 40, 14, '#ffd9a0'], [96, 46, 10, '#ffb45c'], [160, 38, 15, '#ffd9a0'], [215, 48, 9, '#ffb45c'], [128, 30, 20, '#9ab8ff'], [70, 26, 12, '#9ab8ff']]) { const f = g.createRadialGradient(x, y, 0, x, y, r); f.addColorStop(0, c); f.addColorStop(0.4, c); f.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = f; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
  });
  t.mapping = THREE.EquirectangularReflectionMapping;
  return t;
}

// What you glimpse behind an open door: a lamp-lit passage running to a moonlit arch.
export function passage() {
  return canvas(512, 768, (g, w, h) => {
    const r = g.createRadialGradient(w / 2, h * 0.5, 10, w / 2, h * 0.5, h * 0.62);
    r.addColorStop(0, '#a8602f'); r.addColorStop(0.4, '#74391f'); r.addColorStop(0.75, '#43201f'); r.addColorStop(1, '#221019');
    g.fillStyle = r; g.fillRect(0, 0, w, h);
    const cusp = (k, c, edge) => {
      const a = w * k, y = h * (0.98 - k * 0.12), s = y - a * 1.7;
      g.beginPath(); g.moveTo(w / 2 - a, y); g.lineTo(w / 2 - a, s);
      const n = 7; let px = -a, py = s;
      for (let i = 1; i <= n; i++) { const t = Math.PI * i / n, x = -Math.cos(t) * a, yy = s - Math.sin(t) * a * 1.15; g.quadraticCurveTo(w / 2 + (px + x) / 2 * 1.22, (py + yy) / 2 - a * 0.16, w / 2 + x, yy); px = x; py = yy; }
      g.lineTo(w / 2 + a, y); g.closePath(); g.fillStyle = c; g.fill();
      const f = g.createLinearGradient(0, s - a * 1.3, 0, y); f.addColorStop(0, 'rgba(24,6,14,.7)'); f.addColorStop(0.6, 'rgba(24,6,14,.12)'); f.addColorStop(1, 'rgba(24,6,14,.45)'); g.fillStyle = f; g.fill(); if (edge) { g.strokeStyle = edge; g.lineWidth = w * 0.02 * k * 3; g.stroke(); }
    };
    cusp(0.4, '#5a2a22', '#a8714a'); cusp(0.31, '#74391f', '#bd8252'); cusp(0.22, '#95502a', '#d79c5e'); cusp(0.14, '#1a2f60', '#e8b878');
    g.fillStyle = '#4a2419'; g.beginPath(); g.moveTo(0, h); g.lineTo(w * 0.34, h * 0.955); g.lineTo(w * 0.66, h * 0.955); g.lineTo(w, h); g.fill();
    for (const [x, y, k] of [[0.5, 0.33, 60], [0.2, 0.5, 44], [0.8, 0.5, 44]]) { const f = g.createRadialGradient(x * w, y * h, 0, x * w, y * h, k); f.addColorStop(0, '#fff3c8'); f.addColorStop(0.25, 'rgba(255,200,110,.8)'); f.addColorStop(1, 'rgba(255,160,70,0)'); g.fillStyle = f; g.fillRect(x * w - k, y * h - k, 2 * k, 2 * k); }
  });
}

export function shaft() {
  return canvas(128, 256, (g, w, h) => {
    const rand = rng(71), streak = Array.from({ length: 12 }, () => [rand() * w, 3 + rand() * 9, rand()]);
    for (let x = 0; x < w; x++) {
      const e = Math.sin((x / (w - 1)) * Math.PI) ** 1.4 * (0.45 + 0.55 * streak.reduce((m, [c, r, p]) => Math.max(m, p * Math.exp(-(((x - c) / r) ** 2))), 0));
      const v = g.createLinearGradient(0, 0, 0, h);
      v.addColorStop(0, `rgba(140,178,255,${0.5 * e})`); v.addColorStop(0.55, `rgba(140,178,255,${0.2 * e})`); v.addColorStop(1, 'rgba(140,178,255,0)');
      g.fillStyle = v; g.fillRect(x, 0, 1, h);
    }
  });
}

// ---- the lock and the marks over heads -------------------------------------------------------------

export function digits() {
  return canvas(1024, 128, (g, w, h) => {
    const cell = w / 10;
    g.fillStyle = '#e3b257'; g.fillRect(0, 0, w, h);
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '700 92px Georgia, serif';
    for (let i = 0; i < 10; i++) {
      const f = g.createLinearGradient(i * cell, 0, (i + 1) * cell, 0);
      f.addColorStop(0, 'rgba(90,50,10,.5)'); f.addColorStop(0.16, 'rgba(255,236,180,.35)'); f.addColorStop(0.84, 'rgba(255,236,180,.12)'); f.addColorStop(1, 'rgba(90,50,10,.5)');
      g.fillStyle = f; g.fillRect(i * cell, 0, cell, h);
      g.fillStyle = '#6b4414'; g.fillRect(i * cell - 2, 0, 4, h);
      g.save(); g.translate((i + 0.5) * cell, h / 2); g.rotate(Math.PI / 2);
      g.fillStyle = 'rgba(255,240,190,.8)'; g.fillText(String(i), 1.5, 7); g.fillStyle = '#241203'; g.fillText(String(i), 0, 5); g.restore();
    }
  });
}

export function glyph(text, color, edge = 'rgba(8,10,28,.85)') {
  return canvas(128, 128, (g) => {
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '800 104px system-ui, sans-serif';
    g.lineWidth = 14; g.lineJoin = 'round'; g.strokeStyle = edge;
    g.strokeText(text, 64, 68); g.fillStyle = color; g.fillText(text, 64, 68);
  });
}

/** Kept so that anything importing the old names still works. */
export function jaali() {
  return canvas(256, 256, (g, w) => {
    g.fillStyle = '#d9a988'; g.fillRect(0, 0, w, w); g.globalCompositeOperation = 'destination-out';
    for (let y = 0; y <= 2; y++) for (let x = 0; x <= 2; x++) { star(g, x * w / 2, y * w / 2, w * 0.18, w * 0.125, 8, Math.PI / 8); g.fill(); star(g, (x + 0.5) * w / 2, (y + 0.5) * w / 2, w * 0.155, w * 0.085, 4); g.fill(); }
  }, { repeat: true });
}
