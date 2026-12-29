// The 3D world of Chupke. It only shows what happens: the page decides who hears what.
import * as THREE from 'three';
import * as tex from './next/textures.js';
import { Character } from './next/character.js';
import { Dots, Mist, Mood, Ripples } from './world/fx.js';
import { BAY, Haveli, WALL_Z, materials } from './next/haveli.js';
import { Mithu } from './world/mithu.js';
import { BEATS, Beats, Props } from './world/beats.js';
import { MOODS, STAGES } from './world/scenes.js';
import { Village } from './world/village.js';

const MOON = new THREE.Vector3(0.22, -0.66, 0.72).normalize(); // direction the moonlight travels
const RIGHT = Math.PI / 2;
const TOP_PX = 64, HUD = 0.34; // the page covers these parts of the screen
const PATH_Z = 0.35, SEAT = 0.43;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
const mix = (a, b, t) => a + (b - a) * t;

// Nobody hides in plain sight: whoever is hiding from a guard who is awake has a column or a bush on the straight line between them,
// or is behind his back. These are the places of the moment when the player chooses; what happens before and after is in world/beats.js.
// guards: x, z, heading, first state. search: where he looks once he is lured away. view: centre x, width, height. small: the same for tall, narrow screens.
const LEVELS = {
  sleeping: {
    disguise: true, bays: ['jaali', 'niche', 'door', 'open', 'door', 'niche', 'jaali'], door: 2, doorX: -2.9,
    path: [-3.4, 3.6], hoops: [[0.3, 2.42, -1.0]], thief: [2.85, -1.15, -1.3], partner: [-2.25, -1.15, 1.3], guards: [{ x: 0.3, z: -1.55, h: 0.1 }],
    view: [0.3, 9.4, 3.6], small: [4.4, 3.6], rugs: [[0.3, 0.35, 6.4, 1.9]], lanterns: [[-1.3, 2.95, -1.5], [1.9, 2.95, -1.5]], urns: [],
  },
  corridor: {
    disguise: true, bays: ['niche', 'jaali', 'open', 'niche', 'jaali', 'open', 'jaali', 'niche', 'open', 'jaali', 'door', 'jaali', 'niche'], door: 10, doorX: 10.4,
    path: [-10, 9.3], hoops: [[-2.4, 2.42, -1.0], [3.5, 2.42, -1.0], [7.9, 2.42, -1.0]], partner: [9.0, -1.0, -1.2], thief: [-9.9, 0.35, 1.2], follow: true, lamp: [8.45, -1.75],
    guards: [{ x: -5.2, z: -1.55, h: 0.45 }, { x: 0.6, z: -1.55, h: -0.3 }, { x: 6.4, z: -1.55, h: 0.4 }],
    view: [0, 7.6, 3.4], small: [4.3, 3.5], rugs: [[-6.6, 0.35, 6.4, 1.9], [0.2, 0.35, 6.4, 1.9], [7, 0.35, 6.4, 1.9]],
    lanterns: [[-7.2, 2.95, -1.5], [-0.8, 2.95, -1.5], [4.6, 2.95, -1.5], [8.8, 2.95, -1.5]], urns: [[-3.8, -1.95, 1], [2.2, -1.95, 0.9]],
  },
  distraction: {
    disguise: true, bays: ['niche', 'open', 'jaali', 'niche', 'jaali', 'door', 'open', 'niche'], door: 5, doorX: 3.4,
    path: [-3.5, 2.3], thief: [-3.55, -1.7, 1.1], hoops: [[-1.15, 2.42, -1.0]], columns: [[-3.0, -1.1], [1.4, -1.5]], partner: [0.62, -1.72, 0.9], delay: 0.35, decoy: [4.35, 1.5, 1.0],
    guards: [{ x: 4.1, z: -1.3, h: 0.75, state: 'watching', search: 0.4, lure: [[3.8, -0.2], [3.75, 0.7]] }, { x: -0.8, z: -1.55, h: -0.2 }],
    view: [0.5, 9.4, 3.7], small: [6.6, 3.7], rugs: [[-0.7, 0.35, 6.0, 1.9]], lanterns: [[1.6, 2.95, -1.6], [-3, 2.95, -1.5]], urns: [[-1.75, -1.95, 1]], planters: [[4.3, 1.45, 1.1]],
  },
  code: {
    disguise: true, bays: ['niche', 'jaali', 'open', 'niche', 'jaali', 'vault', 'jaali', 'niche'], door: 5, doorX: 1.9,
    path: [-3.6, 0.15], hoops: [[-2.45, 2.42, -1.0]], partner: [0.42, -1.35, 1.25], partnerPose: 'work', chest: true, columns: [[-2.5, -1.5]], guards: [{ x: -1.35, z: -1.55, h: 0.4 }],
    view: [-0.2, 8.6, 3.5], small: [4.8, 3.6], rugs: [[-0.6, 0.35, 6.4, 1.9]], lanterns: [[3.75, 2.95, -1.5], [-0.1, 3.0, -1.6]], urns: [],
  },
  time: { // the room of the scene before, with the chest open
    disguise: true, bays: ['niche', 'jaali', 'open', 'niche', 'jaali', 'vault', 'jaali', 'niche'], door: 5, doorX: 1.9, ajar: 1, chest: true,
    path: [-3.0, 1.9], thief: [2.75, -1.6, -0.9], hoops: [[-0.6, 2.42, -1.0]], columns: [[-2.5, -1.5]], partner: [1.1, -1.7, 0.9], partnerPose: 'stand',
    guards: [{ x: 12, z: -0.2, h: -1.57, state: 'patrolling', chase: [[4.0, -0.2]] }, { x: -1.35, z: -1.55, h: 0.4 }],
    view: [-0.2, 8.6, 3.5], small: [4.8, 3.6], rugs: [[-0.6, 0.35, 6.4, 1.9]], lanterns: [[3.75, 2.95, -1.5], [-0.1, 3.0, -1.6]], urns: [],
  },
  // Scenes with their own story, see world/scenes.js. thief: x, z, heading. focus: middle of the view on tall screens.
  signal: {
    stage: 'signal', mood: 'court', disguise: true, perch: 'open', gaze: 1.0, hoops: [[-2.05, 2.05, -0.35]],
    bays: ['niche', 'jaali', 'open', 'open', 'door', 'jaali', 'niche'], door: 4, doorX: 3.2,
    path: [-2.3, 2.6], thief: [2.3, -1.9, -0.9], partner: [1.6, -1.75, -0.9], wait: [2.75, -1.5], guards: [{ x: -0.95, z: 0.4, h: -1.2, state: 'posted', chase: [[0.9, 0.1], [3.1, -0.5]] }],
    view: [0.2, 8.6, 3.5], small: [4.7, 3.6], focus: -0.55, rugs: [], lanterns: [[4.75, 2.95, -1.5], [1.7, 2.95, -1.5]], urns: [],
    columns: [[1.15, -1.3]], planters: [[-3.5, -1.75, 1], [-1.6, -1.9, 0.8], [4.75, -1.6, 0.9]], moon: -3.2,
  },
  party: {
    stage: 'party', mood: 'party', disguise: true, decor: 'party',
    bays: ['niche', 'jaali', 'open', 'jaali', 'niche', 'door', 'jaali', 'niche'], door: 5, doorX: 3.1,
    path: [-1.75, 2.6], thief: [-1.8, -0.2, 1], noble: [-0.1, -1.3, 0.05], partner: [-3.4, -1.85, 1.2], columns: [[-2.75, -1.5]], paper: [-0.62, 0.52, -1.3],
    guards: [{ x: 1.75, z: -1.75, h: -0.2, state: 'posted', step: [1.45, -0.35], chase: [[1.5, 0.3], [-0.85, 0.2]] }],
    view: [0.2, 9, 3.6], small: [4.8, 3.7], focus: -0.25, rugs: [[-0.1, 0.2, 7.6, 2.2]], lanterns: [[-1.75, 2.9, -1.4], [1.55, 2.9, -1.4], [-4.6, 2.9, -1.2], [4.75, 2.9, -1.4], [-0.1, 2.85, 0.2]], urns: [],
  },
  ghost: {
    stage: 'ghost', mood: 'ghost', disguise: true, hoops: [[-0.1, 2.35, -1.9]],
    decor: 'ghost', bays: ['open', 'jaali', 'open', 'jaali', 'open', 'door', 'jaali', 'open'], door: 5, doorX: 3.4,
    path: [-2.7, 2.6], thief: [-3.7, -1.88, 1.1], partner: [-2.95, -1.8, 1], guards: [{ x: 0.75, z: 0.2, h: -1.1, state: 'posted', chase: [[-1.5, -0.35], [-3.1, -0.25], [-3.95, -0.8]] }],
    view: [0.1, 9, 3.6], small: [5, 3.7], focus: -0.9, rugs: [[-0.4, 0.35, 6.4, 1.9]], lanterns: [[-4.6, 2.95, -1.4], [1.7, 2.95, -1.4], [4.95, 2.95, -1.4]], urns: [[-4.6, -1.8, 1]],
    columns: [[-2.3, -1.35]], curtain: '#c4d2ff',
  },
  // The places of the story that are only talk, or are played in their own way. cast: who else is there, see wear() in character.js.
  banyan: {
    stage: 'meet', mood: 'sunset', village: true, exit: 'stay', path: [-2, 2], doorX: 6.5, thief: [-1.5, -0.35, 0.9], partner: [-0.15, -0.75, 0.75], guards: [],
    cast: [{ who: 'dadi', kind: 'partner', x: 1.35, z: -0.55, h: -0.75, cloth: '#efe6d6', hair: '#d8d4d0', size: 0.95 }],
    view: [0, 8.8, 3.7], small: [4.6, 3.6], focus: 0, lanterns: [[-1.1, 1.4, -3.2]],
  },
  gate: {
    stage: 'meet', mood: 'court', disguise: true, exit: 'open',
    bays: ['jaali', 'niche', 'jaali', 'door', 'jaali', 'niche', 'jaali'], door: 3, doorX: 0.9, path: [-2.4, 2], thief: [-1.75, -0.1, 1.2], partner: [-0.65, -0.75, 0.9], guards: [{ x: 1.95, z: -0.95, h: -0.75, state: 'posted' }],
    view: [0.1, 8.6, 3.6], small: [4.8, 3.6], focus: 0.15, rugs: [], lanterns: [[-0.55, 2.95, -1.5], [2.35, 2.95, -1.5]], urns: [[-3.1, -1.9, 1]], planters: [[3.6, -1.75, 1], [-2.4, -1.85, 0.85]],
  },
  kitchen: {
    stage: 'meet', mood: 'fire', disguise: true, decor: 'kitchen', exit: 'stay',
    bays: ['niche', 'jaali', 'niche', 'niche', 'door', 'niche', 'jaali'], door: 4, doorX: 5.1, path: [-2.4, 2], thief: [-1.5, 0.05, 1.1], partner: [-0.55, -0.7, 0.9], guards: [],
    cast: [{ who: 'cook', kind: 'noble', x: 1.05, z: -0.45, h: -0.7, cloth: '#e8dcc4', hair: '#c9c4c0' }],
    view: [0.2, 8.6, 3.6], small: [4.6, 3.6], focus: 0, rugs: [], lanterns: [[0.2, 2.95, -1.5], [-2.6, 2.95, -1.5]], urns: [],
  },
  child: {
    stage: 'meet', mood: 'party', disguise: true, decor: 'bedroom', exit: 'stay',
    bays: ['niche', 'jaali', 'niche', 'open', 'niche', 'jaali', 'door'], door: 6, doorX: 7.4, path: [-2.4, 2], thief: [-1.6, 0.1, 1.1], partner: [-0.6, -0.7, 0.9], guards: [],
    cast: [{ who: 'girl', kind: 'partner', x: 0.75, z: -0.25, h: -0.7, cloth: '#ff9ac0', size: 0.68 }],
    view: [0, 8.2, 3.5], small: [4.4, 3.5], focus: -0.1, rugs: [[0, 0.3, 5.6, 1.9]], lanterns: [[-1.6, 2.95, -1.5], [3.6, 2.95, -1.5]], urns: [],
  },
  merchant: {
    stage: 'meet', mood: 'dark', disguise: true, exit: 'flee', hide: true, perch: 'dark', gaze: 0.9, hoops: [[-0.75, 2.3, -1.2]],
    bays: ['jaali', 'open', 'niche', 'open', 'jaali', 'open', 'door'], door: 6, doorX: 7.6, path: [-2.6, 2], thief: [-3.25, -1.85, 1.2], partner: [-2.5, -1.75, 1.2], guards: [], columns: [[-1.75, -1.42]],
    cast: [{ who: 'merchant', kind: 'noble', x: 1.75, z: -0.4, h: -0.5, cloth: '#3f8f6a' }],
    view: [0, 8.8, 3.6], small: [5, 3.7], focus: 0, rugs: [], lanterns: [[2.9, 2.95, -1.5]], urns: [[3.6, -1.9, 1]],
  },
  crossing: {
    stage: 'crossing', mood: 'court', disguise: true, perch: 'open', gaze: 0.2, hoops: [[0.3, 2.45, -1.0]],
    bays: ['jaali', 'open', 'niche', 'open', 'jaali', 'niche', 'door', 'jaali'], door: 6, doorX: 4.3, path: [-2.7, 3.7], thief: [-3.65, 1.0, 1.2], partner: [-2.7, 0.8, 1.2],
    guards: [{ x: -1.3, z: -1.7, h: 0.3, state: 'posted' }, { x: 2.0, z: -1.7, h: -0.3, state: 'posted' }], planters: [-3.7, -2.72, -1.74, -0.76, 0.22, 1.2, 2.18, 3.16].map((x) => [x, 0, 1.15]),
    view: [0, 10.2, 3.8], small: [5.4, 3.8], focus: 0, rugs: [], lanterns: [[-2.6, 2.95, -1.5], [0.9, 2.95, -1.5], [3.2, 2.95, -1.5]], urns: [[-4.2, -1.9, 1]], moon: -3.4,
  },
  truth: { // the same corridor, with the lamp burning again
    stage: 'meet', mood: 'relit', disguise: true, exit: 'stay', lit: true, paper: [0, 0, 0], hidden: true,
    decor: 'ghost', bays: ['open', 'jaali', 'open', 'jaali', 'open', 'door', 'jaali', 'open'], door: 5, doorX: 3.4,
    path: [-2.7, 2.6], thief: [-2.3, -0.1, 1.2], partner: [-1.35, -0.6, 1.2], guards: [{ x: 0.3, z: -0.1, h: -1.3, state: 'posted' }],
    view: [0.1, 9, 3.6], small: [5, 3.7], focus: -0.9, rugs: [[-0.4, 0.35, 6.4, 1.9]], lanterns: [[-4.6, 2.95, -1.4], [1.7, 2.95, -1.4], [4.95, 2.95, -1.4]], urns: [[-4.6, -1.8, 1]],
    columns: [[-2.3, -1.35]], curtain: '#c4d2ff',
  },
  sunrise: {
    stage: 'meet', mood: 'dawn', village: true, exit: 'stay', path: [-2, 2], doorX: 6.5, thief: [-1.0, -0.1, 0.4], partner: [0.0, -0.5, 0.3],
    guards: [{ x: 1.05, z: -0.85, h: -0.3, state: 'posted' }, { x: 4.35, z: -1.5, h: -0.9, state: 'posted' }],
    cast: [{ who: 'dadi', kind: 'partner', x: -2.1, z: -0.65, h: 0.7, cloth: '#efe6d6', hair: '#d8d4d0', size: 0.95 }, { who: 'zamindar', kind: 'noble', x: 3.35, z: -0.75, h: -1.0, sour: true },
      { kind: 'partner', x: -3.15, z: -1.1, h: 0.9, cloth: '#6fb0a0' }, { kind: 'thief', x: -4.0, z: -0.5, h: 1.0, cloth: '#d9a45a', guest: true }, { kind: 'partner', x: -3.5, z: 0.25, h: 1.2, cloth: '#e07a5a', size: 0.7 }],
    view: [0, 9.6, 3.8], small: [5.2, 3.8], focus: 0, lanterns: [],
  },
};

