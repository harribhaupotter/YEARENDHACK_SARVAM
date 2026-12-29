// What people do while the story is told. Every line of a scene can move people, the parrot, the doors and a few props, and whatever a
// line leaves behind is where the next line starts. So nobody jumps back to a hiding place after the scene is won.
//
// BEATS[scene].talk[n] and .after[n] belong to line n of the story, .wrong[n] to the answer to a wrong choice, .win to the moment of success.
// A beat is a list of steps. t: seconds into the line. Who: meera, thief, guard0, guard1, cast0. For each of them:
//   at: starts here at once. to: floor points to walk through. secs: how long that takes. walk: pose on the way. pose, h: pose and heading at
//   the end (h may be somebody to look at). gone: out of sight on arrival. mood: the sign above a guard. lamp: a guard's lantern.
// bird: 'thief', 'meera' or 'hoop' to sit there, or a list of [x, y, z, heading, seconds] to visit. eye: who or where a narrow screen looks.
// door: [how far, seconds, which door]. lamp, paper: who holds it. unlock: the lock falls off.
import * as THREE from 'three';

const RIGHT = Math.PI / 2;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
const face = (a, b) => Math.atan2(b.x - a.x, b.z - a.z);

/** Puts c at share v of the way along a list of floor points, facing along it. */
export function walk(c, pts, v) {
  const len = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1])), all = len.reduce((a, b) => a + b, 0);
  if (!all) { c.group.position.set(pts[0][0], 0, pts[0][1]); return; }
  let d = clamp(v) * all, i = 0;
  while (i < len.length - 1 && d > len[i]) d -= len[i++];
  const [a, b] = [pts[i], pts[i + 1]], t = len[i] ? Math.min(1, d / len[i]) : 1;
  c.group.position.set(a[0] + (b[0] - a[0]) * t, 0, a[1] + (b[1] - a[1]) * t);
  if (v > 0 && v < 1 && len[i] > 0.01) c.heading = Math.atan2(b[0] - a[0], b[1] - a[1]);
}

/** Both of them in an open door, looking back in. Then through it. */
const doorway = (x, more = {}) => ({ meera: { to: [[x - 0.4, -1.75], [x - 0.36, -2.2]], h: 0.2, ...more }, thief: { to: [[x + 0.4, -1.65], [x + 0.36, -2.3]], h: -0.2, ...more } });
const through = (x, t) => ({ t, meera: { to: [[x - 0.2, -4.6]], secs: 1.3, gone: true }, thief: { to: [[x + 0.2, -4.6]], secs: 1.6, gone: true } });

