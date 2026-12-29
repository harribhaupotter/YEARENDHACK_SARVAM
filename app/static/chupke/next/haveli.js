// The haveli: a row of carved bays in front of a moonlit courtyard. All fixed geometry is merged by material.
// Drop-in replacement for ../world/haveli.js: same exports, same walkable layout.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import * as tex from './textures.js';

export const BAY = 3.2, WALL_Z = -2.5, DEPTH = 0.5, HEIGHT = 4.5;
/** Resolves when the photo surfaces are in place. The scene is complete without waiting for it. */
export const ready = tex.ready;

const SAND = '#b87c5d', PALE = '#dcae86', CREAM = '#ecc8a0', DEEP = '#93503f', BRASS = '#d9a441', IRON = '#4a3d3a', TEAK = '#8a5231', NIGHT = '#8d86a8';
const YARD_Y = -1.55, YARD_Z = -15; // the courtyard lies a little below the gallery
const EYE = 0.6; // the camera stands this far left of what it looks at
const still = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
const mix = (a, b, t) => a + (b - a) * t, step = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };

export function materials() {
  const map = {
    stone: tex.stone(), stoneNormal: tex.stoneNormal(), stoneRough: tex.stoneRough(), grain: tex.grain(), grainNormal: tex.grainNormal(),
    floor: tex.floor(), floorNormal: tex.floorNormal(), floorRough: tex.floorRough(), carving: tex.carving(), carvingNormal: tex.carvingNormal(),
    border: tex.border(), rug: tex.rug(), frieze: tex.frieze(), mural: tex.mural(), wood: tex.wood(), cloth: tex.cloth(), leaves: tex.leaves(),
    sky: tex.sky(), moon: tex.moon(), pool: tex.pool(), contact: tex.contact(), shaft: tex.shaft(), digits: tex.digits(), passage: tex.passage(), room: tex.room(),
  };
  const std = (o) => new THREE.MeshStandardMaterial({ roughness: 0.85, ...o }), flat = (o) => new THREE.MeshBasicMaterial(o);
  const n = (k) => new THREE.Vector2(k, k), double = THREE.DoubleSide;
  const decal = (o) => flat({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, ...o });
  const time = { value: 0 };
  const cloth = std({ map: map.cloth, vertexColors: true, side: double, roughness: 0.75 });
  cloth.onBeforeCompile = (s) => { // a light draught; the attribute says how free the cloth is
    s.uniforms.uTime = time;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float sway; uniform float uTime;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed.x += sway * (.035 * sin(uTime * .9 + position.x * 2. + position.y) + .012 * sin(uTime * 2.3 + position.y * 5.));\ntransformed.z += sway * .06 * sin(uTime * 1.1 + position.x * 1.7 + position.y * 1.4);');
  };
  cloth.userData.time = time;
  return {
    map,
    floor: std({ map: map.floor, color: '#a5a7c6', normalMap: map.floorNormal, normalScale: n(0.55), roughness: 0.8, roughnessMap: map.floorRough, envMap: map.room, envMapIntensity: 0.5 }),
    stone: std({ map: map.stone, normalMap: map.stoneNormal, normalScale: n(1.2), roughnessMap: map.stoneRough, roughness: 1, vertexColors: true }),
    plain: std({ map: map.grain, normalMap: map.grainNormal, normalScale: n(0.35), vertexColors: true, roughness: 0.72 }),
    carved: std({ map: map.carving, normalMap: map.carvingNormal, normalScale: n(1.1), vertexColors: true, roughness: 0.8 }),
    border: std({ map: map.border, roughness: 0.8 }),
    silk: std({ vertexColors: true, roughness: 0.6, side: double }),
    brass: std({ vertexColors: true, roughness: 0.34, metalness: 0.72, envMap: map.room, envMapIntensity: 1.5 }),
    person: std({ vertexColors: true, roughness: 0.82, side: double }),
    rug: std({ map: map.rug, roughness: 1 }),
    frieze: std({ map: map.frieze }),
    mural: std({ map: map.mural }),
    wood: std({ map: map.wood, vertexColors: true, roughness: 0.62, envMap: map.room, envMapIntensity: 0.4 }),
    cloth,
    leaf: std({ map: map.leaves, vertexColors: true, alphaTest: 0.45, side: double, roughness: 0.8 }),
    digits: std({ map: map.digits, roughness: 0.4, metalness: 0.2, emissive: '#6b4a18', emissiveIntensity: 0.55, emissiveMap: map.digits }),
    sky: flat({ map: map.sky, fog: false }),
    moon: flat({ map: map.moon, fog: false, transparent: true, depthWrite: false }),
    bright: flat({ vertexColors: true, fog: false }),
    passage: flat({ map: map.passage, fog: false }),
    shade: flat({ colorWrite: false, depthWrite: false }),
    contact: decal({ map: map.contact }),
    pool: decal({ map: map.pool, blending: THREE.AdditiveBlending, opacity: 0.5, fog: false }),
    shaft: flat({ map: map.shaft, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: double, opacity: 0.5, fog: false }),
  };
}

// ---- merging -----------------------------------------------------------------------------------

const TILE = { stone: 2.6, plain: 1.6, carved: 1, floor: 2.4 }; // metres per texture repeat, projected along the nearest axis
const NO_CAST = new Set(['shaft', 'sky', 'rug', 'frieze', 'border', 'mural', 'floor', 'pool', 'contact', 'bright', 'leaf', 'moon']);
const SPLIT = new Set(['plain', 'stone', 'carved', 'brass', 'silk', 'cloth']);
const NO_RECEIVE = new Set(['shaft', 'sky', 'pool', 'contact', 'bright', 'shade', 'moon']);

const TINT = new THREE.Color();
export class Kit {
  /** quiet: what is added now casts no shadow. cut: x positions where a long building is split, so that parts out of view are skipped. */
  constructor(cut = []) { this.parts = {}; this.quiet = false; this.cut = cut; }
  hush(f) { const was = this.quiet; this.quiet = true; f(); this.quiet = was; }
  add(mat, geo, { at = [0, 0, 0], ry = 0, color = '#ffffff', keep = false } = {}) {
    if (geo.index) { const g = geo.toNonIndexed(); geo.dispose(); geo = g; }
    if (ry) geo.rotateY(ry);
    const P = geo.attributes.position.array, n = P.length / 3; // plain arrays: there are half a million numbers to move
    for (let i = 0; i < P.length; i += 3) { P[i] += at[0]; P[i + 1] += at[1]; P[i + 2] += at[2]; }
    if (!keep) {
      const c = TINT.set(color), a = new Float32Array(n * 3), worn = mat === 'stone' || mat === 'plain' || mat === 'carved';
      for (let i = 0; i < n; i++) { // soot in the recesses, dirt near the floor
        const y = P[i * 3 + 1], z = P[i * 3 + 2], k = worn && z > -3.3 ? mix(0.5, 1, step(WALL_Z - 0.42, WALL_Z + 0.02, z)) * mix(0.66, 1, step(-0.02, 0.5, y)) : 1;
        a[i * 3] = c.r * k; a[i * 3 + 1] = c.g * k * mix(0.96, 1, k); a[i * 3 + 2] = c.b * mix(k, 1, 0.12);
      }
      geo.setAttribute('color', new THREE.BufferAttribute(a, 3));
    }
    if (mat === 'brass' || mat === 'bright' || mat === 'silk') geo.deleteAttribute('uv'); // untextured
    const s = TILE[mat];
    if (s) {
      const uv = new Float32Array(n * 2);
      for (let i = 0; i < n; i += 3) {
        const q = i * 3, ax = P[q + 3] - P[q], ay = P[q + 4] - P[q + 1], az = P[q + 5] - P[q + 2], bx = P[q + 6] - P[q], by = P[q + 7] - P[q + 1], bz = P[q + 8] - P[q + 2];
        const nx = Math.abs(ay * bz - az * by), ny = Math.abs(az * bx - ax * bz), nz = Math.abs(ax * by - ay * bx);
        const u = nx > ny && nx > nz ? 2 : 0, v = u === 0 && ny > nz ? 2 : 1;
        for (let j = 0; j < 3; j++) { uv[(i + j) * 2] = P[q + j * 3 + u] / s; uv[(i + j) * 2 + 1] = P[q + j * 3 + v] / s; }
      }
      geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    }
    const key = SPLIT.has(mat) ? `${mat}|${this.quiet ? 'quiet' : ''}|${this.cut.filter((x) => at[0] > x).length}` : mat;
    (this.parts[key] ??= []).push(geo);
  }
  build(root, mats) {
    const made = {};
    for (const [key, list] of Object.entries(this.parts)) {
      const [name, quiet] = key.split('|'), mesh = made[key] = new THREE.Mesh(mergeGeometries(list), mats[name]);
      list.forEach((g) => g.dispose());
      mesh.castShadow = !NO_CAST.has(name) && !quiet; mesh.receiveShadow = !NO_RECEIVE.has(name);
      mesh.renderOrder = { shaft: 4, moon: -1, contact: 1, pool: 2 }[name] || 0;
      root.add(mesh);
    }
    return made;
  }
}

// ---- shapes ------------------------------------------------------------------------------------

const V2 = (pts) => pts.map(([x, y]) => new THREE.Vector2(x, y));
const extrude = (pts, depth, bevel = 0, holes = []) => {
  const s = new THREE.Shape(V2(pts)); s.holes = holes.map((h) => new THREE.Path(V2(h)));
  return new THREE.ExtrudeGeometry(s, { depth: Math.max(0.001, depth - bevel), bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 1, curveSegments: 1 });
};
export const box = (w, h, d) => new THREE.BoxGeometry(w, h, d);
/** A box with chamfered front edges, so that mouldings catch the light. Centred like BoxGeometry. */
export const slab = (w, h, d, b = 0.018) => once(`slab ${w} ${h} ${d} ${b}`, () => extrude([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], d - b, b).translate(0, 0, -d / 2 + b));
export const turned = (pts, seg = 14) => new THREE.LatheGeometry(V2(pts), seg, Math.PI);
export const ball = (r, a = 8, b = 6) => new THREE.SphereGeometry(r, a, b);
function fluted(pts, flutes, depth, seg = flutes * 4) {
  const g = turned(pts, seg), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), k = 1 - depth * (1 - Math.abs(Math.sin(Math.atan2(x, z) * flutes / 2))); p.setX(i, x * k); p.setZ(i, z * k); }
  g.computeVertexNormals();
  return g;
}
/** Ring of petals standing at radius r and leaning out. */
function petals(n, r, y, h, w, lean, thick = 0.35) {
  return mergeGeometries(Array.from({ length: n }, (_, i) => {
    const g = ball(1, 6, 5).scale(w, h / 2, w * thick), p = g.attributes.position;
    for (let k = 0; k < p.count; k++) p.setX(k, p.getX(k) * (1 - 0.35 * Math.max(0, p.getY(k) / h * 2))); // pointed tips
    return g.translate(0, h / 2, 0).rotateX(lean).translate(0, y, r).rotateY((i * 2 * Math.PI) / n);
  }));
}

