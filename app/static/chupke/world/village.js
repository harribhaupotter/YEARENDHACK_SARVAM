// The village: an old banyan on its platform, mud houses, a well and dry fields. Same interface as the haveli.
import * as THREE from 'three';
import { Haveli, Kit, ball, box, slab, turned } from '../next/haveli.js';

const borrowed = Haveli.prototype; // bush, diya and patch are the same everywhere
const SKIES = { sunset: ['#2b2358', '#7d3a68', '#d9603f', '#ffb45e'], dawn: ['#5f86c4', '#a9b4d0', '#ffcf94', '#ffe9b8'] };

function sky(colours) {
  const c = document.createElement('canvas'); c.width = 4; c.height = 256; const g = c.getContext('2d'), f = g.createLinearGradient(0, 0, 0, 256);
  colours.forEach((k, i) => f.addColorStop([0.3, 0.5, 0.6, 0.68][i], k)); g.fillStyle = f; g.fillRect(0, 0, 4, 256);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

export class Village {
  constructor(mats, { mood }) {
    this.root = new THREE.Group(); this.mats = mats; this.glows = []; this.door = { x: 6.5, z: -2 }; this.dawn = mood === 'dawn';
    const k = new Kit(), earth = this.dawn ? '#c79a68' : '#a9714e';
    k.add('silk', new THREE.PlaneGeometry(90, 46).rotateX(-Math.PI / 2), { at: [0, -0.01, -1], color: earth });
    k.hush(() => { // dry furrows, far hills and the sun
      for (let i = 0; i < 34; i++) k.add('silk', new THREE.CylinderGeometry(0.12, 0.12, 13, 5, 1).rotateX(Math.PI / 2).scale(1, 0.4, 1), { at: [(i - 16.5) * 0.95, 0, -16], color: this.dawn ? '#b98a5c' : '#8f5a40' });
      for (const [x, r, h, c] of [[-20, 13, 0.16, 0], [-6, 15, 0.09, 1], [15, 14, 0.14, 0], [30, 12, 0.2, 1]]) k.add('bright', new THREE.CircleGeometry(r, 40, 0, Math.PI).scale(1, h, 1), { at: [x, -0.4, -22.6 + c * 0.2], color: this.dawn ? ['#8f9ab8', '#a7adc4'][c] : ['#4a2a55', '#623258'][c] });
      k.add('bright', new THREE.CircleGeometry(1.5, 40), { at: [3.4, 2.3, -23.2], color: this.dawn ? '#fff6d8' : '#ffd08a' });
    });
    this.glows.push({ at: [3.4, 2.3, -23], size: 13, color: this.dawn ? '#ffdc9a' : '#ff8a4a', power: 0.55 });
    this.banyan(k, -1.1, -5.2); this.well(k, 3.6, -4.4);
    for (const [x, z, s] of [[-7.4, -7.6, 1.15], [6.6, -7.4, 1.1], [9.8, -9, 1.25], [-11, -9.6, 1.3]]) this.house(k, x, z, s);
    for (let i = 0; i < 16; i++) borrowed.bush.call(this, k, -13 + i * 1.8, 0, -6.6 - (i * 7 % 5) * 0.7, 0.45 + (i % 3) * 0.12, i);
    k.build(this.root, mats);
    this.air = new THREE.MeshBasicMaterial({ map: sky(SKIES[mood]), fog: false });
    const back = new THREE.Mesh(new THREE.PlaneGeometry(130, 36), this.air); back.position.set(0, 7, -24); this.root.add(back);
  }

  patch(w, d) { return borrowed.patch(w, d); }

  banyan(k, x, z) {
    const bark = '#7a5a48';
    k.add('silk', new THREE.CylinderGeometry(2.3, 2.45, 0.42, 28), { at: [x, 0.21, z], color: '#b58a6a' }); k.add('silk', new THREE.CylinderGeometry(2.42, 2.42, 0.08, 28), { at: [x, 0.45, z], color: '#d9b08a' });
    for (let i = 0; i < 9; i++) { // the trunk is many grown-together stems
      const a = i * 0.7, r = i ? 0.36 : 0; k.add('silk', new THREE.CylinderGeometry(0.17 + (i % 3) * 0.05, 0.34 + (i % 2) * 0.08, 3.4, 9).rotateZ(Math.sin(a) * -0.1).rotateX(Math.cos(a) * 0.1), { at: [x + Math.sin(a) * r, 2, z + Math.cos(a) * r], color: i % 2 ? bark : '#6a4c3e' });
    }
    for (let i = 0; i < 9; i++) { // branches, with roots that hang to the ground
      const a = -1.35 + i * 0.34, len = 2.6 + (i % 3) * 0.7, from = new THREE.Vector3(x, 3.1, z), to = new THREE.Vector3(x + Math.sin(a) * len * 1.15, 4 + (i % 3) * 0.25, z + 0.3 + (i % 2) * 0.9);
      const way = new THREE.CatmullRomCurve3([from, from.clone().lerp(to, 0.5).add(new THREE.Vector3(0, 0.35, 0)), to]);
      k.add('silk', new THREE.TubeGeometry(way, 10, 0.13, 7), { color: bark });
      if (Math.abs(a) > 0.35) for (let j = 0; j < 3; j++) { const p = way.getPoint(0.55 + j * 0.2), h = j === 1 ? p.y : 1.3 + j * 0.5; k.add('silk', new THREE.CylinderGeometry(0.035, j === 1 ? 0.06 : 0.012, h, 5), { at: [p.x, p.y - h / 2, p.z], color: '#8a6a55' }); }
    }
    let seed = 11; const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647, green = this.dawn ? ['#6f8f3e', '#87a34a', '#58793a'] : ['#4d6238', '#64743c', '#3e5236'];
    for (let i = 0; i < 46; i++) { const a = rand() * Math.PI * 2, d = Math.sqrt(rand()), r = 0.55 + rand() * 0.5; k.add('silk', new THREE.IcosahedronGeometry(r, 1).scale(1.25, 0.72, 1), { at: [x + Math.cos(a) * d * 4.4, 4.75 + (1 - d) * 1.1 + rand() * 0.4, z + Math.sin(a) * d * 1.9], ry: a, color: green[i % 3] }); }
    for (let i = 0; i < 40; i++) { const a = i * 2.4, d = 0.55 + (i % 5) * 0.11; borrowed.bush.call(this, k, x + Math.cos(a) * d * 4.6, 3.75 + (i % 4) * 0.3, z + Math.abs(Math.sin(a)) * d * 2 + 0.3, 0.75, i); }
    for (let i = 0; i < 26; i++) borrowed.bush.call(this, k, x - 5.4 + i * 0.44, 3.0 + Math.abs(i - 12.5) * -0.02 + (i * 5 % 4) * 0.1, z + 0.9 + (i % 3) * 0.35, 0.8, i * 3); // the lowest leaves, at the top of the picture
    for (let i = 0; i < 7; i++) borrowed.diya.call(this, k, x - 1.8 + i * 0.6, 0.49, z + 2.05 - Math.abs(i - 3) * 0.16);
    k.add('contact', this.patch(6.4, 5.6), { at: [x, 0.004, z] });
  }

  well(k, x, z) {
    k.add('silk', turned([[0.62, 0], [0.66, 0.05], [0.62, 0.62], [0.68, 0.66], [0.68, 0.72], [0.5, 0.72], [0.5, 0.3]], 24), { at: [x, 0, z], color: '#a98a78' }); k.add('silk', turned([[0.62, 0], [0.66, 0.05], [0.62, 0.62], [0.68, 0.66], [0.68, 0.72], [0.5, 0.72], [0.5, 0.3]], 24), { at: [x, 0, z], ry: Math.PI, color: '#a98a78' });
    for (const s of [-1, 1]) k.add('silk', box(0.09, 1.7, 0.09), { at: [x + s * 0.6, 0.85, z], color: '#6a4632' });
    k.add('silk', new THREE.CylinderGeometry(0.06, 0.06, 1.4, 8).rotateZ(Math.PI / 2), { at: [x, 1.66, z], color: '#7d543b' }); k.add('silk', new THREE.CylinderGeometry(0.012, 0.012, 0.75, 4), { at: [x, 1.3, z], color: '#d8c19a' }); k.add('silk', new THREE.CylinderGeometry(0.13, 0.1, 0.22, 12), { at: [x, 0.86, z], color: '#8a6a55' });
    k.add('contact', this.patch(2, 1.8), { at: [x, 0.004, z] });
  }

  house(k, x, z, s) {
    const mud = this.dawn ? '#e0b88e' : '#b97f5e';
    k.add('silk', new THREE.CylinderGeometry(1.45 * s, 1.55 * s, 1.9 * s, 22), { at: [x, 0.95 * s, z], color: mud }); k.add('silk', new THREE.CylinderGeometry(1.57 * s, 1.6 * s, 0.35 * s, 22), { at: [x, 0.17 * s, z], color: '#8c4a3a' });
    for (const [r, h, y] of [[2.05, 1.5, 2.45], [1.45, 1.15, 2.95]]) k.add('silk', new THREE.ConeGeometry(r * s, h * s, 22), { at: [x, y * s, z], color: r > 2 ? '#a5854f' : '#b99a5e' });
    k.add('bright', slab(0.62 * s, 1.15 * s, 0.04, 0.01), { at: [x + 0.25, 0.75 * s, z + 1.53 * s], color: '#e08a3c' }); this.glows.push({ at: [x + 0.25, 0.8 * s, z + 1.7 * s], size: 1.8, color: '#ff9a45', power: 0.5 });
    for (let i = 0; i < 7; i++) k.add('silk', ball(0.05 * s, 6, 5), { at: [x - 0.75 * s + i * 0.08, (1.35 + (i % 2) * 0.09) * s, z + 1.45 * s], color: '#f3e6cf' }); // white wall painting
  }

  open() {}
  dispose() { this.root.traverse((o) => o.isMesh && o.geometry.dispose()); this.air.map.dispose(); this.air.dispose(); }
}