export const BEATS = {
  gate: {
    after: [[{ guard0: { pose: 'chat', h: 'thief' } }],
      [{ meera: { to: [[0.55, -1.6], [0.55, -2.2]], walk: 'stand', pose: 'stand', h: 'thief', secs: 1.9 }, thief: { to: [[0.2, -0.9], [1.25, -1.7], [1.3, -2.15]], walk: 'stand', pose: 'stand', h: 'meera', secs: 2.4 }, eye: 0.9 }]],
  },
  // Two doors and one sleeping guard. Each of them tries a door, and only Mithu can look inside.
  sleeping: {
    talk: [[{ meera: { at: [-0.35, 1.5], to: [[-1.6, 0.5], [-2.25, -1.15]], secs: 3.4, h: 'thief' }, thief: { at: [0.75, 1.6], to: [[2.0, 0.5], [2.85, -1.15]], secs: 3.4, h: 'meera' }, bird: 'thief', eye: 0.3 }],
      [{ bird: [[2.7, 2.0, -1.0, 2.9, 0.9], [3.3, 1.7, -1.75, 3.1, 1.7], [0.3, 2.42, -0.9, -1.4, 0.7], [-2.7, 1.7, -1.75, 3.1, 1.7]], door: [0.4, 0.7, 1], eye: 'bird' }, { t: 2.4, door: [0, 0.6, 1] }, { t: 3.4, door: [0.4, 0.7, 0] }, { t: 5.6, door: [0, 0.6, 0], bird: 'thief' }],
      [{ bird: 'thief', eye: 'thief' }]],
    win: { secs: 3.6, beat: [{ meera: { pose: 'stand', h: 'thief' }, bird: 'meera', door: [1, 1.1], eye: 'meera' }, { t: 0.5, thief: { to: [[2.3, 0.35], [-1.2, 0.35], [-2.1, -0.75]], secs: 2.9, h: 'meera' } }, { t: 1.4, meera: { to: [[-2.9, -1.6], [-3.26, -2.2]], secs: 1.4, h: 0.3 } }] },
    after: [[{ ...doorway(-2.9, { secs: 1.2 }), bird: 'meera', eye: -1.8 }], [{ bird: 'thief', eye: -1.8 }, { ...through(-2.9, 2.6), door: [0, 1.4] }]],
  },
  // One pair of feet at a time. Meera crosses, Mithu brings the message, she sends him back, and then the thief crosses.
  corridor: {
    talk: [[{ thief: { at: [-9.9, 0.35], h: RIGHT - 0.35 }, meera: { at: [-8.9, 0.35], to: [[-6, 0.4], [7.6, 0.4], [9.0, -1.0]], secs: 9.5, h: 0.3 }, bird: 'thief', eye: 'meera' }],
      [{ meera: { at: [9.0, -1.0], pose: 'work', h: 0.15 }, eye: 'meera' }], [{ bird: 'thief', eye: 'thief' }]],
    wrong: [[{ meera: { to: [[9.15, -1.45]], secs: 1.2, pose: 'work', h: 3.0 }, eye: 'meera' }, { t: 2, meera: { to: [[9.4, -0.8]], secs: 0.5, pose: 'startled', h: -2.8 } }], [{ meera: { to: [[9.9, -1.5]], secs: 1.4, pose: 'work', h: 2.8 }, eye: 'meera' }, { t: 2.4, meera: { pose: 'startled', h: 2.8 } }]],
    win: { secs: 1.5, beat: [{ meera: { pose: 'stand', h: -0.4 }, bird: 'meera', eye: 'meera' }] },
    after: [[{ meera: { to: [[8.75, -1.3]], secs: 0.8, walk: 'stand', pose: 'work', h: -2.4 }, eye: 'meera' }, { t: 1.2, lamp: 'meera', meera: { pose: 'work', h: -0.1 } }], [{ meera: { pose: 'celebrate', h: 0.1 }, bird: 'meera', eye: 'meera' }],
      [{ meera: { to: [[9.6, -1.2]], secs: 1, pose: 'crouch', h: -1.2 }, bird: 'thief', flight: 2.6, eye: 'bird' }, { t: 2.8, thief: { to: [[7.6, 0.4], [9.0, -0.6]], secs: 6.6, h: 'meera' }, eye: 'thief' }, { t: 9.0, door: [1, 0.8] }, through(10.4, 9.6)]],
  },
  // He shouts at the bush, and the two of them go in behind his back.
  distraction: {
    win: { secs: 3, beat: [{ guard0: { to: [[3.8, -0.2], [3.75, 0.7]], secs: 1.3, walk: 'guard', pose: 'guard', h: 0.5, mood: 'ask' }, meera: { pose: 'stand', h: -0.4 }, bird: 'meera', eye: 'meera' }, { t: 0.8, meera: { to: [[0.75, -0.75], [1.9, -0.75]], secs: 2.1, h: 1.2 }, thief: { to: [[-2.7, -0.4], [0.9, -0.55]], secs: 2.2, h: 1.2 } }] },
    after: [[{ guard0: { pose: 'alert', h: 0.62, mood: 'bang' }, door: [1, 1.2], eye: 3.1 }, { t: 0.9, ...doorway(3.4, { secs: 2.4, h: 0 }) }], [{ bird: 'meera', guard0: { pose: 'alert', h: 0.62, mood: 'bang' }, eye: 3.1 }, { ...through(3.4, 2.4), door: [0, 1.6] }]],
  },
  // The lock falls, the doors swing open, and both of them stand in front of the chest.
  code: {
    win: { secs: 2.2, beat: [{ meera: { pose: 'work', h: 2.5 }, thief: { to: [[-0.2, 0.3], [2.6, -0.5], [2.75, -1.1]], secs: 2, h: -2.8 }, bird: 'meera', eye: 1.6 }] },
    after: [[{ unlock: true, eye: 1.6 }, { t: 0.7, door: [1, 1.5], meera: { to: [[0.8, -1.25]], secs: 0.6, h: 2.2 } }, { t: 2.1, meera: { to: [[1.1, -1.7]], secs: 0.8, pose: 'stand', h: 2.5 }, thief: { to: [[2.75, -1.6]], secs: 0.8, pose: 'stand', h: -2.5 } }],
      [{ meera: { pose: 'stand', h: 'thief' }, thief: { pose: 'stand', h: 'meera' }, bird: 'thief', eye: 1.6 }]],
  },
  // The same room. The guard is still outside: he comes running once Mithu has spoken.
  time: {
    talk: [[{ bird: 'thief', eye: 1.6 }], [{ meera: { pose: 'startled', h: 1.3 }, thief: { pose: 'startled', h: 1.3 }, eye: 1.6 }], [{ bird: 'thief', eye: 1.6 }]],
    win: { secs: 4.4, beat: [{ meera: { to: [[0.6, -0.55], [-2.0, -0.55], [-3.15, -1.75]], secs: 1.7, h: 1.1 }, thief: { to: [[1.8, -0.4], [-2.4, -0.4], [-3.6, -0.9], [-3.95, -1.85]], secs: 2.1, h: 1.1 }, bird: 'meera', eye: 'meera' },
      { t: 1.9, guard0: { at: [7.5, -0.2], to: [[2.9, -0.3]], secs: 1.7, walk: 'guard', pose: 'alert', h: 2.9, mood: 'bang', lamp: true }, eye: 1.4 }] },
    after: [[{ guard0: { to: [[0.4, -0.2]], secs: 1.4, walk: 'guard', pose: 'guard', h: 0.4, mood: 'ask', lamp: true }, eye: 0.6 }, { t: 4, guard0: { to: [[8.5, 0.1]], secs: 2.6, walk: 'guard', gone: true, mood: null, lamp: true } }],
      [{ guard0: { to: [[8.5, 0.1]], secs: 1.6, walk: 'guard', gone: true, mood: null, lamp: true }, eye: 'meera' }, { t: 0.7, meera: { to: [[-2.9, -0.9], [-2.0, -0.6]], secs: 1.1, pose: 'stand', h: 'thief' }, thief: { to: [[-3.5, -0.7], [-3.1, -0.4]], secs: 1.2, pose: 'stand', h: 'meera' } }]],
  },
  // Both of them hide behind the column. Only Mithu flies out to the guard.
  signal: {
    talk: [[{ bird: 'thief', eye: 0.9 }], [{ bird: 'thief', eye: -0.4 }], [{ bird: 'hoop', flight: 1.6, eye: -0.6 }]],
    win: { secs: 3, beat: [{ guard0: { pose: 'guard', h: -2.0 }, door: [1, 0.7], bird: 'hoop', eye: 1.9 }, { t: 0.5, meera: { to: [[3.1, -1.9], [3.1, -4.6]], secs: 1.5, gone: true } }, { t: 1.3, thief: { to: [[2.7, -1.75], [3.2, -2.0], [3.2, -4.6]], secs: 1.7, gone: true } }] },
    after: [[{ guard0: { pose: 'guard', h: -2.0 }, eye: -0.7 }], [{ guard0: { pose: 'guard', h: 0.75, mood: 'ask' }, bird: [[2.2, 2.0, -0.6, 1.6, 1.0], [3.2, 1.6, -4.4, 3.1, 1.2]], eye: 0.6 }, { t: 1.9, door: [0, 0.9], bird: 'away' }]],
  },
  // He leans back, and only then does Meera reach for the cushion.
  party: {
    win: { secs: 2.6, beat: [{ thief: { pose: 'bow', h: 'cast' }, eye: -0.6 }] },
    after: [[{ thief: { pose: 'bow', h: 'cast' }, eye: -0.6 }], [{ thief: { pose: 'chat', h: 'cast' }, meera: { to: [[-2.75, -2.1], [-1.0, -2.02]], secs: 1.7, pose: 'work', h: 1.5 }, eye: -0.9 }, { t: 2.2, paper: 'meera' }, { t: 2.9, meera: { to: [[-2.75, -2.1], [-3.4, -1.85]], secs: 1.7, h: 1.2 } }]],
  },
  merchant: {
    win: { secs: 1.8, beat: [{ cast0: { to: [[2.15, -0.35]], secs: 0.5, walk: 'startled', pose: 'startled', h: -1.0 }, eye: 0.6 }] },
    after: [[{ cast0: { pose: 'chat', h: -0.8 }, eye: 0.9 }, { t: 2.4, cast0: { to: [[3.2, 0.6], [9.5, 0.9]], secs: 3.4, walk: 'stand', gone: true } }],
      [{ cast0: { to: [[9.5, 0.9]], secs: 1.4, walk: 'stand', gone: true }, bird: 'thief', eye: -1.3 }, { t: 0.6, meera: { to: [[-1.6, -0.75], [-0.9, -0.55]], secs: 1.2, pose: 'stand', h: 'thief' }, thief: { to: [[-2.6, -0.7], [-1.9, -0.3]], secs: 1.3, pose: 'stand', h: 'meera' } }]],
  },
  crossing: {
    win: { secs: 1.6, beat: [{ meera: { to: [[3.7, 0.8]], secs: 0.8, h: -0.6 }, thief: { to: [[2.75, 1.0]], secs: 0.8, h: -0.6 }, bird: 'hoop', eye: 2.6 }] },
    after: [[{ guard0: { pose: 'alert', h: -1.2, mood: 'bang' }, guard1: { pose: 'alert', h: -1.2, mood: 'bang' }, eye: 0.6 }, { t: 1.3, guard0: { to: [[-9.5, -0.9]], secs: 2.8, walk: 'guard', gone: true }, guard1: { to: [[-9.5, -0.6]], secs: 3.6, walk: 'guard', gone: true } }],
      [{ guard0: { to: [[-9.5, -0.9]], secs: 1, walk: 'guard', gone: true }, guard1: { to: [[-9.5, -0.6]], secs: 1.4, walk: 'guard', gone: true }, door: [1, 1.1], bird: 'thief', meera: { to: [[4.2, 0.4], [3.95, -1.6]], secs: 1.6, pose: 'stand', h: 0.2, walk: 'stand' }, thief: { to: [[3.9, 0.5], [4.7, -1.4]], secs: 1.9, pose: 'stand', h: -0.4, walk: 'stand' }, eye: 3.6 }, through(4.3, 4.2)]],
  },
  // He runs, he stops, he remembers. The two of them never leave the pillar, and the next scene goes on from here.
  ghost: {
    win: { secs: 2.2, beat: [{ guard0: { pose: 'shiver', h: -1.1, mood: 'bang', lamp: true }, bird: 'hoop', eye: -0.6 }] },
    after: [[{ guard0: { pose: 'shiver', h: -1.1, mood: 'bang', lamp: true }, meera: { pose: 'crouch', h: 1.0 }, thief: { pose: 'crouch', h: 1.0 }, eye: -0.4 }],
      [{ guard0: { to: [[1.6, 0.6], [4.4, 0.5]], secs: 1.7, walk: 'guard', pose: 'guard', h: 1.5, mood: 'bang', lamp: true }, bird: 'thief', eye: 'guard0' }, { t: 2.9, guard0: { pose: 'guard', h: -1.4, mood: 'ask', lamp: true } }],
      [{ guard0: { to: [[1.6, 0.1]], secs: 2.6, walk: 'guard', pose: 'guard', h: 'thief', mood: 'ask', lamp: true }, bird: 'thief', eye: 'guard0' }]],
  },
  truth: {
    talk: [[{ guard0: { at: [1.6, 0.1], to: [[0.3, -0.1]], secs: 1.1, walk: 'guard', pose: 'alert', h: 'thief', mood: 'bang', lamp: true }, thief: { at: [-3.7, -1.88], pose: 'startled', h: 1.1 }, meera: { at: [-2.95, -1.8], pose: 'startled', h: 1.1 }, bird: 'thief', eye: -1.2 }],
      [{ guard0: { pose: 'guard', h: 'meera', lamp: true }, meera: { to: [[-2.75, -0.8], [-1.35, -0.6]], secs: 1.7, walk: 'stand', pose: 'stand', h: 'guard0' }, thief: { to: [[-3.4, -0.8], [-2.3, -0.1]], secs: 1.9, walk: 'stand', pose: 'stand', h: 'guard0' }, eye: -1 }], [{ paper: 'meera', meera: { pose: 'work', h: 'guard0' }, eye: -0.9 }]],
    win: { secs: 1.8, beat: [{ paper: 'meera', meera: { to: [[-0.55, -0.4]], secs: 1.1, walk: 'stand', pose: 'work', h: 'guard0' }, guard0: { pose: 'guard', h: 'meera', lamp: true }, eye: -0.5 }] },
    after: [[{ paper: 'guard0', guard0: { pose: 'guard', h: 'meera', lamp: true }, meera: { pose: 'stand', h: 'guard0' }, eye: -0.4 }],
      [{ door: [1, 1.2], guard0: { pose: 'guard', h: 1.2, lamp: true }, eye: 1.8 }, { t: 1.5, meera: { to: [[-0.3, -1.3], [3.2, -1.5], [3.2, -4.6]], secs: 2.4, walk: 'stand', gone: true }, thief: { to: [[-1.6, 0.6], [2.6, 0.5], [3.4, -1.4], [3.4, -4.6]], secs: 3.4, walk: 'stand', gone: true } }, { t: 3.2, guard0: { to: [[3.3, -1.2], [3.3, -4.6]], secs: 2.4, walk: 'guard', gone: true, lamp: true } }]],
  },
};