export class World {
  constructor(canvas, { reducedMotion = false } = {}) {
    this.canvas = canvas; this.calm = reducedMotion;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;

    const scene = this.scene = new THREE.Scene();
    scene.background = new THREE.Color('#0a1230');
    this.beats = {}; this.dim = 1; this.close = 0; this.endAt = 0;
    scene.fog = new THREE.Fog('#141d45', 17, 44);
    this.camera = new THREE.PerspectiveCamera(28, 1, 1, 80);
    this.mats = materials();
    this.marks = { z: tex.glyph('z', '#cfe2ff'), ask: tex.glyph('?', '#ffd166'), bang: tex.glyph('!', '#ff3b22', '#fff4dc') };

    this.hemi = new THREE.HemisphereLight('#6f8cf0', '#3d2c4a', 1.25); scene.add(this.hemi);
    const fill = this.fill = new THREE.DirectionalLight('#a9b6ff', 1.3); fill.position.set(-4, 7, 12); scene.add(fill);
    const moon = this.moon = new THREE.DirectionalLight('#a9c4ff', 6.5);
    moon.castShadow = true; moon.shadow.mapSize.set(2048, 2048); moon.shadow.bias = -0.0006; moon.shadow.normalBias = 0.025; moon.shadow.radius = 1.5;
    Object.assign(moon.shadow.camera, { left: -11, right: 11, top: 8, bottom: -8, near: 1, far: 40 });
    scene.add(moon, moon.target);
    this.lights = [0, 1, 2, 3].map(() => { const l = new THREE.PointLight('#ff9a45', 0, 9, 1.7); scene.add(l); return l; });
    this.alarm = new THREE.PointLight('#ffb35c', 0, 6, 1.6); scene.add(this.alarm);
    this.ripples = new Ripples(scene);
    this.mithu = new Mithu(scene); this.isActing = false; this.near = 0;

    this.time = 0; this.script = new Beats(this); this.push = 0; this.people = []; this.guards = []; this.cast = [];
    this.clock = performance.now();
    this.watch = new ResizeObserver(() => this.resize());
    this.watch.observe(canvas);
    this.setLevel('sleeping');
    const loop = () => { this.raf = requestAnimationFrame(loop); this.frame(); };
    this.raf = requestAnimationFrame(loop);
  }

