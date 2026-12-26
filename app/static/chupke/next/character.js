// People for Chupke: skinned, clothed and animated in code. Drop-in for ../world/character.js.
// Models are baked from MakeHuman's CC0 base mesh; see models/LICENSES.txt.
// Everyone faces +z and stands on y = 0. In rest the arms hang straight down.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const { Vector3, Quaternion } = THREE;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const SIZE = 1.11, TAU = Math.PI * 2, UP = new Vector3(0, 1, 0);

// ---------------------------------------------------------------------------------------------- loading
async function load(name) {
  const url = new URL(`./models/${name}.bin`, import.meta.url);
  let res = await fetch(url).catch(() => null);
  if (!res?.ok) res = await fetch(url, { cache: 'reload' });
  if (!res.ok) throw new Error(`Could not load ${url.pathname} (${res.status})`);
  const buf = await res.arrayBuffer(), size = new DataView(buf).getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, size))), TYPES = { uint8: Uint8Array, int8: Int8Array, uint16: Uint16Array, int16: Int16Array };
  const part = (k) => { const [at, n, type] = head.parts[k]; return new TYPES[type](buf, 8 + size + at, n); };
  const n = head.verts, pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), col = new Uint16Array(n * 3), P = part('position'), U = part('uv'), C = part('color');
  for (let i = 0; i < n * 3; i++) {
    pos[i] = head.lo[i % 3] + (P[i] / 65535) * (head.hi[i % 3] - head.lo[i % 3]);
    const c = C[i] / 255; col[i] = 65535 * (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  }
  for (let i = 0; i < n * 2; i++) uv[i] = mix(head.uv[0], head.uv[1], U[i] / 65535);
  const src = { position: [pos, 3], normal: [part('normal'), 3, true], color: [col, 3, true], kind: [part('mat'), 1], cloth: [uv, 2], skinIndex: [part('skinIndex'), 4], skinWeight: [part('skinWeight'), 4, true] };
  // Only the face has morph targets, so it is a mesh of its own and the rest skips that work.
  const names = Object.keys(head.morphs), face = new Uint8Array(n), index = part('index'), split = [[], []], counts = [[0, 0, 0], [0, 0, 0]], [own, shared] = head.order;
  for (const m of names) for (const i of part('mi_' + m)) face[i] = 1;
  // Triangles come in three runs: everyday look only, both looks, guest look only.
  for (let i = 0; i < index.length; i += 3) { const f = face[index[i]] | face[index[i + 1]] | face[index[i + 2]]; split[f].push(index[i], index[i + 1], index[i + 2]); counts[f][i < own ? 0 : i < own + shared ? 1 : 2] += 3; }
  const geos = split.map((list, isFace) => {
    const map = new Int32Array(n).fill(-1), from = [], g = new THREE.BufferGeometry();
    const idx = list.map((i) => (map[i] < 0 ? (map[i] = from.push(i) - 1) : map[i]));
    for (const [k, [a, w, norm]] of Object.entries(src)) {
      const o = new a.constructor(from.length * w);
      from.forEach((i, j) => { for (let c = 0; c < w; c++) o[j * w + c] = a[i * w + c]; });
      g.setAttribute(k, new THREE.BufferAttribute(o, w, !!norm));
    }
    g.setIndex(idx);
    if (isFace) {
      g.morphTargetsRelative = true;
      g.morphAttributes.position = names.map((m) => {
        const o = new Float32Array(from.length * 3), d = part('md_' + m), r = head.morphs[m] / 32767;
        part('mi_' + m).forEach((i, j) => { if (map[i] >= 0) for (let c = 0; c < 3; c++) o[map[i] * 3 + c] = d[j * 3 + c] * r; });
        return new THREE.BufferAttribute(o, 3);
      });
    }
    const [a, b, c] = counts[isFace]; g.setDrawRange(0, a + b);
    if (!c) return [g, g];
    const guest = new THREE.BufferGeometry(); // same buffers, other run of triangles
    Object.assign(guest, { index: g.index, attributes: g.attributes, morphAttributes: g.morphAttributes, morphTargetsRelative: g.morphTargetsRelative }); guest.setDrawRange(a, b + c);
    return [g, guest];
  });
  const bones = head.bones.map(([bone, parent, offset, origin, inv]) => {
    const r = new THREE.Matrix4().set(inv[0], inv[1], inv[2], 0, inv[3], inv[4], inv[5], 0, inv[6], inv[7], inv[8], 0, 0, 0, 0, 1);
    return { bone, parent, offset: new Vector3(...offset), inverse: r.multiply(new THREE.Matrix4().makeTranslation(-origin[0], -origin[1], -origin[2])) };
  });
  return { ...head, geos, bones, names, users: 0 };
}

const KINDS = ['thief', 'partner', 'guard', 'noble'];
const loading = Promise.all(KINDS.map(load)).then((list) => Object.fromEntries(list.map((m) => [m.name, m])));

const MODELS = await loading; // importing this module waits for the models, so the constructor can stay synchronous
export const ready = loading.then(() => true);