/** Smooth pointed arch from the left foot to the right foot: half-width w, spring s, apex a, offset outwards by g. */
function ogee(w, s, a, g = 0, N = 44) {
  const pts = [[-w - g, 0]], H = a - s + g * 1.15;
  for (let i = 0; i <= N; i++) {
    const t = (i / N) * Math.PI, c = Math.cos(t), up = Math.sin(t);
    pts.push([-c * (w + g), s + H * (0.88 * up ** 0.92 + 0.12 * Math.max(0, 1 - Math.abs(c) * 3.6) ** 1.6)]);
  }
  pts.push([w + g, 0]);
  return pts;
}
/** The same arch cut into round foils that meet in points: the Mughal cusped arch. */
function cusped(w, s, a, { foils = 9, inset = 0.15, seg = 7, g = 0, fit = 0.02 } = {}) {
  const base = ogee(w - inset, s, a - inset * 0.8, g, 220).slice(1, -1), len = [0];
  for (let i = 1; i < base.length; i++) len.push(len[i - 1] + Math.hypot(base[i][0] - base[i - 1][0], base[i][1] - base[i - 1][1]));
  const at = (d) => { let i = 1; while (i < len.length - 1 && len[i] < d) i++; const t = (d - len[i - 1]) / (len[i] - len[i - 1]); return [mix(base[i - 1][0], base[i][0], t), mix(base[i - 1][1], base[i][1], t)]; };
  const total = len.at(-1), mid = (foils - 1) / 2, unit = total / (foils + 0.35), cut = [0];
  for (let i = 0; i < foils; i++) cut.push(cut[i] + unit * (i === mid ? 1.35 : 1));
  const tips = cut.map(at), limit = ogee(w, s, a, g + fit), out = [[-w - g, 0], [-w - g, s - 0.05]];
  for (let i = 0; i < foils; i++) {
    const [p, q] = [tips[i], tips[i + 1]], c = Math.hypot(q[0] - p[0], q[1] - p[1]), h = c * 0.43, R = (c * c / 4 + h * h) / (2 * h);
    const nx = -(q[1] - p[1]) / c, ny = (q[0] - p[0]) / c, mx = (p[0] + q[0]) / 2 + nx * (h - R), my = (p[1] + q[1]) / 2 + ny * (h - R);
    let a0 = Math.atan2(p[1] - my, p[0] - mx), a1 = Math.atan2(q[1] - my, q[0] - mx); if (a1 > a0) a1 -= 2 * Math.PI;
    for (let k = i ? 1 : 0; k <= seg; k++) {
      const t = mix(a0, a1, k / seg), lift = i === mid ? 0.075 * Math.max(0, 1 - Math.abs(k / seg - 0.5) * 3.4) : 0;
      let x = mx + Math.cos(t) * R, y = my + Math.sin(t) * R + lift;
      for (let n = 0; n < 12 && !inside(limit, x, y); n++) { x = mix(x, (p[0] + q[0]) / 2, 0.12); y = mix(y, (p[1] + q[1]) / 2, 0.12); } // never cut into the moulding
      out.push([x, y]);
    }
  }
  out.push([w + g, s - 0.05], [w + g, 0]);
  return out;
}
/** Raised ring between two arches, z from 0 to depth, front edges chamfered. s is the spring height of the arch. */
function band(outer, inner, depth, bevel, s) {
  const W = outer.at(-1)[0], hit = ([x, y]) => { // the outer point across from an inner one
    if (y <= s) return [x < 0 ? -W : W, y];
    let best = [x, y], far = 0; const dx = x, dy = y - s;
    for (let i = 1; i < outer.length; i++) {
      const [ax, ay] = outer[i - 1], ex = outer[i][0] - ax, ey = outer[i][1] - ay, det = ex * dy - ey * dx; if (Math.abs(det) < 1e-9) continue;
      const t = (ex * (ay - s) - ey * ax) / det, u = (dx * (ay - s) - dy * ax) / det;
      if (t > far && u >= -1e-6 && u <= 1 + 1e-6) { far = t; best = [dx * t, s + dy * t]; }
    }
    return best;
  };
  const O = outer.length === inner.length ? outer : inner.map(hit), pos = [], uv = [];
  const rings = inner.map((p, i) => { const q = O[i], d = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1, b = Math.min(bevel, d / 3) / d, a = (t, z) => [mix(p[0], q[0], t), mix(p[1], q[1], t), z]; return [a(0, 0), a(0, depth - bevel), a(b, depth), a(1 - b, depth), a(1, depth - bevel), a(1, 0)]; });
  for (let i = 1; i < rings.length; i++) for (let k = 1; k < 6; k++) { const a = rings[i - 1][k - 1], b = rings[i][k - 1], c = rings[i][k], d = rings[i - 1][k]; for (const v of [a, b, c, a, c, d]) { pos.push(...v); uv.push(0, 0); } }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals(); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  return g;
}
/** Flat ribbon between two arches with the same number of points; u runs along the arch. */
function ribbon(outer, inner, repeat) {
  const pos = [], uv = [], n = outer.length; let d = 0; const len = [0];
  for (let i = 1; i < n; i++) len.push(d += Math.hypot(outer[i][0] - outer[i - 1][0], outer[i][1] - outer[i - 1][1]));
  const reps = Math.round(d / repeat);
  for (let i = 1; i < n; i++) {
    const q = [[inner, i - 1, 0], [inner, i, 0], [outer, i, 1], [inner, i - 1, 0], [outer, i, 1], [outer, i - 1, 1]];
    for (const [c, k, v] of q) { pos.push(c[k][0], c[k][1], 0); uv.push(len[k] / d * reps, v); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  // The arch runs left to right over the top, so turn the triangles to face the room.
  const p = g.attributes.position, t = g.attributes.uv;
  for (let i = 0; i < p.count; i += 3) for (const at of [p, t]) { const m = at.itemSize, A = at.array; for (let k = 0; k < m; k++) { const v = A[(i + 1) * m + k]; A[(i + 1) * m + k] = A[(i + 2) * m + k]; A[(i + 2) * m + k] = v; } }
  g.computeVertexNormals();
  if (g.attributes.normal.getZ(0) < 0) { for (let i = 0; i < p.count; i += 3) for (const at of [p, t]) { const m = at.itemSize, A = at.array; for (let k = 0; k < m; k++) { const v = A[(i + 1) * m + k]; A[(i + 1) * m + k] = A[(i + 2) * m + k]; A[(i + 2) * m + k] = v; } } g.computeVertexNormals(); }
  return g;
}
const inside = (pts, x, y) => { let c = false; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) if ((pts[i][1] > y) !== (pts[j][1] > y) && x < ((pts[j][0] - pts[i][0]) * (y - pts[i][1])) / (pts[j][1] - pts[i][1]) + pts[i][0]) c = !c; return c; };
const starPts = (x, y, r1, r2, n, turn = 0) => Array.from({ length: n * 2 }, (_, i) => { const a = turn - (i * Math.PI) / n, r = i % 2 ? r2 : r1; return [x + Math.cos(a) * r, y + Math.sin(a) * r]; });

/** Pierced stone screen: every hole is real, so the moon draws it on the floor. */
function screen(outline, x0, x1, y0, y1, kind) {
  const holes = [], room = (pts) => pts.every(([x, y]) => x > x0 + 0.015 && x < x1 - 0.015 && y > y0 + 0.015 && y < y1 - 0.015 && inside(outline, x, y)), put = (h) => { if (room(h)) holes.push(h); };
  const cx = (x0 + x1) / 2;
  if (kind === 'star') { // eight-pointed stars and crosses
    const nx = Math.round((x1 - x0 - 0.03) / 0.29), s = (x1 - x0 - 0.03) / nx, ny = Math.floor((y1 - y0) / s), oy = (y1 - y0 - ny * s) / 2;
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const x = x0 + 0.015 + (i + 0.5) * s, y = y0 + oy + (j + 0.5) * s;
      put(starPts(x, y, s * 0.47, s * 0.35, 8));
      if (i && j) put(starPts(x - s / 2, y - s / 2, s * 0.33, s * 0.125, 4));
    }
  } else { // six-pointed stars in a honeycomb
    const s = 0.262, rows = Math.ceil((y1 - y0) / (s * 0.866)), top = Math.round(((x1 - x0) / 2) / s) + 1;
    for (let j = 0; j <= rows; j++) for (let i = -top; i <= top; i++) {
      const x = cx + (i + (j % 2) / 2) * s, y = y0 + 0.155 + j * s * 0.866;
      put(starPts(x, y, s * 0.475, s * 0.29, 6, Math.PI / 6));
      for (const f of [-1, 1]) put(starPts(x, y + f * s * 0.577, s * 0.13, s * 0.065, 3, f * Math.PI / 2));
    }
  }
  return holes;
}

const cache = new Map(); // shapes that never change between levels
const loose = (g) => (g.index ? g.toNonIndexed() : g);
const once = (key, make) => { if (!cache.has(key)) cache.set(key, loose(make())); return cache.get(key).clone(); };

const plans = new Map(), plan = (key, make) => { if (!plans.has(key)) plans.set(key, make()); return plans.get(key); };

const OPENINGS = { jaali: [1.05, 1.75, 3.1], open: [1.12, 1.75, 3.1], niche: [0.85, 1.6, 2.75], door: [0.88, 1.65, 2.75], vault: [1.22, 1.75, 3.15] };

