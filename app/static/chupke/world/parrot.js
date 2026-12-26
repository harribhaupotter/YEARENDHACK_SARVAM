// Mithu, a rose-ringed parakeet. He is modelled here and only knows how to move: world.js says where and why.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const TAU = Math.PI * 2, { Vector3, Matrix4, Color } = THREE;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const pulse = (x, k) => (x < 0 ? 0 : Math.min(1, x * 20) * Math.exp(-Math.max(0, x - 0.05) * k));

const GREEN = '#46c22e', LIME = '#a8e04a', LEAF = '#2ea534', DEEP = '#14783a', TEAL = '#1b9fb0', BLUE = '#2f7fe0', RED = '#e8261f', ROSE = '#ff4f86', INK = '#141019', GOLD = '#ffc54a';

// ---- shapes ------------------------------------------------------------------------------------------

/** Tint a geometry. tag: 0 smooth, 1 plumage, 2 eye, 3 gold, 4 sparkle. */
function paint(geo, color, tag = 0) {
  const g = geo.index ? geo.toNonIndexed() : geo, n = g.attributes.position.count, c = new Color(), a = new Float32Array(n * 3), P = g.attributes.position;
  for (let i = 0; i < n; i++) (typeof color === 'function' ? color(c, P.getX(i), P.getY(i), P.getZ(i)) : c.set(color)).toArray(a, i * 3);
  g.setAttribute('color', new THREE.BufferAttribute(a, 3)); g.setAttribute('tag', new THREE.BufferAttribute(new Float32Array(n).fill(tag), 1)); g.deleteAttribute('uv');
  return g;
}
/** Tube through stations [y, z, half width, half height] in the plane of symmetry. */
function tube(st, seg) {
  const pos = [], idx = [], m = st.length;
  st.forEach(([y, z, rx, ry], i) => {
    const p = st[Math.max(0, i - 1)], q = st[Math.min(m - 1, i + 1)], l = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1, ny = (q[1] - p[1]) / l, nz = -(q[0] - p[0]) / l;
    for (let k = 0; k < seg; k++) { const a = (k / seg) * TAU, c = Math.cos(a), s = Math.sin(a); pos.push(c * rx, y + s * ry * ny, z + s * ry * nz); }
  });
  for (let i = 1; i < m; i++) for (let k = 0; k < seg; k++) { const a = (i - 1) * seg + k, b = (i - 1) * seg + ((k + 1) % seg); idx.push(a, b, a + seg, b, b + seg, a + seg); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}
/** Smooth curve through a few stations. */
const spline = (pts, n) => Array.from({ length: n + 1 }, (_, j) => {
  const t = (j / n) * (pts.length - 1), i = Math.min(pts.length - 2, Math.floor(t)), f = t - i, at = (k) => pts[clamp(k, 0, pts.length - 1)];
  return at(i).map((_, c) => { const [a, b, d, e] = [at(i - 1)[c], at(i)[c], at(i + 1)[c], at(i + 2)[c]]; return 0.5 * (2 * b + (d - a) * f + (2 * a - 5 * b + 4 * d - e) * f * f + (3 * b - a - 3 * d + e) * f ** 3); });
});
const ball = (r, a = 14, b = 10) => new THREE.SphereGeometry(r, a, b);

const EYE = [0.047, 0.013, 0.027], EYE_R = 0.0205;
let shapes;
function build() {
  if (shapes) return shapes;
  const c1 = new Color(GREEN), c2 = new Color(LIME), c3 = new Color(LEAF), c4 = new Color('#63c9a8');
  // Body along +z, belly down.
  const trunk = paint(tube(spline([[0.006, -0.185, 0.004, 0.004], [0.002, -0.15, 0.026, 0.02], [-0.01, -0.1, 0.058, 0.052], [-0.02, -0.035, 0.083, 0.08], [-0.015, 0.035, 0.081, 0.078], [-0.003, 0.085, 0.06, 0.057], [0.004, 0.12, 0.046, 0.045], [0.004, 0.15, 0.036, 0.036]], 26), 22),
    (c, x, y, z) => c.copy(c1).lerp(c2, smooth(0.01, -0.07, y) * 0.95).lerp(c3, smooth(0.02, 0.06, y) * 0.6 + smooth(-0.1, -0.17, z) * 0.4), 1);
  const collar = (z, w, r, color) => paint(tube([[0.003, z - w, r - 0.006, r - 0.006], [0.003, z - w * 0.6, r, r], [0.004, z + w * 0.6, r, r], [0.004, z + w, r - 0.006, r - 0.006]], 24), color);
  const body = mergeGeometries([trunk, collar(0.092, 0.0085, 0.0605, ROSE), collar(0.107, 0.0085, 0.0575, INK)]);
  // Head, looking along +z.
  const skull = paint(tube(spline([[-0.002, -0.054, 0.008, 0.008], [0, -0.045, 0.034, 0.034], [0.003, -0.015, 0.0535, 0.053], [0.004, 0.015, 0.054, 0.0535], [0, 0.04, 0.041, 0.042], [-0.004, 0.056, 0.02, 0.022], [-0.005, 0.06, 0.002, 0.002]], 18), 22),
    (c, x, y, z) => c.copy(c1).lerp(c2, 0.25 + 0.35 * smooth(0.0, -0.04, y)).lerp(c4, smooth(0.0, -0.05, z) * smooth(-0.02, 0.04, y) * 0.75), 1);
  const bib = paint(tube(spline([[-0.03, 0.055, 0.004, 0.003], [-0.041, 0.042, 0.02, 0.008], [-0.047, 0.02, 0.024, 0.008], [-0.046, -0.005, 0.014, 0.006], [-0.042, -0.02, 0.002, 0.002]], 10), 12), INK);
  const hook = paint(tube(spline([[0.004, 0.046, 0.021, 0.026], [0.007, 0.062, 0.0205, 0.0235], [0.001, 0.08, 0.0165, 0.018], [-0.013, 0.092, 0.011, 0.012], [-0.03, 0.094, 0.0055, 0.006], [-0.042, 0.0895, 0.0008, 0.0008]], 16), 14), (c, x, y, z) => c.set(RED).lerp(new Color('#ff8a5c'), smooth(0.012, 0.026, y) * 0.55).lerp(new Color('#7e0f12'), smooth(-0.028, -0.044, y) * 0.5));
  const cere = paint(tube([[0.016, 0.05, 0.02, 0.0125], [0.0175, 0.058, 0.019, 0.0125], [0.0165, 0.063, 0.014, 0.009]], 12), '#f3b9a4');
  const eyes = [];
  for (const s of [-1, 1]) {
    const put = (g, out, dy = 0, dz = 0) => g.rotateY(s * 1.12).translate(s * EYE[0] + s * out * 0.9, EYE[1] + dy, EYE[2] + out * 0.43 + dz);
    eyes.push(paint(put(ball(EYE_R * 1.22, 16, 10).scale(1, 1, 0.42), -0.0042), '#ff9d7a'), paint(put(ball(EYE_R, 16, 12).scale(1, 1, 0.55), -0.001), '#fff6dc', 2),
      paint(put(ball(EYE_R * 0.66, 14, 8).scale(1, 1, 0.4), 0.0068), INK, 2), paint(put(ball(EYE_R * 0.2, 8, 6), 0.0135, 0.007, 0.004), '#ffffff', 4));
  }
  const head = mergeGeometries([skull, bib, hook, cere, ...eyes]);
  const jaw = mergeGeometries([ // hinge at the origin
    paint(tube(spline([[-0.002, -0.002, 0.016, 0.009], [-0.008, 0.014, 0.0155, 0.0095], [-0.009, 0.028, 0.012, 0.007], [-0.003, 0.038, 0.004, 0.003]], 8), 12), '#8f1518'),
    paint(ball(1, 10, 6).scale(0.008, 0.004, 0.016).translate(0, 0.0045, 0.014), '#ff9aa8')]);
  const lids = mergeGeometries([-1, 1].map((s) => paint(ball(EYE_R * 1.3, 14, 10).scale(1, 1, 0.66).rotateY(s * 1.12).translate(s * (EYE[0] + 0.0008), -EYE_R * 1.25, 0.0006), (c, x, y) => c.set('#7fd05a').lerp(new Color(INK), smooth(-0.043, -0.05, y))))); // scaled from the brow down
  // Feet: grip at the origin.
  const toes = (s) => { const x = s * 0.026, bits = [paint(tube([[0.062, -0.004, 0.017, 0.018], [0.04, -0.001, 0.0095, 0.0095], [0.008, 0, 0.0065, 0.0065]], 8), (c, a, y) => c.set('#d99a94').lerp(c1, smooth(0.035, 0.055, y)))];
    for (const [dx, z] of [[-0.008, 0.034], [0.009, 0.033], [-0.006, -0.028], [0.007, -0.026]]) bits.push(paint(tube([[0.008, 0, 0.005, 0.005], [0.009, z * 0.45, 0.0055, 0.0055], [0.004, z * 0.85, 0.0045, 0.0045], [-0.006, z, 0.001, 0.001]], 6).translate(dx, 0, 0), '#d99a94'));
    return bits.map((b) => b.translate(x, 0, 0)); };
  const feet = mergeGeometries([...toes(-1), ...toes(1), ...[-1, 1].map((s) => paint(new THREE.TorusGeometry(0.0145, 0.0055, 7, 16).rotateX(Math.PI / 2).translate(s * 0.026, 0.03, -0.001), GOLD, 3))]);
  // One feather: length 1 along +y, width 1, slightly cupped, darker at the edges.
  const N = 7, pos = [], col = [], idx = [], W = (t) => 0.5 * Math.min(1, 0.42 + t * 1.9) * Math.sqrt(Math.max(0, 1 - Math.max(0, (t - 0.72) / 0.28) ** 2.2));
  for (let j = 0; j <= N; j++) { const t = j / N; for (let i = -1; i <= 1; i++) { pos.push(i * Math.max(W(t), 0.02), t, -Math.abs(i) * 0.05 - t * t * 0.04); const v = i ? 0.62 : 1.12; col.push(v, v, v); } }
  for (let j = 0; j < N; j++) for (let i = 0; i < 2; i++) { const a = j * 3 + i; idx.push(a, a + 1, a + 3, a + 1, a + 4, a + 3); }
  const feather = new THREE.BufferGeometry(); feather.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); feather.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); feather.setAttribute('tag', new THREE.Float32BufferAttribute(new Array(pos.length / 3).fill(0), 1)); feather.setIndex(idx); feather.computeVertexNormals();
  return shapes = { body, head, jaw, lids, feet, feather };
}