  // ---- building -------------------------------------------------------------------------------

  setLevel(id) {
    const L = LEVELS[id];
    if (!L) throw new Error(`Unknown level: ${id}`);
    if (id === this.id && this.haveli) { this.reset(); return; } // the same place again: everybody walks back, nothing is built
    this.clear();
    this.id = id; this.L = L; this.patrol = 4; this.stage = STAGES[L.stage] || null;
    const M = this.M = MOODS[L.mood || 'night'];
    this.hemi.color.set(M.hemi[0]); this.hemi.groundColor.set(M.hemi[1]); this.hemi.intensity = M.hemi[2];
    this.fill.color.set(M.fill[0]); this.fill.intensity = M.fill[1]; this.moon.color.set(M.moon[0]); this.moon.intensity = M.moon[1];
    this.scene.fog.color.set(M.fog); this.renderer.toneMappingExposure = M.exposure;
    const seats = (L.noble ? [L.noble] : L.guards.filter((g) => !g.state).map((g) => [g.x, g.z])).map(([x, z]) => [x, z - 0.02]);
    this.haveli = L.village ? new Village(this.mats, L) : new Haveli(this.mats, L.bays, L.doorX - L.door * BAY, { rugs: L.rugs, seats, lanterns: L.lanterns, urns: L.urns, columns: L.columns, planters: L.planters, hoops: L.hoops, moon: L.moon, decor: L.decor, curtain: L.curtain, main: L.bays.slice(0, L.door).filter((b) => b === 'door' || b === 'vault').length });
    this.scene.add(this.haveli.root);
    this.lights.forEach((l, i) => { const p = L.lanterns[i]; l.userData.base = p ? M.lamp : 0; l.color.set(M.flame); l.intensity = l.userData.base; if (p) l.position.set(p[0], p[1] - 0.5, p[2] + 0.35); });

    this.thief = new Character('thief', this.scene, this.mats.person);
    this.partner = new Character('partner', this.scene, this.mats.person);
    this.partner.place(L.partner[0], L.partner[1], L.partner[2]); this.partner.pose = L.partnerPose || 'crouch';
    this.thief.disguise = !!L.disguise; this.partner.disguise = !!L.disguise;
    if (L.noble) {
      this.noble = { c: new Character('noble', this.scene, this.mats.person, this.mats.brass), mood: new Mood(this.scene, this.marks) };
      this.noble.c.place(...L.noble); this.noble.c.seat = SEAT; this.noble.c.pose = 'listenSit';
    }
    this.guards = L.guards.map((spec) => {
      const c = new Character('guard', this.scene, this.mats.person, this.mats.brass);
      const g = { c, spec, mood: new Mood(this.scene, this.marks), state: null, route: null };
      this.setGuard(g, spec.state || 'asleep', true);
      return g;
    });
    this.cast = (L.cast || []).map((spec) => { const c = new Character(spec.kind, this.scene).wear(spec); if (spec.guest) c.disguise = true; c.place(spec.x, spec.z, spec.h); return { c, spec }; });
    this.dash = { u: 0, on: false }; this.talking = null;
    this.people = [this.thief, this.partner, ...this.guards.map((g) => g.c), ...this.cast.map((x) => x.c)];
    if (this.noble) this.people.push(this.noble.c);
    if (L.lamp || L.chest || L.paper) this.props = new Props(this, L);
    if (id === 'code' || id === 'time') this.buildLock();
    this.home();

    const mid = (L.path[0] + L.path[1]) / 2, span = Math.abs(L.path[1] - L.path[0]) + 7;
    this.glow = new Dots(this.scene, this.haveli.glows, { calm: this.calm ? 0 : 1 });
    this.dust = new Dots(this.scene, Array.from({ length: Math.round(span * 11) }, () => ({
      at: [mid + (Math.random() - 0.5) * span, Math.random() * 2.4, -2 + Math.random() * 4], size: 0.05 + Math.random() * 0.05, color: M.dust[Math.random() > 0.4 ? 0 : 1], power: 0.55,
    })), { dust: true });
    if (L.stage === 'ghost') { this.mist = new Mist(this.scene, 0, 16); this.mist.place(-1.15, 0.12, -1.95); }
    this.push = 0; this.close = 0; this.slow = 16; this.eye = null;
    this.resize();
  }

