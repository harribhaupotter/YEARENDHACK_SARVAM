// Every texture is drawn on a canvas, so the game needs no image files.
import * as THREE from 'three';

function rng(seed) {
  return () => ((seed = Math.imul(seed ^ (seed >>> 15), 2246822519) + 0x6d2b79f5 | 0) >>> 0) / 4294967296;
}

function canvas(w, h, draw, { repeat = false, srgb = true } = {}) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}

function speckle(g, w, h, n, alpha, rand) {
  for (let i = 0; i < n; i++) {
    const v = rand() > 0.5 ? 255 : 0;
    g.fillStyle = `rgba(${v},${v},${v},${rand() * alpha})`;
    const r = 1 + rand() * 5;
    g.fillRect(rand() * w, rand() * h, r, r * 0.7);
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

export function floor() {
  return canvas(512, 512, (g, w) => {
    const rand = rng(7);
    g.fillStyle = '#a5836a'; g.fillRect(0, 0, w, w);
    for (let y = 0; y < 2; y++) for (let x = 0; x < 2; x++) {
      const k = 0.9 + rand() * 0.2;
      g.fillStyle = `rgb(${176 * k},${140 * k},${112 * k})`;
      g.fillRect(x * 256 + 3, y * 256 + 3, 250, 250);
      const cx = x * 256 + 128, cy = y * 256 + 128;
      g.fillStyle = '#7d4a3a'; star(g, cx, cy, 104, 60, 8, Math.PI / 8); g.fill();
      g.fillStyle = '#c9a887'; star(g, cx, cy, 88, 50, 8, Math.PI / 8); g.fill();
      g.fillStyle = '#56606b'; star(g, cx, cy, 46, 26, 8); g.fill();
      g.fillStyle = '#cbb092'; g.beginPath(); g.arc(cx, cy, 13, 0, 7); g.fill();
      g.fillStyle = '#6b4337';
      for (const [dx, dy] of [[0, 0], [256, 0], [0, 256], [256, 256]]) {
        star(g, x * 256 + dx, y * 256 + dy, 40, 40, 2); g.fill();
      }
    }
    g.strokeStyle = 'rgba(40,24,20,.65)'; g.lineWidth = 4;
    for (const p of [0, 256, 512]) { g.beginPath(); g.moveTo(p, 0); g.lineTo(p, w); g.moveTo(0, p); g.lineTo(w, p); g.stroke(); }
    speckle(g, w, w, 2600, 0.1, rand);
  }, { repeat: true });
}

export function stone() {
  return canvas(512, 512, (g, w) => {
    const rand = rng(3);
    g.fillStyle = '#e9ddd0'; g.fillRect(0, 0, w, w);
    for (let row = 0; row < 8; row++) for (let i = -1; i < 4; i++) {
      const k = 214 + rand() * 32, x = i * 128 + (row % 2) * 64;
      g.fillStyle = `rgb(${k},${k * 0.95},${k * 0.89})`;
      g.fillRect(x + 1.5, row * 64 + 1.5, 125, 61);
    }
    speckle(g, w, w, 4200, 0.09, rand);
  }, { repeat: true });
}

// The holes are transparent, so the moon throws this pattern across the floor.
export function jaali() {
  const t = canvas(512, 512, (g, w) => {
    g.fillStyle = '#d9a988'; g.fillRect(0, 0, w, w);
    g.globalCompositeOperation = 'destination-out';
    const s = w / 4;
    for (let y = 0; y <= 4; y++) for (let x = 0; x <= 4; x++) {
      star(g, x * s, y * s, s * 0.36, s * 0.25, 8, Math.PI / 8); g.fill();
      star(g, (x + 0.5) * s, (y + 0.5) * s, s * 0.31, s * 0.17, 4); g.fill();
    }
  }, { repeat: true });
  return t;
}

export function rug() {
  return canvas(1024, 384, (g, w, h) => {
    const rand = rng(11);
    const band = (i, c) => { g.fillStyle = c; g.fillRect(i, i, w - 2 * i, h - 2 * i); };
    band(0, '#2a1420'); band(12, '#c08a3e'); band(20, '#7c1d2b'); band(66, '#c08a3e'); band(72, '#1d2f4f'); band(84, '#8d2331');
    g.fillStyle = '#d8a95a';
    for (let x = 43; x < w; x += 42) for (const y of [43, h - 43]) { star(g, x, y, 13, 6, 6); g.fill(); }
    for (let y = 85; y < h - 60; y += 42) for (const x of [43, w - 43]) { star(g, x, y, 13, 6, 6); g.fill(); }
    for (let i = 0; i < 5; i++) {
      const x = w / 2 + (i - 2) * 172, y = h / 2;
      g.fillStyle = '#1d2f4f'; star(g, x, y, 84, 62, 10); g.fill();
      g.fillStyle = '#d8a95a'; star(g, x, y, 62, 40, 10); g.fill();
      g.fillStyle = '#7c1d2b'; star(g, x, y, 42, 26, 8); g.fill();
      g.fillStyle = '#efd9a8'; g.beginPath(); g.arc(x, y, 11, 0, 7); g.fill();
    }
    g.globalAlpha = 0.12;
    for (let y = 0; y < h; y += 3) { g.fillStyle = rand() > 0.5 ? '#000' : '#fff'; g.fillRect(0, y, w, 1); }
  });
}

export function frieze() {
  return canvas(512, 128, (g, w, h) => {
    g.fillStyle = '#7a2230'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#d6a24c'; g.fillRect(0, 6, w, 5); g.fillRect(0, h - 11, w, 5);
    for (let i = 0; i < 4; i++) {
      const x = 64 + i * 128, y = 66;
      g.fillStyle = '#e8c88f';
      for (let k = 0; k < 7; k++) {
        const a = Math.PI + (k * Math.PI) / 6;
        g.save(); g.translate(x, y + 24); g.rotate(a + Math.PI / 2);
        g.beginPath(); g.ellipse(0, -36, 7, 20, 0, 0, 7); g.fill(); g.restore();
      }
      g.fillStyle = '#2f7f80'; g.beginPath(); g.arc(x, y + 22, 13, 0, 7); g.fill();
      g.strokeStyle = '#d6a24c'; g.lineWidth = 4;
      g.beginPath(); g.arc(x + 64, y + 30, 28, Math.PI, 0); g.stroke();
      g.fillStyle = '#2f7f80'; g.beginPath(); g.arc(x + 64, y - 14, 8, 0, 7); g.fill();
    }
  }, { repeat: true });
}

export function mural() {
  return canvas(512, 768, (g, w, h) => {
    const rand = rng(21);
    g.fillStyle = '#1f4a52'; g.fillRect(0, 0, w, h);
    const flower = (x, y, r, c) => {
      g.fillStyle = c;
      for (let k = 0; k < 6; k++) { g.beginPath(); g.ellipse(x + Math.cos(k * 1.047) * r * 0.6, y + Math.sin(k * 1.047) * r * 0.6, r * 0.52, r * 0.34, k * 1.047, 0, 7); g.fill(); }
      g.fillStyle = '#f0c76a'; g.beginPath(); g.arc(x, y, r * 0.26, 0, 7); g.fill();
    };
    g.fillStyle = '#c4803f'; g.beginPath(); g.ellipse(w / 2, h - 175, 64, 48, 0, 0, 7); g.fill(); g.fillRect(w / 2 - 28, h - 250, 56, 50);
    g.lineWidth = 6; g.strokeStyle = '#7fae7a';
    for (let i = 0; i < 9; i++) {
      const a = -Math.PI / 2 + (i - 4) * 0.27, len = 250 + (i % 3) * 70;
      const x = w / 2 + Math.cos(a) * len, y = h - 235 + Math.sin(a) * len;
      g.beginPath(); g.moveTo(w / 2, h - 245); g.quadraticCurveTo(w / 2 + Math.cos(a) * 50, h - 235 - len * 0.6, x, y); g.stroke();
      flower(x, y, 40, i % 2 ? '#d8694f' : '#efc9b0');
      flower((x + w / 2) / 2, (y + h - 235) / 2, 20, '#c98f3e');
    }
    speckle(g, w, h, 3000, 0.12, rand);
  });
}

export function wood(brass = false) {
  return canvas(256, 768, (g, w, h) => {
    const rand = rng(brass ? 5 : 9);
    g.fillStyle = brass ? '#5a4630' : '#6a4128'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 90; i++) { g.fillStyle = `rgba(20,8,0,${rand() * 0.25})`; g.fillRect(rand() * w, 0, 1 + rand() * 3, h); }
    for (let p = 0; p < 4; p++) {
      const y = 18 + p * 188;
      g.strokeStyle = 'rgba(15,6,0,.7)'; g.lineWidth = 9; g.strokeRect(24, y, w - 48, 168);
      g.strokeStyle = brass ? '#c99a45' : '#93603a'; g.lineWidth = 4; g.strokeRect(32, y + 8, w - 64, 152);
      g.fillStyle = brass ? '#b58534' : '#4c2c19'; star(g, w / 2, y + 84, 58, 36, 8); g.fill();
      g.fillStyle = brass ? '#6b4a20' : '#93603a'; star(g, w / 2, y + 84, 34, 18, 8); g.fill();
      for (const x of [14, w - 14]) for (let k = 0; k < 3; k++) {
        g.fillStyle = '#e0b45c'; g.beginPath(); g.arc(x, y + 24 + k * 60, 8, 0, 7); g.fill();
        g.fillStyle = 'rgba(255,240,190,.8)'; g.beginPath(); g.arc(x - 2, y + 21 + k * 60, 3, 0, 7); g.fill();
      }
    }
  });
}

export function sky() {
  return canvas(2048, 1024, (g, w, h) => {
    const rand = rng(17);
    const grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, '#050a20'); grad.addColorStop(0.55, '#16285a'); grad.addColorStop(0.8, '#33508c'); grad.addColorStop(1, '#4f6da4');
    g.fillStyle = grad; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 500; i++) { g.fillStyle = `rgba(230,238,255,${rand() * 0.85})`; const r = rand() * 1.8 + 0.5; g.fillRect(rand() * w, rand() * h * 0.7, r, r); }
    const city = (base, color, scale) => {
      g.fillStyle = color;
      for (let x = -60; x < w;) {
        const bw = (70 + rand() * 120) * scale, bh = (50 + rand() * 110) * scale, y = base - bh;
        g.fillRect(x, y, bw, h - y);
        if (rand() > 0.35) {
          const r = bw * 0.3, cx = x + bw / 2;
          g.fillRect(cx - r, y - r * 0.7, r * 2, r);
          g.beginPath(); g.ellipse(cx, y - r * 0.7, r, r * 1.05, 0, Math.PI, 0); g.fill();
          g.fillRect(cx - 2, y - r * 2.6, 4, r);
        } else for (let k = 0; k < bw; k += 7) g.fillRect(x + k, y - 4, 4, 5);
        if (rand() > 0.4) { g.fillStyle = 'rgba(255,190,100,.75)'; g.fillRect(x + bw * 0.4, y + bh * 0.4, 2, 4); g.fillStyle = color; }
        x += bw * (0.8 + rand() * 0.5);
      }
    };
    city(h * 0.8, '#263d74', 0.42); city(h * 0.86, '#152450', 0.55);
  });
}