export class Haveli {
  /** bays: list of types from left to right; bay 0 sits at x0. */
  constructor(mats, bays, x0, { rugs = [], seats = [], lanterns = [], urns = [], columns = [], planters = [], hoops = [], moon = null, decor = null, curtain = '#ffffff', main = 0 } = {}) {
    this.moonAt = moon; this.decor = decor; this.dye = curtain;
    this.root = new THREE.Group(); this.mats = mats;
    this.glows = []; this.lamps = []; this.leaves = []; this.own = []; this.doors = []; this.main = main; this.turned = {};
    const x1 = x0 + (bays.length - 1) * BAY, mid = (x0 + x1) / 2, span = bays.length * BAY, front = WALL_Z;
    const k = new Kit(bays.length > 10 ? [mid - 7, mid + 7] : []);

    k.add('floor', new THREE.PlaneGeometry(span + 40, 37.2).rotateX(-Math.PI / 2), { at: [mid, 0, 15.5] });
    // Every other screen stays open above the transom, so that the courtyard and the moon show in every level.
    const near = bays.reduce((b, t, i) => (t === 'jaali' && (b < 0 || Math.abs(x0 + i * BAY) < Math.abs(x0 + b * BAY)) ? i : b), -1);
    this.airy = bays.map((t, i) => t === 'jaali' && (i - near) % 2 === 0);
    bays.forEach((type, i) => this.bay(k, type, x0 + i * BAY, front, this.airy[i])); this.door = this.doors[main];
    k.hush(() => { for (let i = 0; i <= bays.length; i++) this.pillar(k, x0 + (i - 0.5) * BAY, front); }); // these stand in the shade of the wall

    k.quiet = true;
    // Painted frieze, cornice with dentils, brackets and eave run the whole length.
    const strip = new THREE.PlaneGeometry(span, 0.46);
    for (let i = 0; i < 4; i++) strip.attributes.uv.setX(i, strip.attributes.uv.getX(i) * span / 1.84);
    k.add('frieze', strip, { at: [mid, 3.66, front + 0.035] });
    k.add('plain', slab(span, 0.07, 0.2), { at: [mid, 3.4, front + 0.02], color: PALE });
    k.add('plain', slab(span, 0.09, 0.28), { at: [mid, 3.94, front + 0.04], color: PALE });
    k.add('stone', slab(span, 0.12, 0.95), { at: [mid, 4.3, front + 0.3], color: DEEP });
    for (let x = x0 - BAY / 2 + 0.4; x < x1 + BAY / 2; x += 0.8) k.add('plain', once('corbel', () => extrude([[0, 0], [0, 0.3], [0.44, 0.3], [0.42, 0.2], [0.24, 0.16], [0.16, 0.03]], 0.1).rotateY(-Math.PI / 2).translate(0.05, 0, 0)), { at: [x, 3.98, front], color: SAND });

    for (let i = 0, n = Math.round(span / 0.4); i < n; i++) k.add('plain', once('merlon', () => extrude([[-0.16, 0], [0.16, 0], [0.16, 0.14], [0.1, 0.24], [0.05, 0.28], [0, 0.38], [-0.05, 0.28], [-0.1, 0.24], [-0.16, 0.14]], 0.1, 0.015)), { at: [mid + (i + 0.5 - n / 2) * 0.4, 4.36, front + 0.58], color: SAND });

    // Unseen upper storey: keeps the open gallery in the building's shadow.
    k.add('shade', box(span + 30, 9, 0.3), { at: [mid, HEIGHT + 4.4, front - DEPTH / 2] });

    for (const [x, z, w, d] of rugs) {
      const g = box(w, 0.025, d);
      k.add('rug', g, { at: [x, 0.0125, z] });
      for (const s of [-1, 1]) for (let i = 0; i < 38; i++) k.add('plain', box(0.075, 0.008, 0.016), { at: [x + s * (w / 2 + 0.035), 0.008, z + (i / 37 - 0.5) * (d - 0.04)], ry: Math.sin(i * 7.7) * 0.25, color: '#d8c19a' });
    }
    k.quiet = false;
    for (const [x, z] of seats) this.seat(k, x, z);
    for (const [x, y, z] of lanterns) this.lantern(k, x, y, z);
    for (const [x, z, s] of urns) this.urn(k, x, z, s);
    k.hush(() => { for (const [x, y, z] of hoops) this.hoop(k, x, y, z); });
    for (const [x, z] of columns) this.porch(k, x, z);
    for (const [x, z, s] of planters) this.planter(k, x, z, s);
    if (decor === 'party') k.hush(() => this.mehfil(k, bays, x0, seats[0]));
    if (decor === 'kitchen') this.kitchen(k);
    if (decor === 'bedroom') this.bedroom(k);
    // The wall meets the floor in shadow.
    k.add('contact', this.patch(span + 6, 0.9), { at: [mid, 0.004, front + 0.1] });
    k.hush(() => this.courtyard(k, bays, x0, x1, mid, span));

    const made = k.build(this.root, mats);
    for (const [key, m] of Object.entries(made)) if (key.startsWith('cloth')) m.onBeforeRender = () => { mats.cloth.userData.time.value = still ? 0 : (performance.now() / 1000) % 3600; };
    if (made.moon) this.hang(made.moon);
  }

  /** Flat square on the floor for soft shadows and lamplight. */
  patch(w, d) { return new THREE.PlaneGeometry(w, d).rotateX(-Math.PI / 2); }

  // ---- one bay -----------------------------------------------------------------------------------

  bay(k, type, x, z, airy) {
    const [w, s, a] = OPENINGS[type], B = BAY / 2, outline = plan('outline' + type, () => cusped(w, s, a, { foils: type === 'niche' || type === 'door' ? 7 : 9 }));
    const G = 0.075, ringIn = ogee(w, s, a, G), ringOut = ogee(w, s, a, G + 0.17);
    // Wall, painted band, raised moulding, cusped lining, and a second, deeper order of cusps.
    k.add('stone', once('wall' + type, () => extrude([[-B, 0], ...ogee(w, s, a, G - 0.03), [B, 0], [B, HEIGHT], [-B, HEIGHT]], DEPTH)), { at: [x, 0, z - DEPTH], color: SAND });
    k.add('border', once('border' + type, () => ribbon(ringOut, ringIn, 0.68)), { at: [x, 0, z + 0.014] });
    k.add('plain', once('mould' + type, () => band(ogee(w, s, a, G + 0.245), ringOut, 0.075, 0.022, s)), { at: [x, 0, z], color: PALE });
    k.add('plain', once('line' + type, () => band(ringIn, ogee(w, s, a, G - 0.04), 0.05, 0.012, s)), { at: [x, 0, z], color: CREAM });
    k.add('plain', once('cusp' + type, () => band(ogee(w, s, a, G - 0.03), outline, 0.15, 0.024, s)), { at: [x, 0, z - 0.13], color: CREAM });
    k.add('plain', once('cusp2' + type, () => band(ogee(w, s, a, 0.02), cusped(w - 0.055, s - 0.02, a - 0.075, { foils: type === 'niche' || type === 'door' ? 7 : 9, fit: 0.04 }), 0.09, 0.016, s)), { at: [x, 0, z - 0.25], color: PALE });

    // Carved spandrels inside a raised rectangular frame.
    const X = 1.34, Y0 = s + 0.1, Y1 = 3.33, arch = ogee(w, s, a, G + 0.24).filter(([px, py]) => py > Y0 && Math.abs(px) < X);
    if (arch.length > 4) for (const sx of [-1, 1]) {
      const half = arch.filter(([px]) => px * sx > 0.02).map(([px, py]) => [px * sx, py]).sort((p, q) => p[1] - q[1] || q[0] - p[0]);
      const tri = [[X, Y0], [X, Y1], [0.03, Y1], ...half.reverse()];
      let g = new THREE.ShapeGeometry(new THREE.Shape(V2(tri)));
      if (sx < 0) { g = loose(g).rotateY(Math.PI); const P = g.attributes.position; for (let i = 0; i < P.count; i += 3) { const v = [0, 1, 2].map((c) => P.getComponent(i + 1, c)); for (let c = 0; c < 3; c++) { P.setComponent(i + 1, c, P.getComponent(i + 2, c)); P.setComponent(i + 2, c, v[c]); } } const N = g.attributes.normal; for (let i = 0; i < N.count; i++) N.setXYZ(i, 0, 0, 1); }
      k.add('carved', g, { at: [x, 0, z + 0.016], color: '#cf9c7c' });
      k.add('plain', slab(0.05, Y1 + 0.02, 0.09), { at: [x + sx * (X + 0.02), Y1 / 2, z + 0.03], color: PALE });
      this.rosette(k, x + sx * Math.min(1.12, w + 0.12), Math.min(a - 0.12, 2.86), z + 0.02, 0.15);
    }
    k.add('plain', slab(2 * X + 0.09, 0.05, 0.09), { at: [x, Y1 + 0.02, z + 0.03], color: PALE });
    k.add('plain', once('finial', () => mergeGeometries([turned([[0, 0], [0.05, 0.01], [0.075, 0.05], [0.05, 0.1], [0.022, 0.12], [0.034, 0.145], [0.012, 0.18], [0, 0.23]], 10), petals(7, 0.045, -0.03, 0.12, 0.034, 0.5)])), { at: [x, a + 0.33, z + 0.05], color: CREAM });
    for (const sx of [-1, 1]) { // imposts where the arch springs, and feet
      k.add('plain', slab(0.3, 0.06, 0.2), { at: [x + sx * (w + 0.09), s - 0.1, z - 0.01], color: CREAM });
      k.add('plain', slab(0.27, 0.035, 0.17), { at: [x + sx * (w + 0.09), s - 0.155, z - 0.01], color: PALE });
      k.add('plain', slab(0.32, 0.2, 0.24), { at: [x + sx * (w + 0.09), 0.1, z - 0.01], color: DEEP });
    }

    if (type === 'jaali') this.jaali(k, x, z, w, s, a, outline, airy);
    else if (type === 'open') this.opening(k, x, z, w, s, a);
    else if (type === 'niche') this.niche(k, x, z, w, a);
    else this.doorway(k, type === 'vault', x, z, w, a);
  }

  rosette(k, x, y, z, r) {
    k.add('plain', once('rosette' + r, () => mergeGeometries([
      new THREE.CylinderGeometry(r, r * 1.08, 0.035, 20).translate(0, 0.0175, 0), new THREE.TorusGeometry(r * 0.96, r * 0.1, 5, 20).rotateX(Math.PI / 2).translate(0, 0.035, 0),
      ...Array.from({ length: 10 }, (_, i) => ball(1, 6, 4).scale(r * 0.15, 0.03, r * 0.34).translate(0, 0.04, r * 0.5).rotateY(i * Math.PI / 5)),
    ]).rotateX(Math.PI / 2)), { at: [x, y, z], color: CREAM });
    k.add('brass', ball(r * 0.24, 10, 6), { at: [x, y, z + 0.05], color: BRASS });
  }

  jaali(k, x, z, w, s, a, outline, airy) {
    const g = once('jaali' + airy, () => {
      const edge = ogee(w, s, a, 0.03), y0 = 0.5, m = s - 0.07, half = 0.045, parts = [];
      const holes = [];
      for (const sx of [-1, 1]) { const l = sx < 0 ? -w + 0.05 : half, r = sx < 0 ? -half : w - 0.05; holes.push(...screen(edge, l, r, y0, m - half, 'star')); }
      if (airy) return extrude([[-w - 0.02, 0], [w + 0.02, 0], [w + 0.02, m], [-w - 0.02, m]], 0.07, 0, holes);
      holes.push(...screen(outline, -w, w, m + half, a, 'hex'));
      parts.push(extrude(edge, 0.07, 0, holes));
      return parts[0];
    });
    k.add('plain', g, { at: [x, 0, z - 0.32], color: '#e2b391' });
    const y = s - 0.07;
    k.add('plain', slab(2 * w, 0.09, 0.15), { at: [x, y, z - 0.27], color: CREAM });
    k.add('plain', slab(0.09, y, 0.15), { at: [x, y / 2, z - 0.27], color: CREAM });
    k.add('plain', slab(2 * w, 0.07, 0.17), { at: [x, 0.49, z - 0.26], color: CREAM });
    for (const sx of [-1, 1]) { k.add('carved', slab(w - 0.1, 0.4, 0.1), { at: [x + sx * w / 2, 0.25, z - 0.25], color: '#cf9a7a' }); k.add('plain', slab(0.05, y, 0.13), { at: [x + sx * (w - 0.02), y / 2, z - 0.27], color: CREAM }); }
    this.beam(k, x, z, w, a);
  }

  opening(k, x, z, w, s, a) {
    const g = once('rail', () => {
      const R = [[-w - 0.02, 0], [w + 0.02, 0], [w + 0.02, 0.9], [-w - 0.02, 0.9]], n = 4, step = (2 * w) / n;
      return extrude(R, 0.07, 0, Array.from({ length: n }, (_, i) => screen(R, -w + i * step + 0.03, -w + (i + 1) * step - 0.03, 0.12, 0.9, 'star')).flat());
    });
    k.add('plain', g, { at: [x, 0, z - 0.32], color: '#e2b391' });
    k.add('plain', slab(2 * w + 0.06, 0.09, 0.26), { at: [x, 0.94, z - 0.28], color: CREAM });
    k.add('plain', slab(2 * w + 0.06, 0.1, 0.16), { at: [x, 0.06, z - 0.27], color: PALE });
    for (let i = 0; i <= 4; i++) { const px = x + (i / 4 - 0.5) * 2 * (w - 0.03); k.add('plain', slab(0.075, 0.9, 0.12), { at: [px, 0.45, z - 0.27], color: CREAM }); if (i % 2 === 0 && i !== 2) k.add('brass', ball(0.045, 10, 8), { at: [px, 1.03, z - 0.27], color: BRASS }); }
    for (const sx of [-1, 1]) this.curtain(k, x, z - 0.12, w, s, a, sx);
    this.beam(k, x, z, w, a);
  }