  /** Everybody back to where the player chooses. */
  reset() {
    this.settle?.(); this.line = this.ending = null; this.isThinking = this.isActing = false; this.ripples.clear(); this.talking = null;
    this.guards.forEach((g) => this.setGuard(g, g.spec.state || 'asleep', true)); this.home(); this.close = 0;
  }

  clear() {
    this.settle?.(); this.script.clear(); this.props?.dispose(); this.props = null;
    this.people.forEach((p) => p.remove());
    this.guards.forEach((g) => g.mood.dispose());
    this.noble?.mood.dispose(); this.noble = null; this.mist?.dispose(); this.mist = null; this.stage = null; this.beats = {};
    this.people = []; this.guards = []; this.cast = [];
    if (this.haveli) { this.scene.remove(this.haveli.root); this.haveli.dispose(); this.haveli = null; }
    for (const d of [this.glow, this.dust]) if (d) { this.scene.remove(d.points); d.dispose(); }
    this.glow = this.dust = null;
    if (this.wheels) { this.scene.remove(this.wheels.group); this.wheels.group.traverse((o) => o.geometry?.dispose()); this.wheels.brass.dispose(); this.wheels = null; }
    this.ripples.clear(); this.line = null; this.ending = null; this.isThinking = this.isActing = false; this.alarm.intensity = 0;
  }