export function radial(stops) {
  return canvas(128, 128, (g, w) => {
    const r = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    stops.forEach(([p, c]) => r.addColorStop(p, c));
    g.fillStyle = r; g.fillRect(0, 0, w, w);
  });
}

// What you glimpse behind an open door: a lamp-lit passage running to a moonlit arch.
export function passage() {
  return canvas(256, 384, (g, w, h) => {
    const r = g.createRadialGradient(w / 2, h * 0.52, 10, w / 2, h * 0.52, h * 0.6);
    r.addColorStop(0, '#d98a43'); r.addColorStop(0.45, '#8a4a2c'); r.addColorStop(1, '#2b1524');
    g.fillStyle = r; g.fillRect(0, 0, w, h);
    const arch = (k, c) => { g.fillStyle = c; const a = w * k, y = h * (1 - k * 0.28); g.beginPath(); g.moveTo(w / 2 - a, h); g.lineTo(w / 2 - a, y - a * 1.5); g.quadraticCurveTo(w / 2 - a, y - a * 2.6, w / 2, y - a * 3.1); g.quadraticCurveTo(w / 2 + a, y - a * 2.6, w / 2 + a, y - a * 1.5); g.lineTo(w / 2 + a, h); g.fill(); };
    arch(0.33, 'rgba(60,24,24,.55)'); arch(0.27, '#a85f35'); arch(0.19, 'rgba(60,24,24,.6)'); arch(0.15, '#3f62a8');
  });
}

export function shaft() {
  return canvas(64, 256, (g, w, h) => {
    for (let x = 0; x < w; x++) {
      const e = Math.sin((x / (w - 1)) * Math.PI) ** 1.3;
      const v = g.createLinearGradient(0, 0, 0, h);
      v.addColorStop(0, `rgba(150,185,255,${0.5 * e})`); v.addColorStop(1, 'rgba(150,185,255,0)');
      g.fillStyle = v; g.fillRect(x, 0, 1, h);
    }
  });
}

export function digits() {
  return canvas(1024, 128, (g, w, h) => {
    g.fillStyle = '#e3b257'; g.fillRect(0, 0, w, h);
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '700 92px Georgia, serif';
    for (let i = 0; i < 10; i++) {
      const x = (i + 0.5) * (w / 10);
      g.fillStyle = '#7b531c'; g.fillRect(i * (w / 10) - 2, 0, 4, h);
      g.save(); g.translate(x, h / 2); g.rotate(Math.PI / 2);
      g.fillStyle = '#2b1704'; g.fillText(String(i), 0, 5); g.restore();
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