// Feathers of one wing, in the plane of the wing: u is outwards, v backwards. [open u, v, angle, folded u, v, angle, length, width, layer, hand?, colour]
// Angle 0 points outwards, 90 backwards.
const WRIST = 0.115, WING = [];
const row = (n, f) => { for (let i = 0; i < n; i++) WING.push(f(i / (n - 1))); };
row(7, (t) => [mix(0.012, WRIST, t), 0.012, mix(98, 80, t), mix(0.004, 0.03, t), mix(0.03, 0.045, t), mix(93, 90, t), mix(0.115, 0.14, t), 0.042, 1 + t, 0, LEAF]);
row(8, (t) => [mix(WRIST, WRIST + 0.075, t), mix(0.012, -0.006, t), mix(76, 14, t), mix(0.03, 0.052, t), mix(0.05, 0.02, t), mix(90, 86, t), mix(0.15, 0.225, Math.sin(t * 2.1)), 0.033, 2 + t, 1, t > 0.5 ? DEEP : '#1f8f3a']);
row(8, (t) => [mix(0.01, WRIST + 0.05, t), mix(0.0, -0.006, t), mix(96, 46, t), mix(0.0, 0.05, t), mix(0.018, 0.012, t), mix(95, 84, t), mix(0.075, 0.085, t), 0.042, 4 + t, t > 0.72 ? 1 : 0, '#3cb832']);
row(7, (t) => [mix(0.012, WRIST + 0.05, t), mix(-0.014, -0.016, t), mix(94, 38, t), mix(0.004, 0.044, t), mix(-0.004, -0.008, t), mix(94, 82, t), 0.052, 0.04, 6 + t, t > 0.72 ? 1 : 0, '#7bd93c']);
const TAIL = [[0, 0.4, 0.034, TEAL], [0.32, 0.36, 0.03, BLUE], [-0.32, 0.36, 0.03, BLUE], [0.6, 0.27, 0.03, '#27a06a'], [-0.6, 0.27, 0.03, '#27a06a'], [0.85, 0.2, 0.03, LEAF], [-0.85, 0.2, 0.03, LEAF], [1, 0.14, 0.032, GREEN], [-1, 0.14, 0.032, GREEN]];
const COUNT = WING.length * 2 + TAIL.length;