  /** Thief back at the start, door shut. */
  home() {
    const [x] = this.L.path;
    this.script.clear(); this.beats = {}; this.endAt = 0; this.dash = { u: 0, on: false };
    this.cast.forEach(({ c, spec }) => { c.place(spec.x, spec.z, spec.h); c.group.visible = true; });
    this.guards.forEach((g) => { g.from = null; g.c.group.visible = true; if (g.c.staff) g.c.staff.visible = true; if (this.stage) this.setGuard(g, g.spec.state, true); });
    this.thief.place(...(this.L.thief || [x, PATH_Z, RIGHT - 0.35])); this.thief.pose = this.stage ? 'stand' : 'crouch'; this.thief.group.visible = true;
    this.partner.place(...this.L.partner); this.partner.pose = this.L.partnerPose || 'crouch'; this.partner.group.visible = true;
    for (const i of Object.keys(this.haveli.turned || {})) this.haveli.open(0, +i);
    this.door = this.L.ajar || 0; this.haveli.open(this.door); this.mithu.home(this);
  }

  // ---- story beats --------------------------------------------------------------------------------

  /** Someone says a line of the story: 'mithu', 'meera', 'guard', 'young', 'zamindar' or a name from the cast. null when nobody does.
   *  part and n: which line it is, so that people do what it says. */
  talk(who, feel, part, n) { this.talking = who ? { who, feel } : null; if (part) this.script.play(BEATS[this.id]?.[part]?.[n]); }
  /** Seconds until everybody has done what the line says. */
  busy() { return this.script.busy(); }
  get won() { return this.ending?.outcome === 'success'; }
  speaker() {
    const who = this.talking?.who, c = { meera: this.partner, mithu: this.thief, guard: this.guards[0]?.c, young: this.guards[0]?.c, zamindar: this.noble?.c }[who] || this.cast.find((x) => x.spec.who === who)?.c;
    return c?.group.visible ? c : null;
  }
  /** Whoever talks moves a hand, and shows a little of what they feel. */
  gesture(c) {
    const on = this.talking && this.talking.who !== 'mithu' && this.speaker() === c, { feel } = this.talking || {};
    if (c.kind !== 'guard') c.lift += ((on && feel === 'sad' ? -0.22 : 0) - c.lift) * 0.1 * (c === this.noble?.c ? 0 : 1);
    if (on && c.seat === null && ['stand', 'guard', 'work'].includes(c.pose)) c.pose = feel === 'fear' && c.kind === 'guard' ? 'shiver' : 'chat';
  }
  /** Crossing the courtyard: u from 0 to 1, on while they run. */
  run(u, on) { this.dash = { u, on }; }

  /** One-off beat of a scene: look, go, amused, suspicious, shiver. Others are ignored. */
  cue(name) {
    if (!this.stage?.cues.includes(name) || this.ending) return;
    const b = this.beats[name] ??= { n: 0 };
    b.n++; b.at = this.time;
  }
  /** Seconds since a beat. Infinity if it has not happened. */
  since(name) { const b = this.beats[name]; return b ? this.time - b.at : Infinity; }
  count(name) { return this.beats[name]?.n || 0; }
  /** Opens the door: 0 shut, 1 open. */
  swing(u) { if (u !== this.door) { this.door = u; this.haveli.open(u); } }

  buildLock() {
    const { x } = this.haveli.door, group = new THREE.Group();
    const brass = new THREE.MeshStandardMaterial({ color: '#c98f35', roughness: 0.35, metalness: 0.4 });
    const add = (geo, px, py, pz, mat = brass) => { const m = new THREE.Mesh(geo, mat); m.position.set(px, py, pz); m.castShadow = true; group.add(m); return m; };
    add(new THREE.BoxGeometry(1.62, 0.13, 0.3), 0, 0.29, 0); add(new THREE.BoxGeometry(1.62, 0.13, 0.3), 0, -0.29, 0);
    for (const s of [-1, 1]) add(new THREE.CylinderGeometry(0.3, 0.3, 0.13, 20).rotateZ(Math.PI / 2), s * 0.78, 0, 0);
    add(new THREE.TorusGeometry(0.4, 0.055, 8, 20, Math.PI), 0, 0.33, -0.02);
    const face = new THREE.CylinderGeometry(0.255, 0.255, 0.31, 40, 1, true).rotateZ(Math.PI / 2);
    const reels = [0, 1, 2, 3].map((i) => { const m = add(face.clone(), (i - 1.5) * 0.35, 0, 0.03, this.mats.digits); m.userData = { turn: 0, goal: 0, speed: 0 }; return m; });
    face.dispose();
    for (const s of [-1, 1]) add(new THREE.ConeGeometry(0.035, 0.09, 4).rotateZ(-s * Math.PI / 2), s * 0.7, 0, 0.29);
    group.position.set(x, 1.5, WALL_Z + 0.04);
    this.scene.add(group);
    this.wheels = { group, brass, reels, y: 1.5 };
    this.lock('');
  }
  /** The open lock falls off the door and lies beside it. f: from 0 to 1 */
  dropLock(f) { const g = this.wheels.group; g.position.set(this.haveli.door.x + f * 2.05, mix(this.wheels.y, 0.36, f * f), WALL_Z + 0.04 + f * 0.75); g.rotation.x = -f * 0.5; }

  /** Spins the four wheels to these digits. An empty string resets them to 0000. */
  lock(digits) {
    if (!this.wheels) return;
    const text = String(digits ?? '').replace(/\D/g, '').slice(0, 4);
    this.wheels.reels.forEach((r, i) => {
      const d = Number(text[i] ?? 0), turns = text[i] === undefined ? 0 : 1 + i * 0.5 | 0;
      const now = Math.floor(r.userData.goal / 10) * 10;
      r.userData.goal = text === '' ? now : now + 10 * (turns + 1) + d;
    });
  }