/** Plays the beats: takes people over from wherever they are, and keeps them where the beat leaves them. */
export class Beats {
  constructor(w) { this.w = w; this.clear(); }
  clear() { this.acts = {}; this.doors = {}; this.todo = []; this.bird = this.eye = null; this.held = {}; this.unlockAt = null; this.at = 0; }
  who(key) { const w = this.w; return { meera: w.partner, thief: w.thief, cast: w.noble?.c }[key] || (key.startsWith('guard') ? w.guards[+key[5]]?.c : key.startsWith('cast') ? w.cast[+key[4]]?.c : null); }

  play(beat) {
    if (!beat) return;
    this.due(Infinity); this.at = this.w.time; this.todo = [...beat]; this.due(0);
  }
  due(age) { while (this.todo.length && (this.todo[0].t || 0) <= age) this.step(this.todo.shift()); }
  step({ t, bird, eye, door, lamp, paper, unlock, flight, ...people }) {
    const w = this.w, now = w.time;
    if (bird) this.bird = { to: bird, at: now, flight, key: `${typeof bird === 'string' ? bird : 'tour'}${now}` };
    if (eye !== undefined) this.eye = eye;
    if (door) { const i = door[2] ?? w.haveli.main ?? 0; this.doors[i] = { from: w.haveli.turned?.[i] || 0, to: door[0], at: now, secs: door[1] }; }
    if (lamp) this.held.lamp = lamp; if (paper) this.held.paper = paper; if (unlock) this.unlockAt ??= now;
    for (const [key, m] of Object.entries(people)) {
      const c = this.who(key); if (!c) continue;
      if (m.at) { c.group.position.set(m.at[0], 0, m.at[1]); c.group.visible = true; }
      const p = c.group.position, pts = [[p.x, p.z], ...(m.to || [])], len = pts.slice(1).reduce((n, q, i) => n + Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]), 0);
      if (m.gone && !c.group.visible) continue; // already out of sight
      this.acts[key] = { m, c, pts, len, at: now, secs: len > 0.03 ? m.secs || len / 1.7 : 0 };
    }
  }
  /** Seconds until everybody has arrived. */
  busy() {
    const now = this.w.time, last = this.todo.length ? this.todo.at(-1) : null, slow = last ? Math.max(0, ...Object.values(last).map((x) => x?.secs || 0)) : 0;
    return Math.max(0, last ? this.at + (last.t || 0) + slow - now : 0, ...Object.values(this.acts).map((a) => a.at + a.secs - now), this.bird?.flight ? this.bird.at + this.bird.flight - now : 0);
  }
  /** Straight to the end of the beat. */
  rush() { this.due(Infinity); for (const a of [...Object.values(this.acts), ...Object.values(this.doors)]) a.at = -Infinity; }

  /** Before the characters are drawn. */
  update() {
    const w = this.w; this.due(w.time - this.at);
    for (const [i, d] of Object.entries(this.doors)) w.haveli.open(d.from + (d.to - d.from) * ease((w.time - d.at) / d.secs), +i);
    for (const [key, { m, c, pts, len, at, secs }] of Object.entries(this.acts)) {
      const v = secs ? clamp((w.time - at) / secs) : 1, there = v >= 1, g = key.startsWith('guard') ? w.guards[+key[5]] : null;
      if (c.seat !== null) { c.seat = null; c.open = 1; }
      if (len) walk(c, pts, v); else c.group.position.set(pts[0][0], 0, pts[0][1]);
      c.pose = there ? m.pose || (g ? 'guard' : m.walk || 'crouch') : m.walk || (g ? 'guard' : 'crouch');
      if (there && m.h !== undefined) { const q = typeof m.h === 'string' ? this.who(m.h) : null; c.heading = q ? face(c.group.position, q.group.position) : typeof m.h === 'number' ? m.h : c.heading; }
      c.group.visible = !(m.gone && there);
      if (g) { c.lift = 0; c.lamp.visible = !!m.lamp && c.group.visible; if (c.staff) c.staff.visible = c.group.visible; g.mood.set(c.group.visible ? m.mood || null : null); }
    }
  }
  /** Where a narrow screen should look, or null. */
  look() { const e = this.eye, w = this.w; return e == null ? null : typeof e === 'number' ? e : e === 'bird' ? w.mithu.pos.x : this.who(e)?.group.position.x ?? null; }
}