// ---- poses -------------------------------------------------------------------------------------------
// tilt: how upright. head: nod, turn, roll (turn > 0 is away from the camera). far / near: wings as [open, raise, sweep forward, twist].
const SHUT = [0, -1.28, 0, 0], CUP = [0.62, -0.5, 1.5, -0.9];
const BASE = { tilt: 1.02, rise: 0, fwd: 0, neck: 0, head: [0, -0.22, 0], puff: 1, far: SHUT, near: SHUT, lid: 0.06, jaw: 0, talk: 0, tail: [0, 0.16] };
const POSES = {
  idle: { act(t, o) { const c = t % 11, preen = smooth(6.4, 7, c) * (1 - smooth(8.8, 9.3, c)), look = Math.sin(Math.floor(t * 0.75) * 12.9) * 0.6; o.head[1] += look * (1 - preen) + preen * 1.7; o.head[0] += preen * (0.75 + 0.1 * Math.sin(t * 17)); o.head[2] += Math.sin(Math.floor(t * 0.6) * 7.7) * 0.32 * (1 - preen); o.lid += preen * 0.5; o.near = [0.12 * preen, -1.28 + 0.4 * preen, 0, 0]; o.tail[0] += pulse(c - 9.5, 4) * 0.35 * Math.sin(t * 40); } },
  listen: { tilt: 0.72, fwd: 0.02, neck: 0.018, head: [-0.05, 0, 0.55], lid: 0, act(t, o) { o.head[2] = 0.5 * (Math.sin(t * 0.9) > -0.3 ? 1 : -0.6); o.head[0] += 0.06 * Math.sin(t * 2.1); o.rise += pulse(t % 2.9, 7) * 0.008; } },
  rehearse: { tilt: 1.12, puff: 1.2, head: [0.12, -0.3, 0.1], lid: 0.72, act(t, o) { o.jaw += 0.22 * Math.max(0, Math.sin(t * 11) * Math.sin(t * 2.3 + 1)); o.head[0] += 0.08 * Math.sin(t * 4.6); o.head[1] += 0.3 * Math.sin(t * 1.3); o.puff += 0.03 * Math.sin(t * 5); } },
  normal: { talk: 0.62, act(t, o) { o.head[0] += 0.08 * Math.sin(t * 6); o.head[2] += 0.16 * Math.sin(t * 2.6); o.rise += 0.004 * Math.sin(t * 6); } },
  whisper: { tilt: 0.62, rise: -0.012, neck: -0.008, head: [0.02, -0.34, 0.2], puff: 0.93, far: CUP, lid: 0.32, talk: 0.24, tail: [0.1, 0.1], act(t, o) { o.head[1] += Math.sin(Math.floor(t * 0.8) * 5.1) * 0.12; } },
  shout: { tilt: 1.16, rise: 0.014, neck: 0.03, head: [-0.42, -0.1, 0], puff: 1.24, far: [0.95, 0.55, 0.15, 0], near: [0.95, 0.4, 0.15, 0], lid: 0, jaw: 0.55, talk: 0.45, tail: [0.1, 0.75], act(t, o) { const q = Math.sin(t * 34); o.far[1] += q * 0.09; o.near[1] += q * 0.09; o.head[1] += q * 0.03; } },
  laugh: { tilt: 1.12, head: [-0.38, -0.2, 0], puff: 1.08, far: [0.32, -0.75, 0.2, 0], near: [0.32, -0.8, 0.2, 0], lid: 0.7, jaw: 0.3, talk: 0.4, act(t, o) { const h = Math.abs(Math.sin(t * 9.5)); o.rise += h * 0.03; o.head[0] += h * 0.3; o.head[2] += 0.2 * Math.sin(t * 2.2); o.far[1] += h * 0.35; o.near[1] += h * 0.35; o.tail[0] += h * 0.2; } },
  cry: { tilt: 0.7, rise: -0.02, neck: -0.012, head: [0.5, -0.25, 0], puff: 0.92, far: [0.6, -0.42, 1.62, -1.0], near: [0.6, -0.5, 1.5, -1.0], lid: 0.85, jaw: 0.12, talk: 0.25, tail: [0.35, 0.05], act(t, o) { const sob = Math.max(0, Math.sin(t * 2.4)) ** 0.6, q = Math.sin(t * 19); o.rise += sob * (0.008 + 0.005 * q); o.head[0] += sob * 0.08 * q; o.puff += sob * 0.05; } },
  sigh: { tilt: 0.98, head: [0.1, -0.25, 0], lid: 0.55, jaw: 0.12, talk: 0.2, act(t, o) { const c = t % 3.2, up = smooth(0, 0.8, c) * (1 - smooth(0.9, 1.4, c)), down = smooth(0.95, 1.6, c) * (1 - smooth(2.6, 3.2, c)); o.puff += up * 0.2 - down * 0.14; o.rise += up * 0.018 - down * 0.028; o.tilt += up * 0.12 - down * 0.42; o.head[0] += -up * 0.4 + down * 0.42; o.far = o.near = [0.12 * down, -1.28 + 0.12 * down, -0.15 * down, 0]; } },
  cough: { tilt: 0.9, head: [0.12, -0.25, 0], lid: 0.25, far: [0.45, -0.75, 1.35, -0.9], jaw: 0.05, talk: 0.3, act(t, o) { const c = t % 1.5, j = pulse(c, 8) + pulse(c - 0.3, 8) + 1.15 * pulse(c - 0.6, 6); o.fwd += j * 0.028; o.tilt -= j * 0.4; o.head[0] += j * 0.35; o.jaw += j * 0.6; o.lid += j * 0.7; o.puff += j * 0.05; o.tail[0] += j * 0.45; } },
  proud: { tilt: 1.2, puff: 1.16, neck: 0.012, head: [-0.2, -0.3, 0], far: [0.85, 0.6, 0.1, 0], near: [0.85, 0.5, 0.1, 0], lid: 0.45, act(t, o) { const h = Math.abs(Math.sin(t * 8)); o.rise += h * 0.022; o.far[1] += h * 0.5; o.near[1] += h * 0.5; o.head[2] += 0.25 * Math.sin(t * 4); } },
  freeze: { tilt: 1.3, neck: 0.022, puff: 0.9, head: [-0.05, -0.95, 0], lid: 0, tail: [0, 0.05], act(t, o) { const c = t % 1.6; o.head[1] = c < 0.8 ? -1.15 : 0.35; } }, // only the eyes and a stiff neck give him away
  ashamed: { tilt: 0.75, rise: -0.012, neck: -0.012, puff: 0.92, head: [0.55, 0.2, 0.15], lid: 0.45, tail: [0.3, 0.05] },
  fright: { tilt: 1.1, puff: 1.1, neck: 0.02, head: [-0.25, 0, 0], lid: 0, jaw: 0.6, tail: [0.15, 0.6], act(t, o) { o.head[1] += Math.sin(t * 13) * 0.5; o.jaw += 0.25 * Math.sin(t * 21); } },
  haunt: { tilt: 0.66, neck: 0.015, head: [0.28, -0.35, 0], lid: 0.1, act(t, o) { o.head[1] += 0.25 * Math.sin(t * 0.9); o.head[2] += 0.2 * Math.sin(t * 0.6); } },
};
const flat = (p) => { const o = { ...BASE, ...p }; for (const k of ['head', 'far', 'near', 'tail']) o[k] = [...o[k]]; return o; };