  // ---- guards ---------------------------------------------------------------------------------

  guard(index, state) { const g = this.guards[index]; if (g && g.state !== state) this.setGuard(g, state); }

  setGuard(g, state, now = false) {
    const { c, spec } = g;
    if (this.stage && state !== 'awake') { // on his feet and on duty; the stage moves him
      Object.assign(g, { state: 'posted', route: null, since: this.time }); c.seat = null; c.open = 1; c.pose = 'guard'; c.nod = 0; c.lift = 0; c.lamp.visible = this.id === 'ghost' || !!this.L.lit;
      if (now) c.place(spec.x, spec.z, spec.h);
      g.mood.set(state === 'stirring' || state === 'distracted' ? 'ask' : null);
      return;
    }
    const seated = state === 'asleep' || state === 'stirring';
    g.state = state; g.route = null; g.since = this.time;
    c.lamp.visible = false; c.nod = 0;
    if (seated) {
      if (now || c.seat === null) c.place(spec.x, spec.z, spec.h);
      c.seat = SEAT; c.pose = state === 'asleep' ? 'sit' : 'stir'; c.open = state === 'asleep' ? 0.09 : 0.5;
      g.mood.set(state === 'asleep' ? 'z' : 'ask');
      return;
    }
    if (now) c.place(spec.x, spec.z, spec.h);
    if (c.seat !== null) g.route = [[c.group.position.x, spec.z + 0.6]]; // step off the seat
    c.seat = null; c.open = 1; c.pose = 'guard'; g.mood.set(null);
    if (state === 'awake') { c.pose = 'alert'; c.lamp.visible = true; c.lift = 0; g.mood.set('bang'); if (spec.chase) g.route = spec.chase.map((p) => [...p]); }
    if (state === 'distracted') { g.mood.set('ask'); g.route = (spec.lure || [[c.group.position.x + 1.5, 1.4], [6.5, 1.5]]).map((p) => [...p]); }
  }

  /** Seconds after startLine at which the patrolling guard is back. */
  setPatrol(seconds) { this.patrol = Math.max(0.5, Number(seconds) || 4); }

  moveGuard(g, dt) {
    const { c, spec } = g, p = c.group.position;
    const go = (x, z, speed) => {
      const dx = x - p.x, dz = z - p.z, d = Math.hypot(dx, dz), step = speed * dt;
      if (d < 0.02) return true;
      c.heading = Math.atan2(dx, dz); p.x += dx * Math.min(1, step / d); p.z += dz * Math.min(1, step / d);
      return false;
    };
    if (this.stage && g.state === 'posted') { this.stage.guard(this, g, dt); return; }
    const age = this.time - g.since;
    if (g.route) {
      if (g.state === 'distracted' && age < 0.45) c.heading = this.face(p, this.mithu.pos);
      else if (go(...g.route[0], g.state === 'awake' ? (this.id === 'time' ? 5.5 : spec.chase ? 2.7 : 1.6) : 1.9)) { g.route.shift(); if (!g.route.length) { g.route = null; g.arrived = this.time; } }
      return;
    }
    if (g.state === 'awake') {
      const q = this.ending ? this.thief.group.position : this.mithu.pos; // first the voice, then whoever sent it
      c.heading = this.face(p, q);
      if (this.ending?.outcome === 'caught' && Math.hypot(q.x - p.x, q.z - p.z) > 1.35) go(q.x, q.z + 0.05, 2.7);
    } else if (g.state === 'watching') c.heading = spec.h + Math.sin(this.time * 0.6) * 0.35;
    else if (g.state === 'distracted') c.heading = (spec.search ?? -RIGHT) + (spec.search === undefined ? 1 : 0.5) * Math.sin((this.time - (g.arrived || 0)) * 1.3) * 0.9;
    else if (g.state === 'patrolling') { // on his way back, still outside the picture; he runs in when the line is over
      const u = this.line ? clamp((this.time - this.line.at) / this.patrol) : 0; c.heading = -RIGHT; p.x = mix(spec.x, 8, u); g.mood.set(null);
    }
  }

  face(from, to) { return Math.atan2(to.x - from.x, to.z - from.z); }

  // ---- the line -------------------------------------------------------------------------------

  /** Mithu rehearses the line. */
  thinking(on) { if (on) this.rewind(); this.isThinking = !!on; if (on) this.isActing = false; }

  /** The player is performing the line: the thief whispers it to Mithu. */
  acting(on) { if (on) this.rewind(); this.isActing = !!on && !this.line; if (on) this.isThinking = false; }

  /** After an ending, everybody goes back to the start. */
  rewind() { if (!this.ending) return; this.settle?.(); this.line = this.ending = null; this.guards.forEach((g) => this.setGuard(g, g.spec.state || 'asleep', true)); this.home(); }

  /** Page pixels just above the head of 'parrot', 'thief', 'meera', 'guard' or 'noble'. seen is false when that point is off the picture. */
  at(kind) {
    const c = { thief: this.thief, meera: this.partner, partner: this.partner, guard: (this.guards.find((g) => g.state === 'awake') || this.guards[0])?.c, noble: this.noble?.c }[kind] || this.cast.find((x) => x.spec.who === kind)?.c;
    if (!c && kind !== 'parrot') return null;
    const v = kind === 'parrot' ? this.mithu.bird.crown(new THREE.Vector3()) : c.at('head', new THREE.Vector3(), 0, 0.42, 0);
    v.project(this.camera); const b = this.canvas.getBoundingClientRect();
    return { x: b.left + (v.x + 1) / 2 * b.width, y: b.top + (1 - v.y) / 2 * b.height, seen: Math.abs(v.x) < 1 && Math.abs(v.y) < 1 && (c ? c.group.visible : this.mithu.bird.root.visible) };
  }

  startLine(durationS) {
    this.settle?.();
    this.isThinking = this.isActing = false; this.ending = null; this.home();
    this.line = { at: this.time, duration: durationS, state: 'silence', level: 0, u: 0, f: 0, heard: performance.now() };
  }