  /** Cloth hung from the arch and tied back to the jamb. */
  curtain(k, x, z, w, s, a, sx) {
    const g = once('curtain' + sx, () => {
      const N = 30, M = 26, top = a - 0.12, pos = [], uv = [], sway = [], idx = [], tie = 1.22;
      for (let j = 0; j <= M; j++) for (let i = 0; i <= N; i++) {
        const v = j / M, u = i / N, y = mix(0.14, top, v);
        const over = Math.max(0, (y - tie) / (top - tie)), under = Math.max(0, (tie - y) / tie);
        const width = y > tie ? mix(0.15, 0.92, over ** 1.7) : mix(0.15, 0.34, under ** 0.6), edge = w + 0.02 - (y > s ? 0.98 * Math.max(0, 1 - Math.sqrt(Math.max(0, 1 - ((y - s) / (a - s + 0.02)) ** 2))) * (w) : 0);
        const px = Math.max(0.02, edge - u * Math.min(width, edge - 0.02)), pinch = 1 - Math.exp(-Math.abs(y - tie) * 9);
        const fold = Math.sin(u * Math.PI * 9 + v * 1.4) * mix(0.016, 0.045, pinch) + Math.sin(u * 23 + v * 5) * 0.008;
        pos.push(sx * px, y - (y > tie ? u * u * 0.16 * (1 - over) : -u * 0.03), fold + 0.045 * (1 - pinch)); uv.push(u * 2.2, v * 2.6); sway.push(y > tie ? u * Math.sin(over * Math.PI) * 0.8 : under * (0.5 + u * 0.5));
      }
      for (let j = 0; j < M; j++) for (let i = 0; i < N; i++) { const p = j * (N + 1) + i; idx.push(...(sx < 0 ? [p, p + 1, p + N + 2, p, p + N + 2, p + N + 1] : [p, p + N + 2, p + 1, p, p + N + 1, p + N + 2])); }
      const b = new THREE.BufferGeometry();
      b.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); b.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); b.setAttribute('sway', new THREE.Float32BufferAttribute(sway, 1));
      b.setIndex(idx); b.computeVertexNormals();
      return b;
    });
    k.add('cloth', g, { at: [x, 0, z], color: this.dye });
    k.add('brass', new THREE.TorusGeometry(0.075, 0.017, 6, 14).rotateX(Math.PI / 2).scale(1.05, 1, 0.8), { at: [x + sx * (w - 0.055), 1.22, z + 0.045], color: BRASS });
    k.add('brass', turned([[0, 0], [0.032, 0.02], [0.022, 0.13], [0.03, 0.15], [0, 0.17]], 8), { at: [x + sx * (w - 0.075), 1.03, z + 0.105], color: '#e0b45c' });
  }

  niche(k, x, z, w, a) {
    k.add('mural', new THREE.PlaneGeometry(2 * w + 0.1, a - 0.58), { at: [x, 0.6 + (a - 0.58) / 2, z - 0.33] });
    k.add('carved', slab(2 * w, 0.6, 0.5), { at: [x, 0.3, z - 0.15], color: '#d59f80' });
    k.add('plain', slab(2 * w + 0.1, 0.07, 0.62, 0.025), { at: [x, 0.64, z - 0.1], color: CREAM });
    k.add('plain', slab(2 * w, 0.045, 0.52), { at: [x, 0.585, z - 0.1], color: PALE });
    k.add('plain', slab(2 * w, 0.09, 0.54), { at: [x, 0.05, z - 0.12], color: DEEP });
    for (const dx of [-0.42, 0, 0.42]) this.diya(k, x + dx, 0.676, z + 0.04);
    k.add('pool', new THREE.PlaneGeometry(2.1, 1.7), { at: [x, 1.05, z - 0.325] });
    k.add('pool', this.patch(2.6, 1.3), { at: [x, 0.006, z + 0.5] });
    for (const sx of [-1, 1]) { // small brass pots beside the lamps
      k.add('brass', once('lota', () => turned([[0, 0], [0.05, 0], [0.045, 0.02], [0.085, 0.08], [0.075, 0.14], [0.035, 0.175], [0.04, 0.195], [0.065, 0.21], [0.05, 0.212], [0, 0.19]], 14)), { at: [x + sx * 0.65, 0.676, z - 0.06], color: '#c98d3a' });
    }
  }

  // ---- doors ---------------------------------------------------------------------------------------

  doorway(k, vault, x, z, w, a) {
    for (const sx of [-1, 1]) this.leaf(vault, x, z, w, a, sx);
    k.add('plain', slab(2 * w + 0.36, 0.1, 0.56, 0.025), { at: [x, 0.05, z - 0.18], color: CREAM });
    k.add('plain', slab(2 * w + 0.66, 0.045, 0.3, 0.02), { at: [x, 0.022, z + 0.13], color: PALE });
    // A lit passage behind the door, hidden until it opens.
    const glow = new THREE.Mesh(new THREE.PlaneGeometry(2 * w + 1.4, a + 0.6), this.mats.passage);
    glow.position.set(x, a / 2, z - 2.6); glow.castShadow = true; this.root.add(glow); this.own.push(glow.geometry);
    k.add('floor', box(2 * w + 0.5, 0.02, 2.2), { at: [x, -0.01, z - 1.55] });
    for (const sx of [-1, 1]) k.add('stone', box(0.2, a + 0.4, 2.1), { at: [x + sx * (w + 0.35), a / 2, z - 1.56], color: SAND });
    k.add('stone', box(2 * w + 0.9, 0.2, 2.1), { at: [x, a + 0.35, z - 1.56], color: DEEP });
    for (const sx of [-1, 1]) this.urn(k, x + sx * (w + 0.52), z + 0.42, 0.85);
    if (this.decor !== 'ghost') k.hush(() => this.garland(k, x, z + 0.12, w, a));
    this.doors.push({ x, z, w, a });
  }

  /** Marigolds over the door. */
  garland(k, x, z, w, a) {
    const bud = (px, py, i, r = 0.034) => k.add('plain', once('bud' + r, () => new THREE.IcosahedronGeometry(r, 1).scale(1, 0.8, 1)), { at: [px, py, z + Math.sin(i * 5) * 0.006], color: i % 7 === 3 ? '#a5261f' : i % 2 ? '#f2931d' : '#ffb52e' });
    const W = w + 0.3, top = Math.min(a + 0.2, 3.1), n = 3;
    for (let s = 0; s < n; s++) for (let i = 0; i <= 15; i++) { const t = i / 15; bud(x - W + (s + t) * 2 * W / n, top - Math.sin(t * Math.PI) * 0.2, i); }
    for (let s = 0; s <= n; s++) { const px = x - W + s * 2 * W / n, m = s === 0 || s === n ? 15 : 4; for (let i = 1; i <= m; i++) bud(px, top - i * 0.056, i); bud(px, top - (m + 1) * 0.058, 3, 0.046); }
  }

  leaf(vault, x, z, w, a, sx) {
    const W = w + 0.04, H = a + 0.15, k = new Kit(), at = (u, y, d = 0) => [-sx * (u * W), y, d], timber = vault ? '#6d4a3c' : TEAK, dark = vault ? '#4f342c' : '#5f3520', metal = vault ? '#b98a3d' : BRASS;
    const plank = (cw, ch, d, u, y, dz, color) => k.add('wood', slab(cw, ch, d, Math.min(0.016, d * 0.4)), { at: at(u, y, dz), color });
    k.quiet = true; // only the timber throws a shadow
    const stud = (u, y, r, spike) => k.add('brass', spike ? turned([[r * 1.25, 0], [r * 1.15, r * 0.3], [r * 0.6, r * 0.8], [0, r * 2.1]], 8).rotateX(Math.PI / 2) : ball(r, 8, 6).scale(1, 1, 0.75), { at: at(u, y, 0.06), color: metal });
    k.add('wood', box(W, H, 0.05).translate(0, 0, -0.02), { at: at(0.5, H / 2), color: dark });
    if (vault) { // iron-bound strongroom door; the middle stays flat for the wheel lock
      for (let i = 0; i < 4; i++) plank(W / 4 - 0.012, H, 0.05, (i + 0.5) / 4, H / 2, 0.012, i % 2 ? '#7a5342' : timber);
      for (const y of [0.24, 0.66, 1.12, 1.88, 2.34, 2.8]) { k.add('brass', slab(W - 0.01, 0.13, 0.035, 0.01), { at: at(0.5, y, 0.045), color: IRON }); k.add('brass', slab(W - 0.01, 0.02, 0.012, 0.004), { at: at(0.5, y + 0.052, 0.066), color: metal }); k.add('brass', slab(W - 0.01, 0.02, 0.012, 0.004), { at: at(0.5, y - 0.052, 0.066), color: metal }); for (let i = 0; i < 5; i++) stud((i + 0.5) / 5, y, 0.03, y < 1 || y > 2); }
      for (const y of [0.45, 0.89, 2.11, 2.57]) for (let i = 0; i < 4; i++) stud((i + 0.5) / 4, y, 0.036, true);
      k.add('brass', slab(0.05, H, 0.05, 0.012), { at: at(0.97, H / 2, 0.05), color: metal });
      k.add('brass', slab(0.6, 0.62, 0.02, 0.008), { at: at(0.72, 1.5, 0.045), color: '#7c5a2c' });
    } else {
      const rails = [0.08, 0.72, 1.28, 1.98, 2.62];
      for (const u of [0.06, 0.94]) plank(0.12, H, 0.07, u, H / 2, 0.02, timber);
      for (const y of rails) plank(W - 0.22, 0.12, 0.07, 0.5, y, 0.02, timber);
      for (let r = 0; r < rails.length - 1; r++) {
        const lo = rails[r] + 0.06, hi = rails[r + 1] - 0.06, y = (lo + hi) / 2, h = hi - lo, pw = W - 0.24;
        plank(pw - 0.05, h - 0.05, 0.035, 0.5, y, 0.018, '#9b6038');
        plank(pw - 0.13, h - 0.13, 0.03, 0.5, y, 0.034, dark);
        const R = Math.min(pw, h) * 0.34;
        for (let i = 0; i < 8; i++) k.add('wood', ball(1, 7, 5).scale(R * 0.26, R * 0.52, 0.026).translate(0, R * 0.55, 0).rotateZ(i * Math.PI / 4), { at: at(0.5, y, 0.05), color: '#b5723f' });
        stud(0.5, y, 0.036);
        for (const [du, dy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) k.add('wood', ball(1, 6, 4).scale(0.05, 0.05, 0.018), { at: at(0.5 + du * (pw / 2 - 0.12) / W, y + dy * (h / 2 - 0.12), 0.045), color: '#b5723f' });
      }
      for (const y of rails) for (const u of [0.06, 0.28, 0.5, 0.72, 0.94]) stud(u, y, 0.024);
      for (let y = 0.24; y < H; y += 0.16) for (const u of [0.06, 0.94]) stud(u, y, 0.017);
    }
    const ry = vault ? 0.78 : 1.13;
    k.add('brass', new THREE.CylinderGeometry(0.05, 0.062, 0.03, 14).rotateX(Math.PI / 2), { at: at(0.86, ry + 0.07, 0.07), color: metal });
    k.add('brass', new THREE.TorusGeometry(0.075, 0.015, 7, 20), { at: at(0.86, ry, 0.1), color: metal });
    const leaf = new THREE.Group();
    leaf.position.set(x + sx * W, 0, z - 0.4);
    k.build(leaf, this.mats);
    this.root.add(leaf); this.leaves.push({ leaf, sx, i: this.doors.length });
  }

  // ---- columns and furniture -------------------------------------------------------------------------

  pillar(k, x, z) {
    const zz = z + 0.16, put = (mat, key, make, y, color) => k.add(mat, once(key, make), { at: [x, y, zz], color });
    put('plain', 'p-plinth', () => slab(0.54, 0.12, 0.52, 0.02), 0.06, DEEP);
    put('carved', 'p-die', () => slab(0.46, 0.26, 0.44, 0.02), 0.25, '#e0a888');
    put('plain', 'p-cap', () => slab(0.52, 0.06, 0.5, 0.02), 0.41, CREAM);
    put('plain', 'p-bulb', () => turned([[0.21, 0], [0.225, 0.03], [0.2, 0.06], [0.15, 0.08], [0.17, 0.13], [0.222, 0.22], [0.225, 0.3], [0.18, 0.42], [0.13, 0.5], [0.15, 0.52], [0.15, 0.55], [0.125, 0.57]], 24), 0.44, SAND);
    put('plain', 'p-petal', () => petals(12, 0.158, 0, 0.36, 0.058, 0.17), 0.52, PALE);
    put('plain', 'p-petal2', () => petals(12, 0.2, 0, 0.17, 0.05, 0.5).rotateY(Math.PI / 12), 0.46, CREAM);
    put('plain', 'p-shaft', () => fluted(Array.from({ length: 9 }, (_, i) => [0.136 - 0.016 * (i / 8) + 0.008 * Math.sin(i / 8 * Math.PI), i / 8 * 1.12]), 12, 0.13), 1.0, PALE);
    put('plain', 'p-ring', () => turned([[0.11, 0], [0.155, 0.02], [0.165, 0.045], [0.155, 0.07], [0.125, 0.085], [0.15, 0.1], [0.15, 0.12], [0.11, 0.135]], 24), 2.1, CREAM);
    put('plain', 'p-bell', () => turned([[0.12, 0], [0.13, 0.06], [0.17, 0.16], [0.24, 0.25], [0.25, 0.29], [0.2, 0.3]], 24), 2.22, SAND);
    put('plain', 'p-lotus', () => petals(12, 0.135, 0, 0.27, 0.052, 0.36), 2.24, CREAM);
    put('plain', 'p-abacus', () => slab(0.56, 0.07, 0.52, 0.02), 2.555, PALE);
    // Brackets: scrolls that carry the beam, to the front and to both sides.
    const scroll = () => { const p = [[0, 0]]; for (let i = 0; i <= 10; i++) { const t = i / 10; p.push([0.04 + 0.27 * t ** 0.8 + 0.022 * Math.sin(t * Math.PI * 3), 0.42 * t ** 1.5]); } p.push([0.33, 0.46], [0, 0.46]); return extrude(p, 0.13, 0.016).translate(0, 0, -0.065); };
    put('plain', 'p-brF', () => scroll().rotateY(-Math.PI / 2), 2.59, PALE);
    for (const s of [1, -1]) put('plain', 'p-br' + s, () => scroll().rotateY(s > 0 ? 0 : Math.PI), 2.59, PALE);
    put('carved', 'p-block', () => slab(0.34, 0.5, 0.34, 0.02), 2.84, '#e0a888');
    put('plain', 'p-top', () => slab(0.74, 0.08, 0.7, 0.02), 3.09, CREAM);
    put('stone', 'p-over', () => slab(0.44, 0.28, 0.34), 3.25, SAND);
    k.add('contact', this.patch(1.1, 1.0), { at: [x, 0.005, zz + 0.08] });
  }

  seat(k, x, z) {
    k.add('plain', slab(0.78, 0.07, 0.62), { at: [x, 0.035, z], color: DEEP });
    k.add('carved', slab(0.7, 0.24, 0.54), { at: [x, 0.19, z], color: '#cf9a7a' });
    for (const sx of [-1, 1]) k.add('plain', once('leg', () => turned([[0.05, 0], [0.055, 0.03], [0.035, 0.06], [0.055, 0.13], [0.04, 0.2], [0.055, 0.24]], 10)), { at: [x + sx * 0.36, 0.07, z + 0.28], color: CREAM });
    k.add('plain', slab(0.88, 0.055, 0.72, 0.02), { at: [x, 0.335, z], color: CREAM });
    k.add('plain', new THREE.CapsuleGeometry(0.075, 0.5, 4, 12).rotateZ(Math.PI / 2).scale(1.05, 0.62, 3.6), { at: [x, 0.4, z], color: '#a32638' });
    k.add('plain', new THREE.CapsuleGeometry(0.17, 0.5, 5, 16).rotateZ(Math.PI / 2), { at: [x, 0.61, z - 0.36], color: '#c98f3e' });
    for (const sx of [-1, 1]) {
      for (const d of [0.12, 0.25]) k.add('plain', new THREE.TorusGeometry(0.171, 0.012, 5, 18).rotateY(Math.PI / 2), { at: [x + sx * d, 0.61, z - 0.36], color: '#8c1f3a' });
      k.add('brass', turned([[0, 0], [0.035, 0.01], [0.03, 0.03], [0.012, 0.045], [0, 0.05]], 8).rotateZ(-sx * Math.PI / 2), { at: [x + sx * 0.415, 0.61, z - 0.36], color: BRASS });
    }
    k.add('contact', this.patch(1.5, 1.25), { at: [x, 0.005, z + 0.06] });
  }

  /** Six-sided pierced brass lantern on a chain. */
  /** A brass ring for a pet parrot, hung from the ceiling. y is its centre. */
  hoop(k, x, y, z) {
    const R = 0.27;
    k.add('brass', new THREE.TorusGeometry(R, 0.015, 7, 32), { at: [x, y, z], color: '#ffd27a' });
    k.add('brass', new THREE.CylinderGeometry(0.007, 0.007, HEIGHT - y - R, 4), { at: [x, (HEIGHT + y + R) / 2, z], color: '#a8803a' });
    for (const [dy, r] of [[R + 0.02, 0.024], [R + 0.06, 0.016], [-R - 0.02, 0.02], [-R - 0.05, 0.013]]) k.add('brass', ball(r, 8, 6), { at: [x, y + dy, z], color: BRASS });
    for (const s of [-1, 1]) k.add('brass', turned([[0, 0], [0.024, 0.008], [0.032, 0.035], [0.028, 0.037], [0, 0.015]], 10), { at: [x + s * R * 0.8, y - R * 0.6, z], color: '#e0b45c' });
  }

  lantern(k, x, y, z) {
    const top = y - 0.16, body = once('lantern', () => {
      const R = 0.155, H = 0.3, p = [];
      const non = (g) => { const o = loose(g); o.deleteAttribute('uv'); return o; };
      p.push(non(new THREE.LatheGeometry(V2([[0.02, 0.27], [0.03, 0.22], [0.02, 0.2], [0.05, 0.17], [0.1, 0.13], [0.15, 0.07], [0.165, 0.03], [0.205, 0.0], [0.2, -0.02], [0.15, -0.02]]), 6)));
      p.push(non(new THREE.LatheGeometry(V2([[0, -H - 0.17], [0.02, -H - 0.15], [0.012, -H - 0.13], [0.045, -H - 0.1], [0.1, -H - 0.06], [0.185, -H - 0.03], [0.185, -H], [0.15, -H + 0.005]]), 6)));
      for (let i = 0; i < 6; i++) {
        const t = i * Math.PI / 3; p.push(non(new THREE.CylinderGeometry(0.012, 0.012, H, 5).translate(Math.sin(t) * R, -H / 2, Math.cos(t) * R)));
        const wd = R * 0.5, face = extrude([[-wd, -H], [wd, -H], [wd, 0], [-wd, 0]], 0.012, 0, [cusped(0.058, H * 0.52, H * 0.86, { foils: 5, inset: 0.012, seg: 3 }).map(([a, b]) => [a, b - H + 0.025]).reverse()]);
        p.push(non(face.translate(0, 0, R * 0.866 - 0.006).rotateY(t + Math.PI / 6)));
        p.push(non(ball(0.016, 6, 5).translate(Math.sin(t) * 0.2, -0.035, Math.cos(t) * 0.2)));
      }
      return mergeGeometries(p);
    });
    k.add('brass', body, { at: [x, top, z], color: '#d29c3e' });
    k.add('bright', new THREE.CylinderGeometry(0.112, 0.112, 0.27, 6), { at: [x, top - 0.15, z], color: '#ff9d3c' });
    k.add('bright', ball(0.05, 8, 6).scale(1, 1.7, 1), { at: [x, top - 0.16, z + 0.09], color: '#fff2c4' });
    for (let i = 0; i < 22; i++) k.add('brass', once('link', () => new THREE.TorusGeometry(0.02, 0.006, 4, 8).scale(1, 1.5, 1)), { at: [x, top + 0.3 + i * 0.05, z], ry: (i % 2) * Math.PI / 2, color: '#a87a32' });
    this.glows.push({ at: [x, y - 0.32, z + 0.1], size: 0.55, color: '#ffd38a', power: 0.7 }, { at: [x, y - 0.34, z], size: 2.7, color: '#ff8a2c', power: 0.4 });
    k.add('pool', this.patch(4.2, 2.9), { at: [x, 0.007, z + 0.5] });
  }

  diya(k, x, y, z) {
    k.add('brass', turned([[0, 0], [0.05, 0.005], [0.088, 0.045], [0.078, 0.05], [0, 0.03]], 12), { at: [x, y, z], color: '#c98534' });
    k.add('bright', turned([[0, 0], [0.012, 0.012], [0.01, 0.035], [0, 0.07]], 6), { at: [x, y + 0.05, z + 0.02], color: '#fff0b8' });
    this.glows.push({ at: [x, y + 0.1, z + 0.02], size: 0.2, color: '#ffe0a0', power: 1.3 }, { at: [x, y + 0.13, z + 0.02], size: 0.95, color: '#ff8f2e', power: 0.45 });
  }

  urn(k, x, z, s = 1) {
    const S = (pts) => pts.map(([r, y]) => [r * s, y * s]);
    k.add('brass', turned(S([[0, 0], [0.12, 0], [0.125, 0.02], [0.085, 0.055], [0.15, 0.12], [0.215, 0.22], [0.232, 0.32], [0.215, 0.4], [0.16, 0.47], [0.085, 0.53], [0.08, 0.57], [0.11, 0.61], [0.155, 0.64], [0.15, 0.655], [0.1, 0.63], [0, 0.56]]), 24), { at: [x, 0, z], color: '#c98f38' });
    for (const [r, y] of [[0.234, 0.3], [0.231, 0.35], [0.12, 0.505]]) k.add('brass', new THREE.TorusGeometry(r * s, 0.0075 * s, 5, 24).rotateX(Math.PI / 2), { at: [x, y * s, z], color: '#7d4f1e' });
    for (let i = 0; i < 12; i++) { const t = i * Math.PI / 6; k.add('brass', once('urnleaf' + s + i, () => ball(1, 6, 4).scale(0.03 * s, 0.05 * s, 0.012 * s).rotateX(0.5).translate(0, 0.19 * s, 0.196 * s).rotateY(t)), { at: [x, 0, z], color: '#e6bb62' }); }
    k.add('contact', this.patch(0.95 * s, 0.85 * s), { at: [x, 0.0055, z + 0.03] });
  }

  /** Moonlight leaning into the room, along the same direction as the shadow light. */
  beam(k, x, z, w, a) {
    const len = 4.4, dx = 0.22 * len, dy = -0.66 * len, dz = 0.72 * len, hw = w * 0.85, y = a - 0.15;
    for (const [d, u0] of [[-0.12, 0], [-0.75, 0.31]]) {
      const top = y + d, ray = new THREE.BufferGeometry();
      ray.setAttribute('position', new THREE.Float32BufferAttribute([-hw, top, 0, hw, top, 0, hw + dx, top + dy, dz, -hw, top, 0, hw + dx, top + dy, dz, -hw + dx, top + dy, dz], 3));
      ray.setAttribute('uv', new THREE.Float32BufferAttribute([u0, 1, 1, 1, 1, 0, u0, 1, 1, 0, u0, 0], 2)); ray.computeVertexNormals();
      k.add('shaft', ray, { at: [x, 0, z - 0.1] });
    }
  }

  // ---- extras for single scenes ------------------------------------------------------------------------

  /** A free-standing column to hide behind, tied to the wall by a beam. */
  porch(k, x, z) {
    this.pillar(k, x, z - 0.16);
    k.add('carved', slab(0.3, 0.3, z - WALL_Z + 0.2), { at: [x, 3.27, (z + WALL_Z) / 2], color: '#cf9a7a' });
    k.add('plain', slab(0.5, 0.07, z - WALL_Z + 0.4), { at: [x, 3.45, (z + WALL_Z) / 2], color: CREAM });
  }

  planter(k, x, z, s = 1) {
    k.add('plain', turned([[0.2, 0], [0.24, 0.03], [0.17, 0.09], [0.24, 0.2], [0.3, 0.36], [0.27, 0.42], [0.33, 0.47], [0.33, 0.52], [0.25, 0.52], [0.22, 0.46], [0, 0.46]].map(([r, y]) => [r * s, y * s]), 20), { at: [x, 0, z], color: SAND });
    k.add('plain', petals(12, 0.245 * s, 0.17 * s, 0.17 * s, 0.05 * s, 0.35), { at: [x, 0, z], color: CREAM });
    for (let i = 0; i < 3; i++) this.bush(k, x, (0.42 + i * 0.16) * s, z, (0.72 - i * 0.14) * s, i * 2 + x);
    k.add('contact', this.patch(1.1 * s, 1 * s), { at: [x, 0.0055, z + 0.03] });
  }

  /** A musical evening: swags, garlands, a white carpet, sweets, a hookah, instruments, rows of lamps, and guests seen from behind. */
  mehfil(k, bays, x0, [sx, sz]) {
    const { door } = this, silk = ['#e58a1c', '#b3205a', '#1f8a86'];
    bays.forEach((t, i) => {
      const x = x0 + i * BAY; if (Math.abs(x) > 9) return;
      const g = new THREE.PlaneGeometry(BAY - 0.3, 1, 28, 8), p = g.attributes.position;
      for (let j = 0; j < p.count; j++) { const u = p.getX(j) / (BAY / 2 - 0.15), v = 0.5 - p.getY(j), fall = 0.12 + 0.5 * (1 - u * u); p.setXYZ(j, p.getX(j), 3.2 - fall * (0.35 + v * 0.65) * 1.15, 0.3 + 0.16 * (1 - u * u) * v + Math.sin(v * 13) * 0.03 * (1 - u * u)); }
      g.computeVertexNormals(); k.add('silk', g, { at: [x, 0, WALL_Z + 0.12], color: silk[(i + 9) % 3] });
      const h = new THREE.PlaneGeometry(BAY - 0.3, 0.05, 28, 1), q = h.attributes.position;
      for (let j = 0; j < q.count; j++) { const u = q.getX(j) / (BAY / 2 - 0.15); q.setXYZ(j, q.getX(j), 3.2 - (0.12 + 0.5 * (1 - u * u)) * 1.15 + q.getY(j), 0.31 + 0.16 * (1 - u * u) + Math.sin(13) * 0.03 * (1 - u * u)); }
      h.computeVertexNormals(); k.add('silk', h, { at: [x, 0, WALL_Z + 0.135], color: '#ffd27a' });
      if (x !== door.x) this.garland(k, x, WALL_Z + 0.12, OPENINGS[t][0], OPENINGS[t][2]);
    });
    // White carpet with a gold edge, bolsters and cushions around the host.
    k.add('silk', slab(4.3, 0.035, 1.75, 0.012), { at: [sx, 0.03, sz + 0.15], color: '#c98a2e' }); k.add('silk', slab(4.12, 0.05, 1.57, 0.016), { at: [sx, 0.032, sz + 0.15], color: '#e9dcc6' });
    const roll = (x, z, len, color, ry = 0) => { k.add('silk', new THREE.CapsuleGeometry(0.15, len, 5, 14).rotateZ(Math.PI / 2), { at: [x, 0.2, z], ry, color }); for (const e of [-1, 1]) k.add('brass', new THREE.TorusGeometry(0.15, 0.014, 5, 16).rotateY(Math.PI / 2).translate(e * len * 0.42, 0, 0), { at: [x, 0.2, z], ry, color: BRASS }); };
    roll(sx - 1.35, sz - 0.42, 0.62, '#b3205a'); roll(sx + 1.3, sz - 0.42, 0.62, '#1f7f7c');
    const cushion = (x, z, color, ry) => k.add('silk', new THREE.SphereGeometry(0.26, 14, 8).scale(1, 0.32, 1), { at: [x, 0.13, z], ry, color });
    cushion(sx - 1.7, sz + 0.55, '#d98a1f', 0.3); cushion(sx + 1.75, sz + 0.5, '#8c1f3a', 0.2);
    // Sweets on a footed tray.
    const tx = sx + 0.86, tz = sz + 0.62, gold = '#dca63f';
    k.add('brass', turned([[0, 0], [0.15, 0], [0.13, 0.03], [0.04, 0.07], [0.04, 0.17], [0.1, 0.21], [0.32, 0.225], [0.34, 0.26], [0.325, 0.262], [0.31, 0.24], [0, 0.24]], 28), { at: [tx, 0.05, tz], color: gold });
    let n = 0; for (const [r, m, y] of [[0.2, 10, 0], [0.11, 6, 0.065], [0, 1, 0.13]]) for (let i = 0; i < m; i++) { const a = i * 2 * Math.PI / m + y * 9; k.add('silk', ball(0.047, 8, 6), { at: [tx + Math.cos(a) * r, 0.335 + y, tz + Math.sin(a) * r], color: n++ % 4 === 1 ? '#f4e3c0' : '#f0921f' }); }
    // Surahi and cups.
    k.add('brass', turned([[0, 0], [0.08, 0], [0.06, 0.03], [0.13, 0.11], [0.14, 0.18], [0.09, 0.26], [0.035, 0.31], [0.03, 0.46], [0.05, 0.49], [0.025, 0.53], [0, 0.57]], 20), { at: [sx + 1.35, 0.05, sz + 0.3], color: '#c9d0da' });
    for (const [dx, dz] of [[1.2, 0.58], [1.42, 0.62], [-0.62, 0.7]]) k.add('brass', turned([[0, 0], [0.04, 0], [0.015, 0.025], [0.045, 0.06], [0.05, 0.1], [0.044, 0.1], [0, 0.06]], 12), { at: [sx + dx, 0.05, sz + dz], color: gold });
    // Hookah with a long pipe to the host.
    const hx = sx - 0.92, hz = sz + 0.5;
    k.add('brass', turned([[0, 0], [0.17, 0], [0.175, 0.03], [0.12, 0.06], [0.17, 0.14], [0.17, 0.22], [0.07, 0.31], [0.04, 0.34], [0.03, 0.4], [0.05, 0.43], [0.025, 0.47], [0.025, 0.68], [0.05, 0.7], [0.025, 0.73], [0.02, 0.8], [0.07, 0.83], [0.085, 0.92], [0.07, 0.92], [0, 0.88]], 24), { at: [hx, 0.05, hz], color: gold });
    k.add('bright', ball(0.045, 8, 5).scale(1, 0.5, 1), { at: [hx, 0.965, hz], color: '#ff5a1e' }); this.glows.push({ at: [hx, 0.98, hz], size: 0.4, color: '#ff6a2a', power: 0.8 });
    k.add('silk', new THREE.TubeGeometry(new THREE.CatmullRomCurve3([[hx + 0.04, 0.62, hz], [hx + 0.2, 0.5, hz + 0.18], [hx + 0.3, 0.1, hz + 0.22], [hx + 0.5, 0.1, hz + 0.1], [hx + 0.48, 0.46, hz - 0.25]].map((v) => new THREE.Vector3(...v))), 40, 0.017, 6), { color: '#8c1f3a' });
    // Tabla and sitar, waiting for the next song.
    const mx = sx + 2.0, mz = sz - 0.42;
    for (const [dx, dz, r, h, c] of [[-0.05, 0.12, 0.17, 0.26, '#b9bfc9'], [0.3, 0.2, 0.125, 0.31, '#7a4324']]) {
      k.add('silk', new THREE.TorusGeometry(r * 0.95, 0.045, 7, 18).rotateX(Math.PI / 2), { at: [mx + dx, 0.05, mz + dz], color: '#b3205a' });
      k.add(c === '#b9bfc9' ? 'brass' : 'silk', turned([[0, 0], [r * 0.6, 0.01], [r, h * 0.45], [r * 0.98, h * 0.8], [r * 0.9, h]], 20), { at: [mx + dx, 0.05, mz + dz], color: c });
      k.add('silk', turned([[r * 0.94, 0], [r * 0.9, 0.018], [0, 0.02]], 20), { at: [mx + dx, 0.05 + h, mz + dz], color: '#efe2c8' }); k.add('silk', new THREE.CylinderGeometry(r * 0.4, r * 0.4, 0.006, 16), { at: [mx + dx, 0.074 + h, mz + dz], color: '#1c1518' });
    }
    // Lamps on the floor in front, and petals.
    for (let i = 0; i < 9; i++) this.diya(k, sx - 3.1 + i * 0.78, 0.028, 1.02 + 0.05 * Math.sin(i * 2.6));
    for (let i = 0; i < 90; i++) { const a = i * 2.399, d = 0.35 * Math.sqrt(i); k.add('silk', new THREE.CircleGeometry(0.028 + (i % 3) * 0.008, 6).scale(1, 0.7, 1).rotateX(-Math.PI / 2), { at: [sx + Math.cos(a) * d * 1.2, 0.072 - (d > 1.4 ? 0.042 : 0), 0.1 + Math.sin(a) * d * 0.36], ry: a, color: ['#e2491f', '#f2a01d', '#d81f52'][i % 3] }); }
    k.add('pool', this.patch(8, 3.2), { at: [sx, 0.03, 0.1] });
    [[-3.45, 0.95, 0.5, '#5a7a3a', '#e9dcc6'], [-2.62, 1.25, 0.15, '#6a2a6a', '#e58a1c'], [1.75, 1.3, -0.2, '#b0452a', '#2b6f8a'], [2.62, 1.2, -0.4, '#2c4f86', '#e0b04a'], [3.6, 0.85, -0.65, '#8a6a2a', '#b3205a']].forEach((v) => this.guest(k, ...v));
  }

  /** A clay stove with a fire, pots, sacks, and strings of onions and chillies. */
  kitchen(k) {
    const x = 1.9, z = -1.75, clay = '#a5694a', pot = [[0, 0], [0.12, 0], [0.24, 0.1], [0.26, 0.2], [0.2, 0.3], [0.16, 0.33], [0.21, 0.37], [0.19, 0.38], [0, 0.32]];
    k.add('plain', slab(2.1, 0.5, 0.8, 0.05), { at: [x, 0.25, z], color: clay }); k.add('plain', slab(2.2, 0.07, 0.9, 0.03), { at: [x, 0.52, z], color: '#c08a62' });
    for (const [d, s, c] of [[-0.55, 1.1, '#6a5a58'], [0.5, 0.95, '#c98f38']]) {
      k.add('brass', turned(pot.map(([r, y]) => [r * s, y * s]), 24), { at: [x + d, 0.6, z], color: c });
      k.add('bright', new THREE.CircleGeometry(0.19, 20, 0, Math.PI), { at: [x + d, 0.1, z + 0.412], color: '#ff7a24' }); k.add('bright', new THREE.ConeGeometry(0.06, 0.2, 7), { at: [x + d, 0.2, z + 0.42], color: '#ffd98a' });
      this.glows.push({ at: [x + d, 0.22, z + 0.5], size: 0.6, color: '#ffc36a', power: 0.9 }, { at: [x + d, 0.3, z + 0.5], size: 2.4, color: '#ff7a2c', power: 0.5 });
    }
    k.add('pool', this.patch(4.6, 2.8), { at: [x, 0.007, z + 1.2] });
    for (const [sx, sz, s, c] of [[-3.9, -1.7, 1, '#b99a6a'], [-3.35, -1.85, 0.85, '#a5875a'], [4.0, -1.7, 1.05, '#b99a6a']]) k.add('plain', turned([[0, 0], [0.3, 0.02], [0.36, 0.2], [0.33, 0.5], [0.16, 0.66], [0.2, 0.78], [0, 0.72]].map(([r, y]) => [r * s, y * s]), 14), { at: [sx, 0, sz], color: c });
    for (const [bx, n, r, c] of [[-1.4, 9, 0.075, '#b5557a'], [-0.95, 14, 0.035, '#d3261c'], [3.45, 9, 0.075, '#c9803a'], [3.0, 14, 0.035, '#d3261c']]) {
      k.add('brass', new THREE.CylinderGeometry(0.008, 0.008, 1.9, 4), { at: [bx, 3.2, -1.7], color: '#8a6a3a' });
      for (let i = 0; i < n; i++) for (const e of [-1, 0, 1]) k.add('silk', r > 0.05 ? ball(r, 8, 6) : new THREE.ConeGeometry(r * 0.6, 0.17, 6).rotateX(Math.PI + e * 0.5), { at: [bx + e * r * 1.1, 2.95 - i * r * (r > 0.05 ? 1.5 : 1.9), -1.7 + (i % 2) * 0.05], color: c });
    }
    for (const [px, s] of [[-2.35, 0.9], [-1.85, 0.7]]) k.add('brass', turned(pot.map(([r, y]) => [r * 1.5 * s, y * 1.5 * s]), 24), { at: [px, 0, -1.9], color: s > 0.8 ? '#c98f38' : '#7a6a68' });
  }

  /** A child's bed with a canopy, and a wooden horse. */
  bedroom(k) {
    const x = 1.75, z = -1.5, wood = '#8a5231';
    k.add('wood', slab(2.5, 0.16, 1.15, 0.03), { at: [x, 0.38, z], color: wood }); k.add('silk', slab(2.36, 0.2, 1.05, 0.06), { at: [x, 0.54, z], color: '#f0e2d0' }); k.add('silk', slab(1.5, 0.08, 1.12, 0.03), { at: [x + 0.42, 0.65, z + 0.01], color: '#b3205a' });
    k.add('silk', new THREE.CapsuleGeometry(0.15, 0.6, 5, 14).rotateX(Math.PI / 2), { at: [x - 0.95, 0.74, z], color: '#ffd27a' });
    for (const [a, b] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) { k.add('wood', turned([[0.05, 0], [0.06, 0.3], [0.035, 0.36], [0.035, 1.9], [0.06, 1.98], [0, 2.1]], 10), { at: [x + a * 1.2, 0, z + b * 0.54], color: wood }); k.add('wood', turned([[0.05, 0], [0.06, 0.3], [0.035, 0.36], [0.035, 1.9], [0.06, 1.98], [0, 2.1]], 10), { at: [x + a * 1.2, 0, z + b * 0.54], ry: Math.PI, color: wood }); }
    k.add('silk', slab(2.55, 0.05, 1.2, 0.02), { at: [x, 1.98, z], color: '#1f7f7c' });
    for (let i = 0; i < 13; i++) k.add('silk', new THREE.CircleGeometry(0.1, 10, Math.PI, Math.PI), { at: [x - 1.2 + i * 0.2, 1.97, z + 0.61], color: i % 2 ? '#1f7f7c' : '#ffd27a' });
    const h = [-2.7, 0, -1.5]; // the horse
    k.add('wood', slab(0.8, 0.05, 0.3, 0.02), { at: [h[0], 0.06, h[2]], color: '#b3205a' }); k.add('silk', new THREE.CapsuleGeometry(0.13, 0.34, 5, 12).rotateZ(Math.PI / 2), { at: [h[0], 0.5, h[2]], color: '#e58a1c' });
    for (const [a, b] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) k.add('silk', new THREE.CylinderGeometry(0.035, 0.03, 0.4, 7), { at: [h[0] + a * 0.2, 0.25, h[2] + b * 0.08], color: '#e58a1c' });
    k.add('silk', new THREE.CapsuleGeometry(0.075, 0.28, 4, 10).rotateZ(-0.5), { at: [h[0] + 0.3, 0.74, h[2]], color: '#e58a1c' }); k.add('silk', new THREE.CapsuleGeometry(0.06, 0.14, 4, 10).rotateZ(1.2), { at: [h[0] + 0.45, 0.87, h[2]], color: '#e58a1c' });
    k.add('contact', this.patch(3, 1.7), { at: [x, 0.0055, z + 0.05] }); k.add('contact', this.patch(1.1, 0.7), { at: [h[0], 0.0055, h[2]] });
  }

  /** A seated guest in shawl and turban, back to us. ry turns them towards the host. */
  guest(k, x, z, ry, shawl, turban) {
    const put = (mat, g, color) => k.add(mat, g, { at: [x, 0.02, z], ry, color });
    const blob = (sx, sy, sz, y, zz, color, seg = 18) => put('silk', ball(1, seg, Math.round(seg * 0.6)).scale(sx, sy, sz).translate(0, y, zz), color);
    for (const e of [-1, 1]) put('silk', ball(1, 14, 8).scale(0.21, 0.09, 0.13).rotateY(e * 0.45).translate(e * 0.24, 0.1, -0.12), '#cdbd9f'); // crossed legs
    // One shawl over hips, back and shoulders, with soft folds.
    const g = new THREE.LatheGeometry(V2([[0.25, 0.0], [0.27, 0.05], [0.245, 0.14], [0.215, 0.25], [0.21, 0.36], [0.225, 0.46], [0.22, 0.53], [0.185, 0.59], [0.12, 0.63], [0.06, 0.65], [0, 0.655]]), 44), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const y = p.getY(i), a = Math.atan2(p.getX(i), p.getZ(i)), f = 1 + (0.022 * Math.sin(a * 7 + y * 9) + 0.012 * Math.sin(a * 13 - y * 6)) * step(0.62, 0.3, y);
      p.setX(i, p.getX(i) * f * (1 + 0.24 * Math.exp(-(((y - 0.5) / 0.13) ** 2)))); p.setZ(i, p.getZ(i) * f * 0.72 - 0.09 * y * y);
    }
    g.computeVertexNormals(); put('silk', g, shawl);
    put('silk', new THREE.TorusGeometry(0.262, 0.012, 5, 44).rotateX(Math.PI / 2).scale(1.02, 1, 0.76).translate(0, 0.055, 0), '#f0c25a');
    const fold = new THREE.PlaneGeometry(0.15, 0.62, 4, 14), q = fold.attributes.position; // end of the shawl thrown over one shoulder
    for (let i = 0; i < q.count; i++) { const x = q.getX(i), y = q.getY(i) + 0.31; q.setXYZ(i, -0.13 + x + 0.03 * (0.6 - y), y, 0.165 - 0.09 * y * y + 0.03 * (0.62 - y) - 0.7 * Math.max(0, y - 0.5) ** 1.6 + 0.008 * Math.sin(x * 90)); }
    fold.computeVertexNormals(); put('silk', fold, turban); put('silk', box(0.15, 0.03, 0.012).translate(-0.112, 0.04, 0.186), '#f0c25a');
    blob(0.055, 0.09, 0.055, 0.67, -0.05, '#8a5638', 10); blob(0.092, 0.115, 0.1, 0.785, -0.065, '#8a5638', 14); for (const e of [-1, 1]) put('silk', ball(0.02, 6, 5).scale(0.6, 1.3, 1).translate(e * 0.093, 0.775, -0.06), '#8a5638');
    blob(0.104, 0.05, 0.112, 0.775, -0.045, '#1d1418', 12); // hair at the nape
    for (const [r, y, t, tilt] of [[0.086, 0.835, 0.04, 0.2], [0.098, 0.868, 0.044, -0.22], [0.088, 0.905, 0.044, 0.16], [0.052, 0.935, 0.044, -0.1]]) put('silk', new THREE.TorusGeometry(r, t, 7, 20).rotateX(Math.PI / 2 + tilt).rotateZ(tilt).translate(0, y, -0.06), turban);
    k.add('contact', this.patch(0.95, 0.85), { at: [x, 0.029, z] });
  }

  // ---- beyond the arches ---------------------------------------------------------------------------------

  courtyard(k, bays, x0, x1, mid, span) {
    const far = span + 26, y0 = YARD_Y, z = YARD_Z, long = bays.length > 10;
    // Where to put a thing at depth zz so that it shows d metres right of the middle of the arch at bx.
    const seen = (bx, d, zz) => { const reach = (11 - zz) / (11 - WALL_Z); return long ? bx - EYE + (d + EYE) * reach : (bx + d + EYE) * reach - EYE; };
    const open = bays.map((t, i) => (t === 'open' || this.airy[i] ? x0 + i * BAY : null)).filter((v) => v !== null);
    this.window = this.moonAt ?? [...open].sort((a, b) => Math.abs(a) - Math.abs(b))[0] ?? 0;
    k.add('stone', box(far, 0.1, 12.4), { at: [mid, y0 - 0.05, -9.2], color: '#2b2c48' });
    k.add('sky', new THREE.PlaneGeometry(90, 14), { at: [mid, 2.4, -24] });
    k.add('moon', new THREE.PlaneGeometry(5.2, 5.2));
    let seed = 7; const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 520; i++) { const r = 0.012 + rand() ** 3 * 0.035, c = 0.35 + rand() * 0.65; k.add('bright', new THREE.CircleGeometry(r, 5), { at: [mid + (rand() - 0.5) * 84, -0.4 + rand() * 6, -23.8], color: new THREE.Color(c * 0.85, c * 0.92, c) }); }

    // Far wing: an arcade below, a terrace with domed kiosks above. Drawn small, so that it looks far away.
    const M = 1.9, n = Math.ceil(far / M), left = seen(this.window, 0.42, z) - (4 * Math.round(n / 8) + 2.5) * M;
    const wall = () => once('far-bay', () => extrude([[-M / 2, 0], ...cusped(0.62, 0.62, 1.22, { foils: 7, inset: 0.07, seg: 4 }), [M / 2, 0], [M / 2, 1.62], [-M / 2, 1.62]], 0.25));
    k.add('plain', box(far, 1.6, 0.1), { at: [mid, y0 + 0.8, z - 0.9], color: '#4c4a74' });
    k.add('plain', slab(far, 0.07, 0.5), { at: [mid, y0 + 1.6, z + 0.12], color: '#a7a2c4' });
    k.add('plain', slab(far, 0.05, 0.2), { at: [mid, y0 + 1.92, z], color: '#a7a2c4' });
    for (let i = 0; i < n; i++) {
      const x = left + (i + 0.5) * M;
      k.add('plain', wall(), { at: [x, y0, z - 0.25], color: NIGHT });
      k.add('plain', once('far-frame', () => band(ogee(0.62, 0.62, 1.22, 0.11, 24), ogee(0.62, 0.62, 1.22, 0.04, 24), 0.05, 0.01, 0.62)), { at: [x, y0, z], color: '#b9b2cf' });
      k.add('plain', turned([[0.09, 0], [0.09, 0.1], [0.055, 0.16], [0.05, 1.1], [0.1, 1.25], [0.1, 1.56]], 8), { at: [x - M / 2, y0, z + 0.08], color: '#aaa3c2' });
      for (let j = 0; j < 7; j++) k.add('plain', box(0.045, 0.24, 0.06), { at: [x + (j - 3) * M / 7, y0 + 1.76, z], color: NIGHT });
      if (i % 3 === 1) { // lamp in the arcade
        k.add('bright', new THREE.PlaneGeometry(1.1, 1.15), { at: [x, y0 + 0.6, z - 0.8], color: i % 2 ? '#7a3f22' : '#5f3526' });
        k.add('bright', ball(0.05, 8, 6).scale(1, 1.4, 1), { at: [x, y0 + 0.92, z - 0.5], color: '#ffe0a0' });
        this.glows.push({ at: [x, y0 + 0.9, z - 0.2], size: 1.7, color: '#ff9a45', power: 0.6 });
      }
      if (i % 4 === 2) this.kiosk(k, x, y0 + 1.63, z - 0.3, i % 8 === 2 ? 1.15 : 0.9);
      else if (i % 4 === 0) this.jharokha(k, x, y0 + 1.63, z);
    }

    open.forEach((bx, i) => {
      const f = i % 2 ? -1 : 1, at = (d, zz) => seen(bx, d * f, zz);
      this.stairs(k, at(0.1, z), y0, z + 0.2);
      this.tulsi(k, at(-0.3, -7.6), y0, -7.6);
      this.palm(k, at(1.08, -10.4), y0, -10.4, 3.0, i * 2);
      this.palm(k, at(-1.35, -12.6), y0, -12.6, 3.2, i + 5);
      this.bush(k, at(0.62, -6.4), y0, -6.4, 0.55, i); this.bush(k, at(-0.95, -6.9), y0, -6.9, 0.7, i + 3);
    });
    bays.forEach((t, i) => { if (t === 'jaali' && !this.airy[i]) this.palm(k, seen(x0 + i * BAY, 0.3, -11.5), y0, -11.5, 3.0, i + 11); });
  }

  kiosk(k, x, y, z, s) {
    const S = (pts) => pts.map(([r, h]) => [r * s, h * s]);
    k.add('plain', turned(S([[0.46, 0], [0.46, 0.08], [0, 0.08]]), 8), { at: [x, y, z], color: '#a7a2c4' });
    for (let i = 0; i < 8; i++) { const t = (i + 0.5) * Math.PI / 4; k.add('plain', new THREE.CylinderGeometry(0.03 * s, 0.035 * s, 0.5 * s, 6), { at: [x + Math.sin(t) * 0.38 * s, y + 0.32 * s, z + Math.cos(t) * 0.38 * s], color: '#b9b2cf' }); }
    k.add('plain', turned(S([[0.3, 0.54], [0.58, 0.52], [0.56, 0.56], [0.4, 0.62], [0.4, 0.68], [0.43, 0.78], [0.4, 0.9], [0.28, 1.03], [0.1, 1.12], [0.03, 1.17], [0.05, 1.21], [0.015, 1.27], [0, 1.4]]), 20), { at: [x, y, z], color: '#a09ac2' });
    k.add('bright', ball(0.045 * s, 6, 5), { at: [x, y + 0.38 * s, z], color: '#ffc878' });
    this.glows.push({ at: [x, y + 0.36 * s, z + 0.5], size: 0.9 * s, color: '#ff9a45', power: 0.5 });
  }

  /** Projecting balcony with a curved roof. */
  jharokha(k, x, y, z) {
    k.add('plain', once('jh-roof', () => { const p = []; for (let i = 0; i <= 14; i++) { const t = i / 7 - 1; p.push([t * 0.62, 0.78 - 0.24 * t * t - 0.02]); } for (let i = 14; i >= 0; i--) { const t = i / 7 - 1; p.push([t * 0.6, 0.7 - 0.24 * t * t - 0.02]); } return extrude(p.reverse(), 0.62); }), { at: [x, y, z - 0.2], color: '#b9b2cf' });
    k.add('plain', slab(1.05, 0.26, 0.5), { at: [x, y + 0.05, z + 0.16], color: '#b9b2cf' });
    k.add('plain', turned([[0, -0.3], [0.05, -0.28], [0.1, -0.2], [0.3, -0.08], [0.4, 0]], 12), { at: [x, y - 0.08, z + 0.14], color: NIGHT });
    for (const d of [-0.44, -0.15, 0.15, 0.44]) k.add('plain', new THREE.CylinderGeometry(0.024, 0.03, 0.42, 6), { at: [x + d, y + 0.36, z + 0.34], color: '#c9c3da' });
    k.add('bright', new THREE.PlaneGeometry(0.8, 0.44), { at: [x, y + 0.34, z + 0.02], color: '#a5562a' });
    this.glows.push({ at: [x, y + 0.34, z + 0.45], size: 1.3, color: '#ff9a45', power: 0.6 });
  }

  stairs(k, x, y, z) { for (let i = 0; i < 5; i++) k.add('plain', slab(2.1 - i * 0.18, 0.09, 1.5 - i * 0.28), { at: [x, y + 0.045 + i * 0.09, z + 0.55 - i * 0.14], color: i % 2 ? '#a7a2c4' : '#b9b2cf' }); }

  tulsi(k, x, y, z) {
    const c = '#cbbfd0';
    k.add('stone', slab(1.5, 0.9, 1.5), { at: [x, y + 0.45, z], color: NIGHT }); k.add('plain', slab(1.25, 0.35, 1.25), { at: [x, y + 1.05, z], color: '#a7a2c4' }); y += 1.2;
    k.add('plain', slab(1.05, 0.12, 1.05), { at: [x, y + 0.06, z], color: NIGHT }); k.add('plain', slab(0.8, 0.12, 0.8), { at: [x, y + 0.18, z], color: c });
    k.add('carved', slab(0.52, 0.56, 0.52), { at: [x, y + 0.52, z], color: '#d8bcc0' }); k.add('plain', slab(0.68, 0.08, 0.68), { at: [x, y + 0.83, z], color: c });
    for (const [a, b] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) k.add('plain', turned([[0.05, 0], [0.055, 0.08], [0.03, 0.13], [0, 0.2]], 8), { at: [x + a * 0.28, y + 0.87, z + b * 0.28], color: c });
    this.bush(k, x, y + 0.85, z, 0.62, 2);
    this.diya(k, x + 0.02, y + 0.245, z + 0.33);
    this.glows.push({ at: [x, y + 0.42, z + 0.4], size: 1.1, color: '#ff9a45', power: 0.5 });
  }

  /** Crossed cards of leaves. */
  bush(k, x, y, z, h, seed) {
    for (let i = 0; i < 6; i++) {
      const g = new THREE.PlaneGeometry(h * 1.5, h * 0.8, 2, 1), u = g.attributes.uv, t = seed * 1.3 + i * 1.05;
      for (let j = 0; j < u.count; j++) u.setXY(j, u.getX(j), u.getY(j) * 0.46 + 0.02);
      k.add('leaf', g.rotateX(-0.35 + (i % 3) * 0.3), { at: [x + Math.sin(t) * h * 0.14, y + h * (0.32 + (i % 3) * 0.2), z + Math.cos(t) * h * 0.14], ry: Math.sin(t) * 0.9, color: i % 2 ? '#8fb0a8' : '#b9d4c4' });
    }
  }

  palm(k, x, y, z, h, seed) {
    const lean = Math.sin(seed * 2.4) * 0.35, trunk = new THREE.CylinderGeometry(0.055, 0.1, h, 8, 12), p = trunk.attributes.position;
    for (let i = 0; i < p.count; i++) { const t = p.getY(i) / h + 0.5, r = 1 + 0.12 * (Math.round(t * 12) % 2); p.setXYZ(i, p.getX(i) * r + lean * t * t, p.getY(i), p.getZ(i) * r); }
    trunk.computeVertexNormals(); k.add('plain', trunk, { at: [x, y + h / 2, z], color: '#5d566f' });
    for (let i = 0; i < 13; i++) {
      const L = 1.15 + 0.25 * Math.sin(i * 3.1), g = new THREE.PlaneGeometry(L, 0.42, 7, 2), q = g.attributes.position, u = g.attributes.uv, up = 0.95 - (i % 3) * 0.4;
      for (let j = 0; j < q.count; j++) { const t = q.getX(j) / L + 0.5, v = q.getY(j); u.setXY(j, u.getX(j), 0.5 + u.getY(j) * 0.5); q.setXYZ(j, t * L * (0.95 - 0.18 * t), up * t - 0.8 * t * t - Math.abs(v) * 0.35, v); }
      g.computeVertexNormals();
      k.add('leaf', g, { at: [x + lean, y + h, z], ry: i * 2.4 + seed, color: i % 2 ? '#86a5a6' : '#a9c6bf' });
    }
  }

  /** The moon keeps its place in the sky while the camera moves, and starts inside an open arch. */
  hang(moon) {
    const open = this.window;
    moon.frustumCulled = false; moon.matrixAutoUpdate = false;
    moon.onBeforeRender = (r, s, camera) => {
      const c = camera.position, reach = (c.z + 23.4) / (c.z - WALL_Z);
      moon.matrixWorld.makeTranslation(c.x + (open - 0.3 + EYE) * reach, c.y + (2.42 - c.y) * reach, -23.4);
    };
  }

  /** Opens the door: 0 shut, 1 open. */
  /** i: which door, where there are two. */
  open(u, i = this.main) { this.turned[i] = u; for (const { leaf, sx, i: n } of this.leaves) if (n === i) leaf.rotation.y = -sx * 1.35 * u; }

  dispose() {
    this.root.traverse((o) => o.isMesh && o.geometry.dispose());
    this.own.forEach((g) => g.dispose());
  }
}