const m1 = new Matrix4(), m2 = new Matrix4(), v1 = new Vector3(), v2 = new Vector3(), v3 = new Vector3(), H = new Matrix4();

export class Parrot {
  constructor(scene, size = 1) {
    const S = build();
    this.scene = scene; this.size = size; this.root = new THREE.Group(); this.root.scale.setScalar(size); scene.add(this.root);
    const U = this.uniforms = { dark: { value: 0 }, glint: { value: 0 } };
    this.mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.62, side: THREE.DoubleSide });
    this.mat.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, U);
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float tag; varying float vTag; varying vec3 vAt;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvTag=tag; vAt=position;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float dark; uniform float glint; varying float vTag; varying vec3 vAt; float is(float k){ return step(abs(vTag-k),.4); }')
        .replace('#include <color_fragment>', `#include <color_fragment>
          if(is(1.)>.5){ vec2 q=vec2(atan(vAt.x,vAt.y)/6.28318*22.,vAt.z*78.); float e=length(fwidth(vec2(vAt.z*78.))); q.x+=.5*mod(floor(q.y),2.); q=fract(q)-vec2(.5,.75); // small overlapping feathers
            diffuseColor.rgb*=1.-.13*smoothstep(.36,.62,length(q*vec2(1.,.9)))*(1.-smoothstep(.4,1.2,e)); }
          diffuseColor.rgb*=1.-dark*(1.-is(4.));`)
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor=mix(.62,.2,max(is(2.),is(3.)));').replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor=is(3.)*.45;')
        .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
          { float f=1.-saturate(dot(normalize(vViewPosition),normal)); totalEmissiveRadiance+=diffuseColor.rgb*(.17+.7*f*f*f)+is(4.)*vec3(.9)+is(2.)*glint*vec3(1.5,1.,.25)*step(.5,vColor.r)+dark*vec3(.05,.09,.2)*f*f*f; }`);
    };
    const mesh = (g, parent, cast) => { const m = new THREE.Mesh(g, this.mat); m.castShadow = cast; m.receiveShadow = true; m.frustumCulled = false; parent.add(m); return m; };
    this.trunk = new THREE.Group(); this.root.add(this.trunk);
    this.body = mesh(S.body, this.trunk, true); this.neck = new THREE.Group(); this.trunk.add(this.neck); this.head = mesh(S.head, this.neck, true);
    this.jaw = mesh(S.jaw, this.head, false); this.jaw.position.set(0, -0.0175, 0.045); this.lids = mesh(S.lids, this.head, false); this.lids.position.set(0, EYE[1] + EYE_R * 1.25, EYE[2]);
    this.feet = mesh(S.feet, this.root, false);
    this.plume = new THREE.InstancedMesh(S.feather, this.mat, COUNT); this.plume.castShadow = this.plume.receiveShadow = true; this.plume.frustumCulled = false; this.trunk.add(this.plume);
    const c = new Color(), tone = (i, s, k = 1) => this.plume.setColorAt(i, c.set(s).multiplyScalar(k));
    [0, 1].forEach((w) => WING.forEach((f, i) => tone(w * WING.length + i, f[10], 1 + 0.12 * Math.sin(i * 5.3)))); TAIL.forEach((f, i) => tone(WING.length * 2 + i, f[3]));
    // Loose feathers, for a fright.
    this.loose = new THREE.InstancedMesh(S.feather, this.mat, 14); this.loose.frustumCulled = false; this.loose.visible = false; scene.add(this.loose);
    this.drops = Array.from({ length: 14 }, (_, i) => { this.loose.setColorAt(i, c.set([GREEN, LIME, TEAL, LEAF][i % 4])); return { age: 99, p: new Vector3(), v: new Vector3(), k: 0 }; });
    this.pos = this.root.position; this.heading = 0; this.time = 3; this.since = 0; this.pose = 'idle'; this.level = 0; this.air = 0; this.wantAir = 0; this.vel = new Vector3(); this.last = new Vector3(); this.bank = 0; this.beat = 0; this.talkAt = 0; this.now = flat({}); this.snap = true; this.dark = 0; this.glint = 0;
  }

  /** Put him somewhere at once. */
  place(p, heading) { this.pos.copy(p); this.last.copy(p); this.vel.set(0, 0, 0); this.heading = this.root.rotation.y = heading; this.snap = true; this.bank = 0; }

  /** The tip of the beak, or a point above the crown. */
  mouth(out) { return this.head.localToWorld(out.set(0, -0.012, 0.11)); }
  crown(out) { return this.head.localToWorld(out.set(0, 0.06, 0)); }

  shed(n) {
    for (const d of this.drops) { if (n <= 0) break; if (d.age < 3) continue; n--; d.age = 0; d.k = Math.random() * 9; d.p.copy(this.pos).add(v1.set((Math.random() - 0.5) * 0.3, 0.1 + Math.random() * 0.15, (Math.random() - 0.5) * 0.2)); d.v.set((Math.random() - 0.5) * 1.6, 0.6 + Math.random(), (Math.random() - 0.3) * 0.9); }
  }

  update(dt, still) {
    this.time += dt; this.beat += dt;
    if (this.was !== this.pose) { this.was = this.pose; this.since = 0; } else this.since += dt;
    const t = still ? 0.4 : this.time, spec = POSES[this.pose] || POSES.idle, o = flat(spec), N = this.now, snap = this.snap;
    spec.act?.(still ? 0.35 : this.since, o);
    // Speed as seen from outside, so that any path looks flown.
    if (dt > 0) { v1.subVectors(this.pos, this.last).divideScalar(dt * this.size); this.vel.lerp(v1, snap ? 1 : 1 - Math.exp(-dt * 9)); } this.last.copy(this.pos);
    const turn = Math.atan2(Math.sin(this.heading - this.root.rotation.y), Math.cos(this.heading - this.root.rotation.y)), step = turn * (snap ? 1 : 1 - Math.exp(-dt * 8)); this.root.rotation.y += step;
    this.air += (this.wantAir - this.air) * (snap ? 1 : 1 - Math.exp(-dt * 13));
    const A = this.air, fast = clamp(Math.hypot(this.vel.x, this.vel.z) / 3.2), far = Math.sin(this.root.rotation.y) >= 0 ? 1 : -1; // which side is away from the camera
    this.bank += ((dt > 0 ? clamp(-step / dt * 0.16, -0.7, 0.7) : 0) - this.bank) * (1 - Math.exp(-dt * 6));

    const k = snap ? 1 : 1 - Math.exp(-dt * (spec.act ? 17 : 11));
    for (const n of ['tilt', 'rise', 'fwd', 'neck', 'puff', 'lid', 'jaw']) N[n] += (o[n] - N[n]) * k;
    for (const n of ['head', 'far', 'near', 'tail']) N[n].forEach((x, i) => { N[n][i] += (o[n][i] - x) * k; });

    // Wing beats: quick strokes when slow or climbing, glides when there is speed to spare.
    const glide = this.pose === 'sigh' ? 0.85 : clamp((fast - 0.35) * 1.4) * smooth(0.55, 0.75, (this.beat * 0.62) % 1) * (this.vel.y > 0.5 ? 0 : 1);
    const quiet = this.pose === 'whisper' ? 0.62 : this.pose === 'shout' || this.pose === 'fright' ? 1.15 : 1, w = this.beat * TAU * (this.pose === 'fright' ? 8 : this.pose === 'whisper' ? 6.5 : 5.2);
    const flap = (still ? 0.3 : Math.sin(w)) * (1 - glide) * 0.98 * quiet, whip = (still ? 0 : Math.sin(w - 1.1)) * (1 - glide) * 0.5 * quiet, reach = mix(1, 0.78 + 0.22 * Math.cos(w - 0.4), 1 - glide);
    const wing = (side) => { const P = side === far ? N.far : N.near, cover = side === far && (this.pose === 'whisper' || this.pose === 'cough') ? 0.55 : 0, a = A * (1 - cover);
      return [mix(P[0], reach, a), mix(P[1], 0.22 + flap, a), mix(P[2], -0.12 - 0.25 * fast * glide, a), mix(P[3], -0.12 * flap, a), whip * a + (1 - a) * 0.1 * P[0]]; };

    // Trunk
    const flown = mix(0.78, 0.16, fast) + (this.pose === 'shout' ? 0.35 : 0) - (this.pose === 'cry' ? 0.12 : 0) + clamp(this.vel.y * 0.12, -0.25, 0.35), bob = still ? 0 : -Math.sin(w - 0.5) * 0.016 * (1 - glide) * A;
    const tilt = mix(N.tilt, flown + (N.tilt - 1.02) * 0.35, A), breath = still ? 0 : 0.012 * Math.sin(t * 4.2), puff = N.puff + breath;
    this.trunk.rotation.set(-tilt, 0, this.bank * A, 'YXZ');
    this.trunk.position.set(0, 0.134 + N.rise + bob, N.fwd);
    this.body.scale.set(puff, puff, 1 + (puff - 1) * 0.3);
    this.neck.position.set(0, 0.004 + 0.012 * (1 - A), 0.146 + N.neck); // the head
    this.talkAt += dt;
    const voice = spec.talk ? this.level * spec.talk : 0, chew = still ? 0.7 : 0.45 + 0.55 * Math.abs(Math.sin(this.talkAt * 15) * Math.sin(this.talkAt * 6.1 + 1)), jaw = clamp(N.jaw + voice * 1.7 * chew, 0, 1);
    this.head.rotation.set(tilt * 0.94 + N.head[0] - jaw * 0.12, N.head[1] * far, -N.head[2] * far, 'XYZ');
    this.head.scale.setScalar(1.2 + (puff - 1) * 0.35);
    this.jaw.rotation.x = 0.08 + jaw * 0.95;
    const blink = !still && t % 3.3 < 0.12 ? 1 : 0; this.lids.scale.y = clamp(Math.max(N.lid, blink), 0.03, 1); this.lids.visible = this.lids.scale.y > 0.1;
    this.feet.rotation.x = A * 1.1; this.feet.position.set(0, A * 0.035, -A * 0.05);

    // Feathers
    let n = 0;
    for (const s of [-1, 1]) {
      const [open, raise, sweep, twist, tip] = wing(s), f = clamp(open), up = raise * s;
      // plane of the wing: u outwards, v backwards, n up
      m1.makeRotationZ(up).multiply(m2.makeRotationY(s * sweep * -1)).multiply(m2.makeRotationX(twist)); m1.setPosition(s * mix(0.06, 0.05, f) * mix(1, puff, 0.8), mix(0.03, 0.028, f), 0.052);
      const ct = Math.cos(tip * f), st = Math.sin(tip * f);
      for (const q of WING) {
        let u = mix(q[3], q[0], f), v = mix(q[4], q[1], f), a = mix(q[5], q[2], f) * (Math.PI / 180), y = q[8] * 0.0022, dx = Math.cos(a), dz = Math.sin(a), dy = 0;
        let ny = 1, nx = 0;
        if (q[9]) { const r = u - WRIST * f; u = WRIST * f + r * ct; y += r * st; dy = dx * st; dx *= ct; nx = -st; ny = ct; }
        if (f < 0.5) dx -= (0.5 - f) * 0.1; // hug the rump
        v2.set(dx * s, dy, -dz).normalize(); v3.set(nx * s, ny, 0); v1.crossVectors(v2, v3).normalize(); v3.crossVectors(v1, v2);
        const L = q[6] * mix(0.95, 1, f), W = q[7] * mix(0.9, 1.18, f);
        H.makeBasis(v1.multiplyScalar(W), v2.multiplyScalar(L), v3.multiplyScalar(0.12)); H.setPosition(u * s, y, -v);
        this.plume.setMatrixAt(n++, H.premultiply(m1));
      }
    }
    const spread = mix(N.tail[1], 0.32 + 0.3 * (1 - fast), A), dip = mix(N.tail[0], 0.1 - clamp(this.vel.y * 0.1, -0.2, 0.2) + bob * 4, A) + this.bank * 0.1;
    TAIL.forEach(([side, L, W], i) => {
      const a = side * spread, y = Math.sin(-dip) , z = -Math.cos(dip);
      v2.set(Math.sin(a), y, z * Math.cos(a)).normalize(); v3.set(Math.sin(a) * -0.3 + side * 0.25, 1, 0); v1.crossVectors(v2, v3).normalize(); v3.crossVectors(v1, v2);
      H.makeBasis(v1.multiplyScalar(W), v2.multiplyScalar(L), v3.multiplyScalar(0.3)); H.setPosition(side * 0.014, 0.012 - Math.abs(side) * 0.008 + i * 0.0004, -0.138); this.plume.setMatrixAt(n++, H);
    });
    this.plume.instanceMatrix.needsUpdate = true;

    let any = false;
    this.drops.forEach((d, i) => {
      d.age += dt; const live = d.age < 3; any ||= live;
      if (live) { d.v.y += (-0.42 - d.v.y) * Math.min(1, dt * 3.5); d.v.x *= 1 - Math.min(1, dt * 1.5); d.v.z *= 1 - Math.min(1, dt * 1.5); d.p.addScaledVector(d.v, dt); d.p.x += Math.sin(d.age * 4 + d.k) * dt * 0.35; d.p.y = Math.max(0.03, d.p.y); }
      const a = Math.sin(d.age * 4 + d.k) * 0.9, z = live ? 0.12 * Math.min(1, (3 - d.age) * 2) : 0; H.makeRotationFromEuler(new THREE.Euler(1.2 + a * 0.4, d.k + d.age, a)); H.scale(v1.set(z * 0.36, z, z)); H.setPosition(d.p); this.loose.setMatrixAt(i, H);
    });
    this.loose.visible = any; if (any) this.loose.instanceMatrix.needsUpdate = true;
    this.uniforms.dark.value += (this.dark - this.uniforms.dark.value) * k; this.uniforms.glint.value += (this.glint - this.uniforms.glint.value) * k;
    this.root.updateMatrixWorld(true); this.snap = false;
  }

  dispose() { this.scene.remove(this.root, this.loose); this.plume.dispose(); this.loose.dispose(); this.mat.dispose(); for (const g of Object.values(shapes || {})) g.dispose(); }
}