  update({ t, duration, state, level }) {
    if (!this.line) this.startLine(duration);
    const wait = this.L.delay || 0, f = clamp(t / (duration || 1));
    Object.assign(this.line, { state, level, f, u: ease(clamp((f - wait) / (1 - wait)) * 0.94 + 0.03 * f), heard: performance.now() });
  }

  finish(outcome) {
    this.settle?.();
    const win = outcome === 'success' && BEATS[this.id]?.win, seconds = win?.secs || ((this.stage?.seconds || { success: 2, caught: 2.9, retry: 3.4 })[outcome] ?? 1);
    const bird = this.mithu.pos.x;
    const from = [this.thief, this.partner].map((c) => c.group.position.clone());
    this.isThinking = this.isActing = false;
    this.ending = { outcome, at: performance.now(), seconds, from };
    if (this.line) this.line.state = 'silence';
    if (win) this.script.play(win.beat);
    if (outcome === 'caught' && !this.guards.some((g) => g.state === 'awake')) {
      const near = [...this.guards].sort((a, b) => Math.abs(a.c.group.position.x - bird) - Math.abs(b.c.group.position.x - bird))[0];
      if (near) this.setGuard(near, 'awake');
    }
    return new Promise((resolve) => {
      const timer = setTimeout(() => this.settle?.(), seconds * 1000); // a timer, so a hidden tab still finishes
      this.settle = () => { clearTimeout(timer); this.settle = null; try { if (this.ending) { this.ending.at = -Infinity; this.script.rush(); this.pose(1); } } catch (e) { console.error(e); } resolve(); }; // whatever happens here, the story goes on
    });
  }

  /** Ending animation at progress u, 0 to 1. */
  pose(u) {
    const { outcome, from } = this.ending, T = this.thief, P = this.partner;
    this.endAt = u;
    if (this.stage) { this.stage.end(this, u, outcome, from); return; }
    if (outcome === 'success') { T.pose = P.pose = 'crouch'; // the rest is in world/beats.js
    } else if (outcome === 'caught') {
      T.pose = u < 0.45 ? 'startled' : 'caught';
      T.group.position.x = from[0].x - 0.45 * ease(u / 0.2);
      const g = this.guards.find((x) => x.state === 'awake');
      if (g) T.heading = this.face(T.group.position, g.c.group.position);
    } else {
      T.pose = 'crouch'; T.heading = RIGHT - 0.35; // Mithu covers for himself on a ring, see mithu.js
    }
  }

  // ---- drawing --------------------------------------------------------------------------------

  resize() {
    const w = this.canvas.clientWidth || 1, h = this.canvas.clientHeight || 1;
    this.size = [w, h];
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    const top = Math.min(TOP_PX, h * 0.12), bottom = h * (1 - HUD);
    this.room = { w, h: bottom - top };
    this.camera.setViewOffset(w, h, 0, Math.round(h / 2 - (top + bottom) / 2), w, h); // centre the action above the panel
    this.tight = this.room.w / this.room.h < 1.35;
    this.eye = null;
  }

  aim(dt) {
    const { L } = this, [cx, wide, high] = L.view, [w, h] = this.tight ? L.small : [wide, high];
    const tan = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
    const goal = this.isThinking || this.line?.state === 'whisper' ? 1 : 0, talk = this.isActing && !this.calm ? 1 : 0;
    this.near += (talk - this.near) * (1 - Math.exp(-dt * 3));
    const near2 = ease(this.near);
    this.push += (goal - this.push) * (1 - Math.exp(-dt * 1.8));
    const zoom = this.calm ? 1 : 1 - 0.07 * this.push;
    const wideShot = Math.max(w / this.room.w, h / this.room.h), twoShot = Math.max(1.7 / this.room.w, 1.6 / this.room.h);
    const distance = mix(wideShot * zoom, twoShot, near2) * this.size[1] / (2 * tan) * (1 - 0.3 * this.close);
    // Wide screens show the whole level. Long or narrow ones follow the thief.
    // Outcomes come closer, so that the faces show.
    const e = this.ending, near = !e || this.calm ? 0 : e.outcome === 'success' ? 0 : e.outcome === 'caught' ? ease(this.endAt / 0.3) : L.hoops && this.endAt < 0.62 ? 0.55 : 0, ring = e?.outcome === 'retry';
    this.close += (near - this.close) * (1 - Math.exp(-dt * 7));
    this.reach = this.room.w * tan * distance / this.size[1] + 1.8;
    let x = cx;
    const look = this.script.look();
    if (this.stage && this.tight) x = look ?? this.stage.eye(this);
    else if (L.follow || this.tight) {
      const seen = this.room.w * 2 * tan * distance / this.size[1], lead = seen * 0.2;
      const lo = L.path[0] + seen / 2 - 1.6, hi = Math.max(L.path[1], this.haveli.door.x) + 1.4 - seen / 2;
      const bird = this.line && (!e || e.outcome !== 'success'), me = bird ? this.mithu.pos.x : e?.outcome === 'success' && this.line ? this.partner.group.position.x : this.thief.group.position.x, g = this.guards.find((k) => k.state === 'awake');
      const want = g ? me + clamp((g.c.group.position.x - me) / 2, -seen * 0.36, seen * 0.36) : me + lead; // show both when a guard is up
      x = clamp(want, Math.min(lo, hi), Math.max(lo, hi));
      if (look !== null) x = L.follow ? clamp(look, Math.min(lo, hi), Math.max(lo, hi)) : look;
    }
    if (this.close > 0.001) x = mix(x, ring ? this.mithu.pos.x - 0.4 : L.follow ? this.mithu.pos.x : this.thief.group.position.x + (this.stage ? 0.75 : 0.3), 0.8 * this.close);
    const T = this.thief.group.position; x = mix(x, T.x + 0.24, near2);
    if (!this.calm) x += Math.sin(this.time * 0.22) * 0.07 * (1 - near2);
    this.eye = this.eye === null ? x : this.eye + (x - this.eye) * (1 - Math.exp(-dt * (this.calm ? 40 : 4.5)));
    const pitch = 0.235, yaw = -0.05, y = mix(h * 0.33 + (ring ? 0.5 : -0.24) * this.close, 1.42, near2), z = mix(-0.9, T.z, near2);
    this.camera.position.set(this.eye + Math.sin(yaw) * distance, y + Math.sin(pitch) * distance, z + Math.cos(pitch) * distance);
    this.camera.lookAt(this.eye, y, z);
    this.scene.fog.near = distance + 1.5; this.scene.fog.far = distance + 34;
    this.moon.target.position.set(this.eye, 0, 0);
    this.moon.position.copy(this.moon.target.position).addScaledVector(MOON, -18);
  }