/** The few things people pick up: a lamp with a key under it, a chest full of papers, a paper with a blue seal. */
export class Props {
  constructor(w, L) {
    this.w = w; this.L = L; this.root = new THREE.Group(); this.own = []; w.scene.add(this.root);
    const mat = (o) => { const m = new THREE.MeshStandardMaterial({ roughness: 0.6, ...o }); this.own.push(m); return m; };
    const add = (to, geo, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = true; to.add(o); return o; };
    const group = (to = this.root) => { const g = new THREE.Group(); to.add(g); return g; };
    if (L.lamp) {
      const brass = mat({ color: '#d19a3e', metalness: 0.4, roughness: 0.35, emissive: '#5a3208' }), iron = mat({ color: '#8d97b5', metalness: 0.5, roughness: 0.4, emissive: '#2a3048' }), [x, z] = L.lamp;
      const stand = group(); stand.position.set(x, 0, z);
      add(stand, new THREE.CylinderGeometry(0.17, 0.21, 0.06, 20), brass, 0, 0.03, 0); add(stand, new THREE.CylinderGeometry(0.035, 0.05, 0.7, 12), brass, 0, 0.4, 0); add(stand, new THREE.CylinderGeometry(0.2, 0.12, 0.05, 20), brass, 0, 0.77, 0);
      this.lamp = group(); add(this.lamp, new THREE.SphereGeometry(0.12, 18, 9, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), brass, 0, 0.12, 0);
      const flame = new THREE.MeshBasicMaterial({ color: '#ffd27a' }); this.own.push(flame); add(this.lamp, new THREE.SphereGeometry(0.045, 12, 10).scale(1, 1.9, 1), flame, 0, 0.18, 0).castShadow = false;
      this.key = group(); add(this.key, new THREE.TorusGeometry(0.06, 0.018, 8, 18), iron, 0, 0.09, 0); add(this.key, new THREE.CylinderGeometry(0.016, 0.016, 0.2, 8), iron, 0, -0.06, 0); add(this.key, new THREE.BoxGeometry(0.075, 0.03, 0.02), iron, 0.04, -0.14, 0); add(this.key, new THREE.BoxGeometry(0.055, 0.03, 0.02), iron, 0.03, -0.09, 0);
      this.rest = new THREE.Vector3(x, 0.8, z);
    }
    if (L.chest) {
      const { x } = w.haveli.door, iron = mat({ color: '#6b4a3c' }), band = mat({ color: '#c98f35', metalness: 0.4, roughness: 0.4 }), cream = mat({ color: '#fbeecb', emissive: '#6e5526' }), red = mat({ color: '#b3261e' }), chest = group(); chest.position.set(x, 0, -3.15);
      add(chest, new THREE.BoxGeometry(1.25, 0.55, 0.65), iron, 0, 0.28, 0); for (const s of [-0.45, 0.45]) add(chest, new THREE.BoxGeometry(0.09, 0.57, 0.68), band, s, 0.28, 0);
      const lid = group(chest); lid.position.set(0, 0.56, -0.32); lid.rotation.x = -1.25; add(lid, new THREE.BoxGeometry(1.25, 0.12, 0.65), iron, 0, 0.06, 0.32); for (const s of [-0.45, 0.45]) add(lid, new THREE.BoxGeometry(0.09, 0.14, 0.67), band, s, 0.06, 0.32);
      for (let i = 0; i < 9; i++) { const r = add(chest, new THREE.CylinderGeometry(0.06, 0.06, 0.5, 12), cream, -0.46 + (i % 5) * 0.23 + (i > 4 ? 0.11 : 0), i > 4 ? 0.72 : 0.62, 0.02); r.rotation.set(Math.PI / 2, 0, Math.sin(i * 5) * 0.3); const b = add(chest, new THREE.CylinderGeometry(0.065, 0.065, 0.06, 12), red, r.position.x, r.position.y, 0.05); b.rotation.copy(r.rotation); }
    }
    if (L.paper) {
      const cream = mat({ color: '#fbeecb', emissive: '#5a4520' }), blue = mat({ color: '#2f6bff', emissive: '#123a9a' }); this.paper = group();
      add(this.paper, new THREE.CylinderGeometry(0.05, 0.05, 0.36, 12).rotateZ(Math.PI / 2), cream); add(this.paper, new THREE.CylinderGeometry(0.075, 0.075, 0.03, 16).rotateX(Math.PI / 2), blue, 0, 0, 0.05);
      this.paper.position.set(...L.paper);
    }
  }
  update() {
    const { held } = this.w.script, hold = (o, name, bone, dy) => { const c = this.w.script.who(name); if (!c) return; c.at(bone, o.position, 0, 0, 0.02); o.position.y += dy; o.visible = c.group.visible; };
    if (this.lamp) { if (held.lamp) { hold(this.lamp, held.lamp, 'handL', 0); hold(this.key, held.lamp, 'handR', 0.12); } else { this.lamp.position.copy(this.rest); this.key.position.copy(this.rest); this.key.visible = false; } }
    if (this.paper) { if (held.paper) hold(this.paper, held.paper, held.paper.startsWith('guard') ? 'handL' : 'handR', 0.05); else { this.paper.position.set(...this.L.paper); this.paper.visible = !this.L.hidden; } }
  }
  dispose() { this.w.scene.remove(this.root); this.root.traverse((o) => o.geometry?.dispose()); this.own.forEach((m) => m.dispose()); }
}