// ---------------------------------------------------------------------------------------------- material
// `kind` per vertex: 0 skin, 1 cloth, 2 block print, 3 tie-dye dots, 4 metal, 5 hair, 6 eye, 7 leather, 8 eye sparkle.
const looks = new Map();
/** cloth and hair: colours that replace the painted ones, so that four models can be a whole village. */
function look(cloth, hair) {
  const key = `${cloth}|${hair}`; if (looks.has(key)) return looks.get(key);
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.8, side: THREE.DoubleSide });
  m.userData.dye = { uCloth: { value: new THREE.Color(cloth || '#fff') }, uHair: { value: new THREE.Color(hair || '#fff') }, uDye: { value: new THREE.Vector2(cloth ? 1 : 0, hair ? 1 : 0) } };
  m.onBeforeCompile = (s) => paint(s, m.userData.dye); m.customProgramCacheKey = () => 'person'; looks.set(key, m); return m;
}
const paint = (s, dye) => {
  Object.assign(s.uniforms, dye);
  s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float kind; attribute vec2 cloth; varying float vKind; varying vec2 vCloth;')
    .replace('#include <begin_vertex>', '#include <begin_vertex>\nvKind=kind; vCloth=cloth;');
  s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
    varying float vKind; varying vec2 vCloth; uniform vec3 uCloth, uHair; uniform vec2 uDye;
    float is(float k){ return step(abs(vKind-k),.4); }`)
    .replace('#include <color_fragment>', `#include <color_fragment>
    { float px=length(fwidth(vCloth)); vec2 q;
      float grey=dot(diffuseColor.rgb,vec3(.35,.5,.15));
      diffuseColor.rgb=mix(diffuseColor.rgb,uCloth*(.35+1.3*grey),uDye.x*.88*min(1.,is(1.)+is(2.)+is(3.)+is(9.)));
      diffuseColor.rgb=mix(diffuseColor.rgb,uHair*(.6+grey),uDye.y*is(5.));
      float weave=sin(vCloth.x*1500.)*sin(vCloth.y*1500.)*(1.-smoothstep(.0006,.002,px));
      diffuseColor.rgb*=1.+weave*.09*(is(1.)+is(2.)+is(3.)+is(9.));
      if(is(9.)>.5){ // brocade: gold leaves in a lattice
        q=vCloth/.052; q.x+=.5*mod(floor(q.y),2.); q=fract(q)-.5; float a=atan(q.x,q.y), r=length(q), e=px/.052+.02;
        float leaf=smoothstep(e,-e,r-.17-.10*cos(a*6.))*(1.-.55*smoothstep(e,-e,abs(r-.12)-.02)), net=smoothstep(e,-e,abs(abs(q.x)+abs(q.y)-.5)-.022);
        diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.86,.50,.10),max(leaf,net*.7)*.9*(1.-smoothstep(.6,1.6,e))); }
      if(is(2.)>.5){ q=vCloth/.042; q.x+=.5*mod(floor(q.y),2.); q=fract(q)-.5; float a=atan(q.x,q.y), r=length(q), e=px/.042+.02;
        float leaf=smoothstep(e,-e,r-.15-.07*cos(a*4.)), eye=smoothstep(e,-e,r-.055);
        diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.86,.50,.10),leaf*.85*(1.-smoothstep(.5,1.4,e))); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.42,.03,.09),eye*.9*(1.-smoothstep(.3,.9,e))); }
      if(is(3.)>.5){ q=vCloth/.017; q=mat2(.707,-.707,.707,.707)*q; vec2 c=floor(q); q=fract(q)-.5; float r=length(q), e=px/.017+.03, on=step(.35,fract(sin(dot(c,vec2(12.99,78.23)))*437.5));
        diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.95,.74,.42),on*smoothstep(e,-e,abs(r-.17)-.07)*.8*(1.-smoothstep(.4,1.2,e))); }
      diffuseColor.rgb*=1.+is(5.)*.16*sin(vCloth.x*90.); }`)
    .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
      roughnessFactor=.86-is(0.)*.30-is(4.)*.52-is(5.)*.36-is(6.)*.74-is(7.)*.32-is(9.)*.22;`)
    .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor=is(4.)*.42;')
    .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      { float f=1.-saturate(dot(normalize(vViewPosition),normal)); // a little light through skin and cloth edges, so nobody melts into the night
        totalEmissiveRadiance+=diffuseColor.rgb*(.08+.75*f*f*f)+is(0.)*vec3(.10,.022,.012)*f*f+is(8.)*vec3(.9); }`);
};
const skinMaterial = look();

// ---------------------------------------------------------------------------------------------- poses
// hip: height as a share of standing. bend: hips, spine, chest, neck, head as [x, y, z].
// foot: [out, forward, turn out]. hand: { in: space, at, f: where fingers point, t: where the thumb points, pole: where the elbow goes, curl }.
// Sides are written for the left hand (+x) and mirrored for the right.
const HANG = { in: 'chest', at: [0.27, -0.46, 0.05], f: [-0.05, -1, 0.12], t: [-0.25, 0.1, 1], pole: [0.5, 0, -1], curl: [0.35, 0.5, 0.2] };
const CREEP = { in: 'chest', at: [0.16, 0.13, 0.37], f: [-0.15, -0.15, 1], t: [-1, 0.2, 0.1], pole: [0.7, -1, -0.4], curl: [0.35, 0.7, 0.1] };
const POSES = {
  stand: { hip: 0.985, bend: [[0], [0.02], [0], [0.02], [0]], foot: [0.095, 0, 0.16], hands: HANG },
  crouch: { hip: 0.735, bend: [[0.28], [0.26], [0.16], [-0.3], [-0.26]], foot: [0.11, 0, 0.2], split: 0.13, hands: CREEP, face: { wide: 0.3, up: 0.25 } },
  speak: { hip: 0.725, bend: [[0.3, 0.1], [0.26, 0.05], [0.18, 0.08], [-0.28, 0.05], [-0.22, 0, 0.1]], foot: [0.11, 0, 0.2], split: 0.13, L: CREEP,
    R: { in: 'head', at: [0.112, -0.15, 0.095], f: [-0.28, 0.85, 0.5], t: [-0.35, 0.05, -1], pole: [0.7, -1, 0.1], curl: [0.12, 0.2, 0] }, face: { up: 0.5, purse: 0.55 }, talk: 0.28 },
  shout: { hip: 0.95, bend: [[-0.04], [-0.06], [-0.12], [-0.05], [-0.16]], foot: [0.14, 0, 0.25], split: 0.09,
    hands: { in: 'head', at: [0.128, -0.135, 0.085], f: [-0.2, 0.5, 0.85], t: [-0.15, 0.6, -0.8], pole: [1, -0.55, 0], curl: [0.22, 0.3, 0] }, face: { open: 0.75, down: 0.35, up: 0.2 }, talk: 0.3 },
  startled: { hip: 0.9, bend: [[-0.1], [-0.1], [-0.08], [0.02], [-0.06]], foot: [0.15, 0, 0.25], split: -0.1,
    hands: { in: 'chest', at: [0.33, 0.27, 0.2], f: [0.18, 1, 0.12], t: [-1, 0.1, 0.1], pole: [0.8, -1, 0], curl: [0.06, 0.08, -0.25] }, face: { wide: 1, up: 1, open: 0.5, sad: 0.5 }, shake: 1 },
  sit: { bend: [[-0.2], [0.2, 0, -0.03], [0.2, 0, -0.03], [0.32, 0.05, -0.06], [0.26, 0.05, -0.12]], foot: [0.13, 0.43, 0.22], split: 0.04,
    L: { in: 'hips', at: [0.10, 0.125, 0.27], f: [-0.35, -0.3, 1], t: [-1, 0.2, -0.3], pole: [1, -0.4, -0.5], curl: [0.35, 0.45, 0.1] }, staff: { at: [-0.25, 0, 0.36], to: [-0.255, 1.8, -0.02], grip: 0.80 }, face: { open: 0.12 } },
  stir: { bend: [[-0.1], [0.08], [0.08, 0.1], [0.08, 0.15], [0.02, 0.25, 0.05]], foot: [0.13, 0.42, 0.22], split: 0.04,
    L: { in: 'head', at: [0.075, -0.065, 0.13], f: [-0.75, 0.75, 0.05], t: [-0.4, -0.2, -0.8], pole: [1, -1, 0.2], curl: [0.5, 0.7, 0.1] }, staff: { at: [-0.25, 0, 0.38], to: [-0.255, 1.8, 0.08], grip: 0.84 }, face: { down: 0.5, sad: 0.2 } },
  alert: { hip: 0.95, bend: [[0.05], [0.05], [0.04], [0], [-0.03]], foot: [0.15, 0, 0.3], split: 0.12,
    L: { in: 'chest', at: [0.27, 0.13, 0.38], f: [-0.25, 0.15, 1], t: [-0.6, 1, 0], pole: [1, -1, -0.2], curl: [1.15, 1.3, 0.6] }, staff: { at: [-0.36, 0.30, 0.02], to: [-0.18, 1.98, 0.62], grip: 0.80 }, face: { wide: 0.7, down: 0.75 } },
  guard: { hip: 0.985, bend: [[0], [-0.02], [-0.03], [0.02], [0]], foot: [0.12, 0, 0.25], L: HANG, staff: { at: [-0.33, 0, 0.2], to: [-0.31, 1.8, 0.15], grip: 1.08 }, face: { down: 0.3 } },
  work: { hip: 0.86, bend: [[0.14], [0.14], [0.1], [0.02], [0.05]], foot: [0.11, 0, 0.2], split: 0.1,
    hands: { in: 'chest', at: [0.07, -0.02, 0.42], f: [-0.25, 0.1, 1], t: [-0.6, 1, 0], pole: [1, -1, -0.2], curl: [0.5, 0.7, 0.3] }, face: { down: 0.45 } },
  celebrate: { hip: 0.94, bend: [[-0.06], [-0.06], [-0.08], [-0.05], [-0.12]], foot: [0.13, 0, 0.25],
    hands: { in: 'chest', at: [0.25, 0.46, 0.14], f: [0.05, 1, 0.05], t: [-1, 0, 0.1], pole: [1, -0.4, 0.2], curl: [1.3, 1.4, 0.8] }, face: { smile: 1, up: 0.6, open: 0.35 }, hop: 1 },
};
POSES.caught = { ...POSES.startled, hip: 0.93, bend: [[0], [0.03], [0], [0.12], [0.1]], split: 0, face: { sad: 1, up: 0.4, wide: 0.2 }, shake: 0.4 };
// Acts add movement on top of a pose. t: seconds since the pose began (repeats for ever); o: what to add this frame.
// o.b: turns of hips, spine, chest, neck, head. o.hip: height. o.up: raised shoulders. o.L / o.R: hand shifts in the hand's own space. o.f: face.
const pulse = (x, k) => (x < 0 ? 0 : Math.min(1, x * 18) * Math.exp(-Math.max(0, x - 0.055) * k));
const BELLY = { in: 'spine', at: [0.12, 0.05, 0.25], f: [-1, -0.05, 0.12], t: [0, 1, 0.2], pole: [1, -0.5, -0.3], curl: [0.25, 0.3, 0] };
const LAP = { ...POSES.sit.L, at: [0.11, 0.12, 0.28] };
Object.assign(POSES, {
  // Fist to the mouth, three sharp jerks, a short rest.
  cough: { hip: 0.94, bend: [[0.08], [0.12], [0.1], [0.06], [0.1]], foot: [0.11, 0, 0.2], split: 0.06, L: BELLY,
    R: { in: 'head', at: [0.10, -0.135, 0.215], f: [-0.86, 0.5, -0.12], t: [0.1, 0.25, -1], pole: [0.8, -1, 0], curl: [1.35, 1.45, 0.7] }, face: { down: 0.6, blink: 0.3 },
    act(t, o) { const c = t % 1.75, j = pulse(c, 9) + pulse(c - 0.32, 9) + pulse(c - 0.62, 7) * 1.15; o.b[0][0] = j * 0.09; o.b[1][0] = j * 0.2; o.b[2][0] = j * 0.26; o.b[4][0] = j * 0.2; o.hip = -j * 0.035; o.up = j * 0.9; o.f.open = Math.min(0.7, j); o.f.blink = j; }, hold: 0.06 },
  // Upright, head back, shoulders bouncing, a hand on the belly.
  laugh: { hip: 0.975, bend: [[-0.06], [-0.12], [-0.12], [-0.1], [-0.3]], foot: [0.13, 0, 0.3], split: 0.04, R: BELLY,
    L: { in: 'chest', at: [0.36, -0.1, 0.24], f: [0.45, 0.2, 1], t: [0.7, 0.7, -0.2], pole: [0.8, -1, -0.4], curl: [0.15, 0.25, -0.1] }, face: { smile: 1, open: 0.6, up: 0.5, blink: 0.45 },
    act(t, o) { const h = Math.abs(Math.sin(t * 9.5)), s = 0.75 + 0.25 * Math.sin(t * 1.6); o.up = h * 1.1 * s; o.hip = h * 0.022 * s; o.b[2][0] = h * 0.13 * s; o.b[1][0] = h * 0.05; o.b[4][0] = -h * 0.09 + Math.sin(t * 1.6) * 0.1; o.b[1][2] = Math.sin(t * 1.9) * 0.05; o.L[1] = h * 0.045; o.f.open = h * 0.35; }, hold: 0.165 },
  // Face in both hands, shoulders shaking.
  cry: { hip: 0.955, bend: [[0.1], [0.2], [0.24], [0.26], [0.26]], foot: [0.09, 0, 0.1], split: 0.03,
    hands: { in: 'head', at: [0.058, -0.115, 0.185], f: [-0.14, 1, -0.06], t: [1, 0.1, 0.15], pole: [0.55, -1, 0.2], curl: [0.18, 0.25, 0] }, face: { sad: 1, open: 0.3, blink: 0.9 },
    act(t, o) { const sob = Math.max(0, Math.sin(t * 2.1)) ** 0.6, q = Math.sin(t * 17); o.up = 0.35 + sob * (0.45 + 0.4 * q); o.b[2][0] = sob * (0.05 + q * 0.05); o.b[1][1] = sob * q * 0.012; o.b[4][0] = -sob * 0.07 + q * sob * 0.025; o.hip = sob * q * 0.006; }, hold: 0.8 },
  // The chest fills and rises, then everything sinks.
  sigh: { hip: 0.975, bend: [[0], [0.03], [0.02], [0.03], [0.03]], foot: [0.1, 0, 0.18], hands: HANG, face: { sad: 0.7, up: 0.2 },
    act(t, o) { const c = t % 3.8, up = smooth(0, 1.15, c) * (1 - smooth(1.25, 1.75, c)), down = smooth(1.3, 1.95, c) * (1 - smooth(3.2, 3.8, c)); o.up = up * 1.35 - down * 0.55; o.hip = up * 0.022 - down * 0.055; o.b[1][0] = -up * 0.1 + down * 0.17; o.b[2][0] = -up * 0.17 + down * 0.26; o.b[3][0] = -up * 0.06 + down * 0.12; o.b[4][0] = -up * 0.16 + down * 0.24; o.f.blink = Math.max(smooth(0.7, 1.1, c) * (1 - smooth(1.9, 2.3, c)), down * 0.35); o.f.open = smooth(1.25, 1.4, c) * (1 - smooth(1.8, 2.3, c)) * 0.4; o.f.purse = o.f.open * 1.6; }, hold: 2.2 },
  // Easy party talk with one moving hand.
  chat: { hip: 0.98, bend: [[0], [-0.01], [-0.02], [0.02], [0]], foot: [0.11, 0, 0.3], split: 0.05, L: BELLY,
    R: { in: 'chest', at: [0.23, -0.03, 0.33], f: [0.15, 0.25, 1], t: [1, 0.35, 0], pole: [0.5, -1, -0.4], curl: [0.3, 0.35, 0] }, face: { smile: 0.6, up: 0.25 }, talk: 0.32,
    act(t, o) { const a = Math.sin(t * 2.7), b = Math.sin(t * 4.3 + 1); o.R = [0.05 * a, 0.05 * b, 0.04 * a]; o.b[4][0] = b * 0.05; o.b[4][1] = a * 0.09; o.b[4][2] = Math.sin(t * 1.7) * 0.06; o.b[0][2] = Math.sin(t * 0.8) * 0.02; o.b[2][1] = -a * 0.04; }, hold: 0.5 },
  // Namaste: palms together, a bow, then a respectful half-bow is held.
  bow: { hip: 0.985, bend: [[0.02], [0.03], [0.04], [0.04], [0.06]], foot: [0.075, 0, 0.12],
    hands: { in: 'chest', at: [0.024, 0.03, 0.235], f: [-0.06, 1, 0.22], t: [0, 0.22, -1], pole: [1, -0.75, -0.1], curl: [0.02, 0.03, 0.1] }, face: { smile: 0.6, blink: 0.25 },
    act(t, o) { const d = smooth(0.05, 0.65, t) * (1 - 0.62 * smooth(1.4, 2.1, t)); o.b[0][0] = d * 0.26; o.b[1][0] = d * 0.24; o.b[2][0] = d * 0.16; o.b[4][0] = d * 0.2; o.f.blink = smooth(0.2, 0.6, t) * (1 - smooth(1.4, 1.8, t)) * 0.7; }, hold: 0.9 },
  // Terrified: hunched, knees knocking, lamp and lathi rattling.
  shiver: { hip: 0.9, bend: [[-0.04], [0.1], [0.12], [0.04], [-0.12]], foot: [0.12, 0, -0.18], split: 0.02, lamp: true,
    L: { in: 'chest', at: [0.21, 0.1, 0.36], f: [-0.25, 0.15, 1], t: [-0.6, 1, 0], pole: [0.7, -1, -0.2], curl: [1.15, 1.3, 0.6] }, R: { in: 'chest', at: [-0.05, 0.08, 0.23], f: [-1, 0.45, 0.1], t: [0, 1, 0.3], pole: [0.8, -1, 0.1], curl: [0.4, 0.5, 0.1] },
    staff: { at: [-0.25, 0.03, 0.2], to: [-0.23, 1.8, 0.24], grip: 0.98 }, face: { wide: 1, sad: 1, up: 0.8, open: 0.32 },
    act(t, o) { const a = Math.sin(t * 31), b = Math.sin(t * 37 + 1), g = 0.75 + 0.25 * Math.sin(t * 2.3); o.up = 1 + a * 0.18; o.knee = -0.55 + a * 0.42 * g; o.b[1][1] = a * 0.03; o.b[2][2] = b * 0.02; o.b[4][1] = b * 0.05; o.b[4][2] = a * 0.03; o.hip = -Math.abs(a) * 0.01; o.L = [0.016 * a, 0.014 * b, 0]; o.R = [0.012 * b, 0.01 * a, 0]; o.staff = [0.02 * a, 0.026 * b, 0.03 * b]; o.f.open = 0.14 * a; }, hold: 0.05 },
  // Seated guests. free: a guard lets the lathi lean on the shoulder and uses both hands.
  laughSit: { bend: [[-0.16], [-0.08], [-0.06], [-0.08], [-0.26]], foot: [0.14, 0.42, 0.25], split: 0.03, free: true, L: LAP, R: { ...BELLY, at: [0.12, 0.06, 0.27] }, staff: POSES.sit.staff, face: { smile: 1, open: 0.6, up: 0.5, blink: 0.45 },
    act(t, o) { const h = Math.abs(Math.sin(t * 9)), w = Math.sin(t * 1.5), slap = Math.max(0, Math.sin(t * 6)) * (w > 0 ? 1 : 0); o.up = h * 1.1; o.b[2][0] = h * 0.12; o.b[1][0] = 0.2 * Math.max(0, -w); o.b[4][0] = -h * 0.08 + 0.14 * Math.max(0, -w); o.b[1][2] = Math.sin(t * 2) * 0.05; o.L[1] = slap * 0.16; o.hip = h * 0.008; o.f.open = h * 0.35; }, hold: 0.17 },
  clapSit: { bend: [[-0.06], [0.02], [0.02], [0], [-0.04]], foot: [0.13, 0.42, 0.22], split: 0.03, free: true, hands: { in: 'chest', at: [0.035, 0.05, 0.31], f: [-0.12, 0.62, 0.78], t: [0.05, 0.78, -0.62], pole: [1, -0.9, -0.1], curl: [0.05, 0.08, 0] }, staff: POSES.sit.staff, face: { smile: 1, up: 0.45, open: 0.25 },
    act(t, o) { const h = Math.abs(Math.sin(t * 8)); o.L[0] = h * 0.11; o.R[0] = h * 0.11; o.L[1] = h * 0.02; o.b[4][0] = h * 0.04; o.b[4][2] = Math.sin(t * 2) * 0.06; o.b[1][2] = Math.sin(t * 2) * 0.03; }, hold: 0.06 },
  // Leaning in with a hand behind the ear, brows down.
  listenSit: { bend: [[0.14], [0.17], [0.1, 0.12], [-0.12, 0.12], [-0.2, 0.22, 0.2]], foot: [0.13, 0.36, 0.25], split: 0.1, L: { ...LAP, at: [0.12, 0.13, 0.36] }, free: true,
    R: { in: 'head', at: [0.17, -0.06, 0.03], f: [-0.05, 1, 0.05], t: [-0.3, 0.1, -1], pole: [1, -0.8, 0.2], curl: [0.35, 0.4, 0] }, staff: POSES.sit.staff, face: { down: 1, blink: 0.28, purse: 0.4 }, look: [-0.35, 0],
    act(t, o) { const a = Math.sin(t * 1.1); o.b[1][0] = 0.05 * a; o.b[4][1] = 0.05 * Math.sin(t * 0.7); }, hold: 1.4 },
});
const FACE = ['blink', 'wide', 'up', 'down', 'sad', 'open', 'smile', 'purse'], BENT = ['hips', 'spine', 'chest', 'neck', 'head'];

// ---------------------------------------------------------------------------------------------- maths scratch
const a1 = new Vector3(), a2 = new Vector3(), a3 = new Vector3(), a4 = new Vector3(), a5 = new Vector3(), q1 = new Quaternion(), q2 = new Quaternion(), q3 = new Quaternion(), m1 = new THREE.Matrix4(), e1 = new THREE.Euler();
const V = new Vector3();
/** Turn whose local -y points along `down` and whose local z leans towards `z`. */
function frame(out, down, z) {
  const y = a4.copy(down).negate().normalize(), x = a5.crossVectors(y, z).normalize();
  return out.setFromRotationMatrix(m1.makeBasis(x, y, a3.crossVectors(x, y)));
}

export class Character {
  constructor(kind, scene) {
    const M = this.model = MODELS[kind];
    M.users++;
    this.kind = kind; this.scene = scene; this.group = new THREE.Group(); this.group.scale.setScalar(SIZE); this.bones = {}; this.g = {};
    const list = M.bones.map(({ bone, parent, offset }) => {
      const b = this.bones[bone] = new THREE.Bone(); b.name = bone; b.position.copy(offset); b.rest = offset;
      if (parent >= 0) this.bones[M.bones[parent].bone].add(b); else this.group.add(b);
      this.g[bone] = { p: new Vector3(), q: new Quaternion() }; // place in group space, refreshed while posing
      return b;
    });
    this.skeleton = new THREE.Skeleton(list, M.bones.map((b) => b.inverse));
    this.meshes = M.geos.map(([geo]) => {
      const m = new THREE.SkinnedMesh(geo, skinMaterial);
      m.castShadow = m.receiveShadow = true; m.frustumCulled = false;
      m.bind(this.skeleton, new THREE.Matrix4()); this.group.add(m); return m;
    });
    [this.mesh, this.face] = this.meshes;
    scene.add(this.group);
    const o = (n) => this.bones[n].rest;
    this.leg = [o('shinL').length(), o('footL').length()]; this.arm = [o('foreL').length(), o('handL').length()];
    this.ankle = M.bones[0].offset.y + o('thighL').y - this.leg[0] - this.leg[1]; // height of the ankle when the legs are straight
    this.ankle = Math.max(0.05, this.ankle); this.stand = this.leg[0] + this.leg[1] + this.ankle - o('thighL').y;
    this.pose = 'stand'; this.seat = null; this.heading = 0; this.time = Math.random() * 9; this.cycle = Math.random(); this.open = 1; this.speed = 0;
    this.low = kind === 'thief' || kind === 'partner'; this.stout = !this.low; this.nod = 0; this.lift = 0; this.last = null; this.snap = true; this.go = new Vector3(0, 0, 1);
    this.now = { hip: this.stand, foot: { L: [0.1, 0, 0.1], R: [0.1, 0, 0.1] }, walk: 0, run: 0, hem: [0, 0, 0, 0], bend: BENT.map(() => [0, 0, 0]), face: FACE.map(() => 0), look: [0, 0], act: null,
      hand: Object.fromEntries(['L', 'R'].map((s) => [s, { p: new Vector3(), q: new Quaternion(), pole: new Vector3(0, 0, -1), curl: [0, 0, 0] }])), staff: [new Vector3(), new Vector3(0, 1, 0)] };
    this.gaze = { x: 0, y: 0, next: 0 };
    this.cloth = M.chains.map((c) => ({ ...c, tips: c.bones.map((_, i) => ({ rest: i + 1 < c.bones.length ? o(c.bones[i + 1]) : new Vector3(...c.end), at: new Vector3(), was: new Vector3() })) }));
    if (kind === 'guard') {
      this.staff = new THREE.Mesh(staffGeometry(), propMaterial()); this.staff.castShadow = true;
      this.lamp = new THREE.Mesh(lampGeometry(), propMaterial()); this.lamp.visible = false;
      scene.add(this.staff, this.lamp);
    }
  }

  /** true: dressed as a party guest (turban and shawl, no headband, scarf or loot bag). Only the thief has a second look. */
  get disguise() { return !!this.guest; }
  set disguise(on) { this.guest = !!on; this.meshes.forEach((m, i) => { m.geometry = this.model.geos[i][on ? 1 : 0]; }); }

  /** Another person from the same model. size: 1 is a grown-up. */
  wear({ cloth, hair, size = 1 }) { const m = look(cloth, hair); this.meshes.forEach((x) => { x.material = m; }); this.group.scale.setScalar(SIZE * size); return this; }

  place(x, z, heading) {
    this.group.position.set(x, 0, z); this.heading = this.group.rotation.y = heading;
    this.last = null; this.snap = true; this.speed = 0;
    return this;
  }

  /** World position of a joint, valid after update(). Head offsets follow the first characters: (0, .14, 0) mid-face, (0, .08, .2) just before the mouth. */
  at(bone, out = new Vector3(), dx = 0, dy = 0, dz = 0) {
    if (bone === 'head') { dy = dy * 1.1 - 0.13; dz *= 0.86; }
    return this.bones[bone].localToWorld(out.set(dx, dy, dz));
  }

  /** This frame's share of the pose's act, eased in and out. */
  perform(pose, dt, still, snap) {
    if (this.acting !== this.pose) { this.acting = this.pose; this.since = 0; } else this.since += dt;
    const want = { b: BENT.map(() => [0, 0, 0]), hip: 0, up: 0, knee: 0, L: [0, 0, 0], R: [0, 0, 0], staff: [0, 0, 0], f: {} }, now = this.now.act ||= { ...want, b: BENT.map(() => [0, 0, 0]), L: [0, 0, 0], R: [0, 0, 0], staff: [0, 0, 0] };
    pose.act?.(still ? pose.hold : this.since, want);
    const k = snap ? 1 : 1 - Math.exp(-dt * 32), ease = (a, b) => b.forEach((x, i) => { a[i] += (x - a[i]) * k; });
    want.b.forEach((x, i) => ease(now.b[i], x)); for (const n of ['L', 'R', 'staff']) ease(now[n], want[n]);
    for (const n of ['hip', 'up', 'knee']) now[n] += (want[n] - now[n]) * k;
    now.f = want.f;
    if (this.lamp && !!pose.lamp !== !!this.lit) { // a frightened guard clutches his lamp; afterwards it is as it was
      if (pose.lamp) { this.lit = { was: this.lamp.visible }; } else { if (this.lamp.visible && this.pose !== 'alert') this.lamp.visible = this.lit.was; this.lit = null; }
    }
    if (this.lit) this.lamp.visible = true;
    return now;
  }

  /** Where the lathi stands in this pose. */
  stick(pose) { return pose.staff || (this.seat !== null ? POSES.sit : POSES.guard).staff; }

  /** Group-space place of a bone from its parent's and its own local turn. */
  settle(name) {
    const b = this.bones[name], up = this.g[b.parent.name], me = this.g[name];
    if (up) { me.p.copy(b.position).applyQuaternion(up.q).add(up.p); me.q.multiplyQuaternions(up.q, b.quaternion); } else { me.p.copy(b.position); me.q.copy(b.quaternion); }
    return me;
  }

  /** Turn a bone so that it has turn q in group space. */
  aim(name, q) { const b = this.bones[name]; b.quaternion.copy(this.g[b.parent.name].q).invert().multiply(q); return this.settle(name); }

  /** Two-bone reach. dir 1: the middle joint bends towards pole and folds back (knee); -1: the other way (elbow). */
  reach(up, low, target, pole, len, dir) {
    const A = this.settle(up).p, d = a1.subVectors(target, A), D = clamp(d.length(), Math.abs(len[0] - len[1]) + 0.02, (len[0] + len[1]) * 0.9985); d.normalize();
    const x = a2.crossVectors(d, pole).multiplyScalar(-dir).normalize(), side = new Vector3().crossVectors(d, x).multiplyScalar(dir); // side: unit, towards the pole
    const c = (len[0] ** 2 + D * D - len[1] ** 2) / (2 * len[0] * D), s = Math.sqrt(Math.max(0, 1 - c * c));
    const u = d.clone().multiplyScalar(c).addScaledVector(side, s), k = u.clone().multiplyScalar(len[0]), f = d.clone().multiplyScalar(D).sub(k).normalize();
    const turn = (v) => { const y = a3.copy(v).negate(); return q1.setFromRotationMatrix(m1.makeBasis(x, y, a4.crossVectors(x, y))); };
    this.aim(up, turn(u)); this.aim(low, turn(f));
  }

  update(dt, still) {
    const M = this.model, B = this.bones, G = this.g, N = this.now, p = this.group.position, seated = this.seat !== null, snap = this.snap;
    this.time += dt;
    const t = still ? 0.4 : this.time, pose = POSES[this.pose] || POSES.stand, k = snap ? 1 : 1 - Math.exp(-dt * (pose.shake || pose.act || this.pose === 'alert' ? 14 : 9)), sleeping = this.pose === 'sit';
    const o = this.perform(pose, dt, still, snap);
    // Movement in world space, then as seen by the character.
    if (this.last && dt > 0) {
      const dx = p.x - this.last.x, dz = p.z - this.last.z, v = Math.min(6, Math.hypot(dx, dz) / dt / SIZE);
      this.speed += (v - this.speed) * Math.min(1, dt * 12);
      if (v > 0.05) { const c = Math.cos(this.group.rotation.y), s = Math.sin(this.group.rotation.y); this.go.lerp(a1.set(dx * c - dz * s, 0, dx * s + dz * c).normalize(), Math.min(1, dt * 12)); }
    }
    this.last = { x: p.x, z: p.z };
    const turn = Math.atan2(Math.sin(this.heading - this.group.rotation.y), Math.cos(this.heading - this.group.rotation.y));
    this.group.rotation.y += turn * (snap ? 1 : 1 - Math.exp(-dt * 9));

    const walk = N.walk = seated ? 0 : smooth(0.04, 0.45, this.speed + Math.min(0.25, Math.abs(turn) * 0.35)), run = N.run = smooth(1.5, 2.6, this.speed);
    const stride = this.low ? mix(0.62, 1.15, smooth(0.3, 2, this.speed)) : mix(0.95, 1.75, smooth(0.6, 2.8, this.speed)), duty = mix(0.62, 0.42, run);
    this.cycle = (this.cycle + (Math.max(this.speed, walk * 0.25) * dt) / stride) % 1;
    const wave = this.cycle * TAU, sw = Math.sin(wave), breath = Math.sin(t * (sleeping ? 1.5 : 2.1));

    // Trunk
    BENT.forEach((name, i) => {
      let [x = 0, y = 0, z = 0] = pose.bend[i];
      if (name === 'spine') x -= this.lift;
      if (name === 'chest') x += breath * (sleeping ? 0.03 : 0.014);
      if (sleeping && name === 'neck') x += 0.09 * Math.sin(t * 1.5 - 0.6) + this.nod;
      if (sleeping && name === 'head') x += 0.10 * Math.sin(t * 1.5 - 0.6);
      if (!seated) {
        if (name === 'hips') { x += run * 0.12; y += sw * mix(0.13, 0.2, run) * walk; z -= Math.cos(wave) * 0.04 * walk; }
        if (name === 'spine') { y -= sw * 0.12 * walk; z += Math.cos(wave) * 0.03 * walk; x += run * 0.06; }
        if (name === 'chest') { y -= sw * 0.14 * walk; }
        if (name === 'head') { y += sw * 0.1 * walk; x -= run * 0.1; }
      }
      if (name === 'head' && this.open > 0.6) { y += this.gaze.x * 0.25; x += Math.sin(t * 0.9) * 0.02; }
      if (pose.shake && !still) y += Math.sin(t * 34) * 0.012 * pose.shake;
      if (pose.talk && name === 'head' && !still) x += Math.sin(t * 7.3) * 0.022;
      const c = N.bend[i], kk = name === 'head' && this.pose !== 'sit' ? k * 0.8 + (snap ? 0.2 : 0) : k;
      c[0] += (x - c[0]) * kk; c[1] += (y - c[1]) * kk; c[2] += (z - c[2]) * kk;
      const add = o.b[i]; B[name].quaternion.setFromEuler(e1.set(c[0] + add[0], c[1] + add[1], c[2] + add[2], 'YXZ'));
    });
    const hop = pose.hop && !still ? Math.abs(Math.sin(t * 5.2)) : 0;
    const height = seated ? this.seat / SIZE + (this.stout ? 0.115 : 0.095) : this.stand * (pose.hip - 0.02 * walk * (this.low ? 0.4 : 1) - run * 0.035) + Math.cos(wave * 2) * mix(0.012, 0.03, run) * walk + hop * 0.07 + (pose.hop ? -0.03 : 0) + breath * 0.002;
    N.hip += (height - N.hip) * (snap ? 1 : 1 - Math.exp(-dt * 13));
    const lean = seated ? 0 : -Math.sin(N.bend[0][0] + N.bend[1][0] * 0.8) * 0.17; // keep the weight over the feet
    const tall = N.hip + o.hip;
    B.hips.position.set((seated ? 0 : -Math.cos(wave) * 0.022 * walk) * (this.low ? 1.3 : 1), tall, seated ? 0 : lean);
    for (const n of BENT) this.settle(n);

    // Legs: feet are planted while they carry weight, so they never slide.
    for (const [s, sx, off] of [['L', 1, 0], ['R', -1, 0.5]]) {
      const c = N.foot[s], split = (pose.split || 0) * sx, want = [pose.foot[0], pose.foot[1] + split, pose.foot[2]];
      for (let i = 0; i < 3; i++) c[i] += (want[i] - c[i]) * k;
      const u = (this.cycle + off) % 1, half = stride * duty / 2; let along, up = 0, pitch = 0;
      if (u < duty) { const h = u / duty; along = half - 2 * half * h; pitch = smooth(0.62, 1, h) * mix(0.5, 0.8, run) - (this.low ? 0 : smooth(0.12, 0, h) * 0.22); }
      else { const h = (u - duty) / (1 - duty), e = h * h * (3 - 2 * h); along = -half + 2 * half * e; up = Math.sin(h * Math.PI) * mix(this.low ? 0.13 : 0.07, 0.22, run); pitch = mix(mix(0.5, 0.8, run), this.low ? 0 : -0.22, smooth(0, 0.8, h)) + Math.sin(h * Math.PI) * (this.low ? 0.25 : 0); }
      const x = mix(c[0], c[0] * mix(0.85, 0.55, run), walk) * sx + this.go.x * along * walk, z = mix(c[1], 0.02 + this.go.z * along, walk);
      pitch *= walk; if (hop) { up += hop * 0.055; pitch += hop * 0.35; }
      const T = a5.set(x, this.ankle + (hop ? up : up * walk) + Math.max(0, Math.sin(pitch)) * 0.125, z + (1 - Math.cos(pitch)) * 0.05).clone(), yaw = c[2] * sx * (1 - walk * 0.5);
      this.reach('thigh' + s, 'shin' + s, T, V.set(Math.sin(yaw) + sx * ((this.low ? 0.22 : 0.08) + o.knee), 0, 1).normalize(), this.leg, 1);
      this.aim('foot' + s, q2.setFromEuler(e1.set(pitch, yaw, 0, 'YXZ')));
      B['toe' + s].rotation.x = -Math.max(0, pitch) * 0.85;
    }

    // Lathi: a line from its foot to its tip, blended between poses.
    if (this.staff) {
      const st = this.stick(pose), [from, to] = N.staff; V.set(...st.at); a1.set(...st.to);
      if (!seated && this.pose === 'guard') { const tap = Math.max(0, Math.sin(wave)) * walk; V.y += 0.05 * walk + tap * 0.05; V.z += sw * 0.1 * walk; a1.z += sw * 0.03 * walk; a1.x += 0.02 * walk; V.lerp(a2.set(-0.36, 0.5, -0.45), run); a1.lerp(a2.set(-0.27, 1.12, 1.2), run); }
      const [x, y, z] = o.staff; V.x += x; V.y += Math.abs(y); a1.x -= z; a1.z += x;
      from.lerp(V, k); to.lerp(a1, k);
    }

    // Arms
    for (const [s, sx] of [['L', 1], ['R', -1]]) {
      const H = N.hand[s], shoulder = this.settle('clav' + s); let h = pose[s] || pose.hands || HANG, grip = null;
      const d = o[this.staff && !pose.free && !pose.lamp && s === 'L' && pose.R ? 'R' : s];
      if (this.staff && s === 'L' && pose.R && !pose.free && !pose.lamp) h = pose.R; // the right hand holds the lathi, so the left one acts
      if (s === 'R' && this.staff && !(pose.free && seated)) { grip = a1.subVectors(N.staff[1], N.staff[0]).normalize().clone(); h = { ...HANG, curl: [1.25, 1.35, 0.75], pole: [0.45, -1, -0.7] }; }
      if (s === 'L' && this.lamp && !this.lamp.visible && this.pose === 'alert') h = HANG;
      const space = G[h.in], T = a5.set(h.at[0] * sx, h.at[1], h.at[2]).clone(), f = new Vector3(h.f[0] * sx, h.f[1], h.f[2]), th = new Vector3(h.t[0] * sx, h.t[1], h.t[2]);
      if (grip) {
        const st = this.stick(pose); T.copy(N.staff[0]).addScaledVector(grip, st.grip * (this.pose === 'guard' ? 1 - run * 0.25 : 1));
        th.copy(grip); f.set(0.42, 0, 1).addScaledVector(grip, -f.dot(grip)).normalize(); frame(q2, f, th); // wrap the fist round the wood
        T.addScaledVector(f, -0.082).add(a2.set(-0.034, 0, 0).applyQuaternion(q2));
      } else {
        if (h === HANG) { // stay beside the hips however the back leans; swing when walking
          T.set(sx * (this.kind === 'noble' ? 0.33 : this.stout ? 0.29 : 0.25), G.chest.p.y - 0.42, G.chest.p.z + 0.04); T.z -= sx * sw * mix(0.17, 0.3, run) * walk; T.y += Math.abs(sw) * 0.03 * walk + run * 0.2; T.z += run * 0.1;
          f.z += run * 0.9 - sx * sw * 0.25 * walk;
        } else {
          if (h === CREEP) { T.z -= sx * sw * 0.09 * walk; T.y += sx * sw * 0.04 * walk + Math.sin(t * 1.7 + sx) * 0.006; }
          if (pose.hop && !still) T.y += Math.sin(t * 10.4 + sx) * 0.03;
          if (this.pose === 'stir' && !still) { T.x += Math.sin(t * 7) * 0.012; T.y += Math.cos(t * 7) * 0.008; } // rubbing an eye
          if (this.pose === 'work' && !still) { T.x += Math.sin(t * 5 + sx) * 0.012; T.y += Math.sin(t * 6.3 + sx * 2) * 0.014; }
          T.x += d[0] * sx; T.y += d[1]; T.z += d[2];
          T.applyQuaternion(space.q).add(space.p); f.applyQuaternion(space.q); th.applyQuaternion(space.q);
        }
        frame(q2, f, th);
      }
      const kh = snap ? 1 : grip ? 1 - Math.exp(-dt * 24) : k;
      H.p.lerp(T, kh); H.q.slerp(q2, kh); H.pole.lerp(V.set(h.pole[0] * sx, h.pole[1], h.pole[2]).normalize(), k); h.curl.forEach((c, i) => { H.curl[i] += (c - H.curl[i]) * k; });
      // The collar bone helps with high reaches.
      const rise = clamp((H.p.y - shoulder.p.y + 0.05) / 0.45), fwd = clamp((H.p.z - shoulder.p.z - 0.2) / 0.4);
      B['clav' + s].rotation.set(0, -sx * fwd * 0.16, sx * (rise * 0.3 + o.up * 0.2)); this.settle('clav' + s);
      this.reach('arm' + s, 'fore' + s, H.p, H.pole, this.arm, -1);
      const hand = this.aim('hand' + s, H.q), r = B['hand' + s].quaternion, tw = Math.atan2(r.y, r.w); // share the wrist's twist with the forearm
      B['twist' + s].quaternion.setFromAxisAngle(UP, Math.atan2(Math.sin(tw * 2), Math.cos(tw * 2)) * 0.5);
      B['fing' + s].rotation.z = -sx * H.curl[0]; B['tips' + s].rotation.z = -sx * H.curl[1]; B['thumb' + s].rotation.set(0, sx * H.curl[2] * 0.8, -sx * H.curl[2] * 0.5);
    }

    // Skirts follow the thighs in front and hang behind.
    const hang = -N.bend[0][0];
    ['L', 'R'].forEach((s, i) => {
      const a = e1.setFromQuaternion(B['thigh' + s].quaternion, 'YXZ').x, other = e1.setFromQuaternion(B['thigh' + 'RL'[i]].quaternion, 'YXZ').x, blow = Math.min(0.3, this.speed * 0.09);
      const F = seated ? a : Math.min(a * 1.04 - 0.05, other * 0.5, hang) + (a > hang ? blow * 0.4 : 0), R = seated ? -1.3 : Math.max(hang + blow * 0.7, Math.min(a, 0.9) * 0.9);
      [F, R].forEach((v, j) => { const n = i * 2 + j; N.hem[n] += (v - N.hem[n]) * (snap ? 1 : 1 - Math.exp(-dt * (j ? 12 : 30))); const b = B['hem' + 'FB'[j] + s]; b.rotation.x = N.hem[n]; b.scale.z = mix(1, seated ? 0.76 : 0.66, clamp(-N.hem[n] / 1.3)); }); // folded cloth lies flat on the leg
    });

    this.feel(dt, t, pose, still, snap, o.f);
    this.group.updateMatrixWorld(true);
    this.sway(dt, still, snap);
    this.snap = false;

    if (this.staff) {
      const [from, to] = N.staff; this.staff.position.copy(this.group.localToWorld(V.copy(from)));
      this.staff.quaternion.setFromUnitVectors(UP, a1.subVectors(to, from).normalize()).premultiply(this.group.quaternion);
      if (this.lamp.visible) {
        this.bones.handL.localToWorld(this.lamp.position.set(-0.03, -0.085, 0)); this.lamp.position.y -= 0.01;
        this.lamp.rotation.set(still ? 0 : Math.sin(t * 5) * 0.1, this.group.rotation.y, still ? 0 : Math.cos(t * 4) * 0.08);
      }
    }
  }

  /** Lids, brows, mouth and where the eyes look. */
  feel(dt, t, pose, still, snap, extra) {
    const N = this.now, F = pose.face || {}, w = Object.fromEntries(FACE.map((n) => [n, (F[n] || 0) + (extra[n] || 0)])), g = this.gaze;
    const squint = clamp(w.blink), blink = !still && this.open > 0.6 && t % 3.7 < 0.13 ? 1 : 0, shut = Math.max(blink, 1 - smooth(0.05, 0.85, this.open));
    if (this.kind !== 'guard' && !pose.shake && !w.sad && !w.down) w.smile = Math.max(w.smile, 0.32);
    w.blink = Math.max(shut, squint); w.wide *= 1 - shut;
    if (pose.talk) {
      const v = still ? 0.6 : 0.5 + 0.5 * Math.sin(t * 13) * Math.sin(t * 5.3 + 1), loud = this.pose === 'shout';
      w.open += pose.talk * v; w.purse *= 1 - v * 0.6; if (loud) w.open = Math.min(1, w.open);
    }
    FACE.forEach((n, i) => { N.face[i] += (w[n] - N.face[i]) * (snap ? 1 : 1 - Math.exp(-dt * (n === 'blink' ? (this.open < 0.6 && !blink ? 9 : 34) : pose.talk && n === 'open' ? 26 : 13))); this.face.morphTargetInfluences[i] = clamp(N.face[i], 0, 1.1); });
    if ((g.next -= dt) < 0 && !still) { g.next = 0.7 + Math.random() * 2.2; const calm = pose.talk ? 0.3 : 1; g.x = (Math.random() * 2 - 1) * 0.42 * calm; g.y = (Math.random() * 2 - 1) * 0.1; }
    if (pose.look) [g.x, g.y] = pose.look;
    N.look[0] += (g.x - N.look[0]) * (1 - Math.exp(-dt * 22)); N.look[1] += (g.y - N.look[1]) * (1 - Math.exp(-dt * 22));
    for (const s of 'LR') this.bones['eye' + s].rotation.set(N.look[1], N.look[0], 0);
  }

  /** Scarf ends, braid, turban tail and earrings: small pendulums that may not pass through the back. */
  sway(dt, still, snap) {
    const steps = snap ? 50 : clamp(Math.round(dt * 90), 1, 9), h = snap ? 1 / 60 : Math.min(dt, 0.1) / steps, chest = this.bones.chest, hips = this.bones.hips;
    const yaw = q3.setFromAxisAngle(UP, this.group.rotation.y).clone(), walls = [chest, hips].map((b) => ({ p: b.getWorldPosition(new Vector3()), n: new Vector3(0, 0, -1).applyQuaternion(b.getWorldQuaternion(new Quaternion())) }));
    const waist = this.bones.spine.getWorldPosition(new Vector3()).y;
    for (const c of this.cloth) {
      const root = this.bones[c.bones[0]].parent, rootQ = root.getWorldQuaternion(new Quaternion()), rootP = root.localToWorld(this.bones[c.bones[0]].rest.clone());
      if (snap) { const o = rootP.clone(); c.tips.forEach((s) => { o.add(a1.copy(s.rest).multiplyScalar(SIZE).applyQuaternion(yaw)); s.at.copy(o); s.was.copy(o); }); }
      for (let i = 0; i < steps; i++) {
        let o = rootP;
        c.tips.forEach((s, j) => {
          const len = s.rest.length() * SIZE, drag = Math.exp(-c.damp * h), rest = a1.copy(s.rest).multiplyScalar(SIZE).applyQuaternion(yaw).add(o), x = s.at.x, y = s.at.y, z = s.at.z;
          const flutter = still ? 0 : Math.sin(this.time * 2.3 + j * 1.1 + c.end[0] * 90) * 0.35 * c.back;
          s.at.x += (x - s.was.x) * drag + ((rest.x - x) * c.stiff * 2 + flutter) * h * h; s.at.y += (y - s.was.y) * drag + ((rest.y - y) * c.stiff - 9.8) * h * h; s.at.z += (z - s.was.z) * drag + (rest.z - z) * c.stiff * 2 * h * h; s.was.set(x, y, z);
          if (c.back) walls.forEach((w, n) => { const d = a2.subVectors(s.at, w.p).dot(w.n), min = n ? 0.16 : 0.118; if (d < min && (n === 1) === s.at.y < waist) s.at.addScaledVector(w.n, (min - d) * 0.7); });
          s.at.sub(o).setLength(len).add(o); o = s.at;
        });
      }
      let q = rootQ, o = rootP;
      c.tips.forEach((s, j) => {
        q2.setFromUnitVectors(a1.copy(s.rest).applyQuaternion(q).normalize(), a2.subVectors(s.at, o).normalize()); const world = q2.clone().multiply(q), b = this.bones[c.bones[j]];
        b.quaternion.copy(q).invert().multiply(world); q = world; o = s.at;
      });
      root.updateMatrixWorld(true);
    }
  }

  remove() {
    this.scene.remove(this.group);
    if (this.staff) this.scene.remove(this.staff, this.lamp);
    this.skeleton.dispose();
    if (--this.model.users <= 0) for (const g of this.model.geos.flat()) g.dispose(); // frees the GPU copy; it is uploaded again if needed
  }
}

// ---------------------------------------------------------------------------------------------- props
export function painted(geo, color, glow = 0) {
  geo = geo.index ? geo.toNonIndexed() : geo;
  const n = geo.attributes.position.count, c = new THREE.Color(color).multiplyScalar(1 + glow), a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) c.toArray(a, i * 3);
  geo.setAttribute('color', new THREE.BufferAttribute(a, 3));
  return geo;
}

let staff, lamp, prop;
const propMaterial = () => prop ??= new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.42, metalness: 0.25 });

/** Bamboo lathi with knots and brass ends. */
function staffGeometry() {
  if (staff) return staff;
  const parts = [], rod = (r1, r2, h, y, c) => parts.push(painted(new THREE.CylinderGeometry(r1, r2, h, 10).translate(0, y, 0), c));
  for (let i = 0; i < 7; i++) { rod(0.0145, 0.0155, 0.255, 0.14 + i * 0.255, i % 2 ? '#a9743a' : '#9a6530'); rod(0.0185, 0.0185, 0.012, 0.268 + i * 0.255, '#6e4320'); }
  rod(0.02, 0.021, 0.09, 0.045, '#e0ad4b'); rod(0.021, 0.02, 0.11, 1.86, '#e0ad4b'); parts.push(painted(new THREE.SphereGeometry(0.025, 12, 8).translate(0, 1.925, 0), '#e0ad4b'));
  return staff = mergeGeometries(parts);
}

export function lampGeometry() {
  if (lamp) return lamp;
  const parts = [
    painted(new THREE.TorusGeometry(0.05, 0.008, 5, 14).translate(0, -0.03, 0), '#e0ad4b'),
    painted(new THREE.ConeGeometry(0.11, 0.1, 6).translate(0, -0.12, 0), '#e0ad4b'),
    painted(new THREE.CylinderGeometry(0.075, 0.075, 0.17, 6).translate(0, -0.255, 0), '#ffb14a', 2.4),
    painted(new THREE.CylinderGeometry(0.1, 0.075, 0.045, 6).translate(0, -0.36, 0), '#e0ad4b')];
  for (let i = 0; i < 6; i++) parts.push(painted(new THREE.CylinderGeometry(0.009, 0.009, 0.18, 4).translate(Math.sin(i * 1.047) * 0.085, -0.255, Math.cos(i * 1.047) * 0.085), '#8d6526'));
  return lamp = mergeGeometries(parts);
}