  frame() {
    const now = performance.now(), real = clamp((now - this.clock) / 1000, 0, 0.5), dt = Math.min(0.1, real);
    this.clock = now; this.time += real;
    // Slow graphics card: draw fewer pixels rather than drop frames.
    this.slow = (this.slow ?? 16) * 0.98 + Math.min(real, 0.06) * 20; // one long hitch, such as building a level, does not count
    if (this.slow > 26 && this.renderer.getPixelRatio() > 1.25) { this.renderer.setPixelRatio(Math.max(1.25, this.renderer.getPixelRatio() - 0.25)); this.slow = 16; }
    else if (this.slow > 34 && (this.thrift || 0) < 3) { // still slow: fewer pixels again, then shadows every third frame
      this.thrift = (this.thrift || 0) + 1; this.slow = 16;
      if (this.thrift < 3) this.renderer.setPixelRatio([1, 0.8][this.thrift - 1]); else this.renderer.shadowMap.autoUpdate = false;
    }
    if (this.thrift === 3) this.renderer.shadowMap.needsUpdate = (this.tick = (this.tick || 0) + 1) % 3 === 0;
    if (document.hidden || this.size[0] < 2 || this.size[1] < 2) return; // nobody is looking
    const T = this.thief, line = this.line, end = this.ending;
    if (end) this.pose(clamp((now - end.at) / 1000 / end.seconds));
    else if (this.stage) {
      this.stage.act(this);
    } else { T.pose = this.isActing ? 'chat' : this.L.partnerPose === 'stand' ? 'stand' : 'crouch'; if (!line) T.heading = this.isActing ? 0.95 : this.L.thief?.[2] ?? RIGHT - 0.35; else T.heading = this.face(T.group.position, this.mithu.pos) * 0.6 + (RIGHT - 0.35) * 0.4; } // he hides and watches

    this.guards.forEach((g, i) => { if (!this.script.acts['guard' + i]) this.moveGuard(g, dt); });
    this.script.update();
    this.guards.forEach((g) => { this.gesture(g.c); g.c.update(dt, this.calm); g.mood.update(dt, g.c.at('head', this.tmp ??= new THREE.Vector3(), 0, 0.14, 0), this.calm);
      if (this.L.follow) g.c.group.visible = Math.abs(g.c.group.position.x - (this.eye ?? 0)) < this.reach; }); // skip people far out of view
    this.cast.forEach(({ c }) => { this.gesture(c); c.update(dt, this.calm); }); this.gesture(this.partner);
    T.update(dt, this.calm); this.partner.update(dt, this.calm);
    if (this.noble) { this.noble.c.update(dt, this.calm); this.noble.mood.update(dt, this.noble.c.at('head', this.tmp, 0, 0.14, 0), this.calm); }
    this.mithu.update(this, dt, this.calm);
    if (line && !end) this.ripples.emit(now - line.heard > 400 ? 'silence' : line.state, line.level, this.mithu.beak, dt);
    this.ripples.update(dt);

    const awake = this.guards.find((g) => g.c.lamp.visible);
    if (awake) this.alarm.position.copy(awake.c.lamp.position).add({ x: 0, y: -0.15, z: 0.35 });
    const lit = this.stage?.light?.(this) ?? 1;
    this.alarm.intensity += ((awake ? this.M.alarm * (0.45 + 0.55 * lit) : 0) - this.alarm.intensity) * Math.min(1, dt * 6);
    this.dim += (lit - this.dim) * Math.min(1, dt * (lit < this.dim ? 14 : 5));
    this.glow.dim = this.dim; this.mats.pool.opacity = 0.5 * this.dim; this.mats.bright.color.setScalar(0.3 + 0.7 * this.dim);
    if (this.mist) this.mist.update(this.calm ? 3 : this.time, this.stage.veil(this));
    this.lights.forEach((l, i) => { l.intensity = l.userData.base * this.dim * (this.calm ? 1 : 1 + 0.07 * Math.sin(this.time * 9 + i * 2) + 0.05 * Math.sin(this.time * 17 + i)); });

    this.props?.update();
    if (this.wheels) { const f = this.id === 'time' ? 1 : this.script.unlockAt === null ? 0 : clamp((this.time - this.script.unlockAt) / 0.7); this.dropLock(f); }
    if (this.wheels) for (const r of this.wheels.reels) {
      const u = r.userData;
      u.turn += (u.goal - u.turn) * (1 - Math.exp(-real * (this.calm ? 60 : 3.4)));
      r.rotation.x = LOCK_ZERO + u.turn * (Math.PI / 5) * LOCK_DIR;
    }
    this.aim(real);
    const px = this.size[1] * this.renderer.getPixelRatio() / (2 * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)));
    this.glow.update(this.time, px); this.dust.update(this.time, px);
    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    cancelAnimationFrame(this.raf); this.watch.disconnect(); this.clear(); this.mithu.dispose(); this.ripples.dispose();
    const { map, ...mats } = this.mats;
    for (const x of [...Object.values(map), ...Object.values(mats), ...Object.values(this.marks)]) x.dispose();
    this.moon.shadow.map?.dispose(); this.renderer.dispose();
  }
}

// Where "0" faces the player on a wheel, and which way the numbers climb.
const LOCK_ZERO = 0.38, LOCK_DIR = 1;
