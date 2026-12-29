// Where Mithu goes and how he behaves: he carries the line across the room while the thief stays hidden.
import * as THREE from 'three';
import { Parrot } from './parrot.js';

const { Vector3 } = THREE;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
const mix = (a, b, t) => a + (b - a) * t;
const VOICE = new Set(['whisper', 'normal', 'shout', 'laugh', 'cry', 'sigh', 'cough']);
const SWAY = { shout: 0.14, cry: -0.16, sigh: -0.14, laugh: 0.05 };

export class Mithu {
  constructor(scene) {
    this.bird = new Parrot(scene, 1.2); this.key = null; this.leg = null; this.to = new Vector3(); this.side = 1; this.sway = 0; this.shed = false; this.beak = new Vector3();
  }
  get pos() { return this.bird.pos; }

  /** Back on the thief's shoulder, at once. */
  home(w) {
    this.key = null; this.shed = false; this.sway = 0; this.fresh = true; this.bird.drops.forEach((d) => { d.age = 99; });
    this.bird.dark = this.bird.glint = this.bird.wantAir = this.bird.air = 0; this.side = 0; this.w = w;
  }

  /** A shoulder of c, on the camera's side. */
  shoulder(c) {
    this.on = c; const r = c.group.rotation.y, s = Math.sin(r); // changes sides only when c has clearly turned round
    if (!this.side || Math.abs(s) > 0.3) this.side = s > 0 ? -1 : 1;
    c.at(this.side > 0 ? 'armL' : 'armR', this.to, 0, 0.055, 0);
    return r;
  }
  hand(c, s) { this.on = c; c.at('hand' + s, this.to, 0, 0, 0); this.to.y += 0.035; return c.group.rotation.y; }

  /** Stay at `to`; a new key means flying there first. */
  rest(key, heading, { air = 0, dur } = {}) {
    const w = this.w, b = this.bird;
    if (this.fresh) { this.key = key; this.leg = null; this.fresh = false; b.place(this.to, heading); b.wantAir = air; return true; }
    if (key !== this.key) { const d = b.pos.distanceTo(this.to); this.key = key; this.leg = { from: b.pos.clone(), at: w.time, d, dur: dur || clamp(d * 0.34, 0.28, 1.3) }; }
    const L = this.leg, u = !L || w.ending?.at === -Infinity ? 1 : clamp((w.time - L.at) / L.dur), e = ease(u), px = b.pos.x, pz = b.pos.z;
    if (u >= 1) { this.leg = null; b.pos.copy(this.to); b.heading = heading; b.wantAir = air; return true; }
    b.pos.lerpVectors(L.from, this.to, e); b.pos.y += Math.sin(e * Math.PI) * Math.min(0.35, L.d * 0.22);
    const dx = b.pos.x - px, dz = b.pos.z - pz;
    if (L.d > 0.5 && u < 0.8) { if (Math.hypot(dx, dz) > 0.002) b.heading = Math.atan2(dx, dz + Math.abs(dx) * 0.25); } else b.heading = heading;
    b.wantAir = L.d > 0.3 && u < 0.86 ? 1 : air;
    return false;
  }

  /** Where the line has carried him: u from the thief (0) to Meera (1). */
  route(w, u) {
    const { L, line } = w, to = this.to, P = w.partner;
    this.shoulder(P); const ex = to.x, ey = to.y, ez = to.z, side = this.side;
    this.side = 0; this.shoulder(w.thief); let sx = to.x, sy = to.y, sz = to.z; this.side = side;
    if (L.decoy) { // first out to the far corner, to call the guard away
      const [fx, fy, fz] = L.decoy, k = ease(line.f / (L.delay * 0.62));
      if (u <= 0.02 || line.f < L.delay) { to.set(mix(sx, fx, k), mix(sy, fy, k) + Math.sin(k * Math.PI) * Math.min(1.1, Math.abs(fx - sx) * 0.15), mix(sz, fz, k)); return k < 0.95 ? Math.sign(fx - sx) * (Math.PI / 2 - 0.7) : fx > sx ? -0.6 : 0.75; }
      [sx, sy, sz] = L.decoy;
    }
    const all = Math.abs(ex - sx) || 1, a = u * all, up = ease(a / Math.min(1.1, all * 0.35)) * ease((all - a) / Math.min(1.1, all * 0.35)), k = ease(u);
    to.set(mix(sx, ex, u), mix(mix(sy, ey, k), Math.max(L.height || 2.02, 0), up), mix(mix(sz, ez, k), -0.15, up * 0.8));
    return (ex < sx ? -1 : 1) * (Math.PI / 2 - 0.3);
  }

  update(w, dt, calm) {
    const b = this.bird, T = w.thief, P = w.partner, { L, line, ending: end } = w, u = w.endAt, now = performance.now(), hoop = L.hoops?.length ? L.hoops.reduce((p, q) => (Math.abs(q[0] - (this.at0 ?? b.pos.x)) < Math.abs(p[0] - (this.at0 ?? b.pos.x)) ? q : p)) : null;
    const id = w.id, sit = () => { this.to.set(hoop[0], hoop[1] - 0.255, hoop[2]); };
    let dark = 0; this.w = w; b.level = 0; this.on = null; const order = w.script.bird;
    if (!end) this.at0 = undefined;
    if (order) this.follow(w, order, hoop, sit);
    else if (end) {
      this.at0 ??= b.pos.x;
      const quiet = !w.stage;
      if (end.outcome === 'success') {
        const mate = quiet ? P : T; b.pose = 'idle';
        if (L.perch) { sit(); this.rest('hoop', L.gaze ?? 0.3); b.pose = 'proud'; }
        else { const there = this.rest(quiet ? 'meera' : 'thief', this.shoulder(mate)); if (there && u < 0.6) b.pose = 'proud'; }
      } else if (end.outcome === 'caught') {
        if (!this.shed) { this.shed = true; b.shed(6); }
        T.at('head', this.to, 0, 0, 0); const t = calm ? 0 : w.time; // flaps about above the thief
        this.to.x += 0.32 + 0.12 * Math.sin(t * 3.1); this.to.y += 0.34 + 0.05 * Math.sin(t * 5.3); this.to.z += 0.12;
        if (L.follow) { const g = w.guards.find((x) => x.c.lamp.visible); if (g) { g.c.at('head', this.to, 0, 0, 0); this.to.x -= 0.7; this.to.y += 0.45; this.to.z += 0.2; } } // here nobody but the guard is near
        if (this.rest('fright', 0.6 + 0.5 * Math.sin(t * 2.3), { air: 1, dur: clamp(b.pos.distanceTo(this.to) * 0.2, 0.35, 1.15) }) && !calm && Math.random() < dt * 3) b.shed(1);
        b.pose = 'fright';
      } else if (hoop && u < 0.64) { sit(); b.pose = this.rest('hoop', 0.25, { dur: 0.6 }) ? 'freeze' : 'idle'; dark = id === 'ghost' && u < 0.2 ? 1 : 0; }
      else { const h = this.shoulder(T); this.rest('thief', h, { dur: 0.9 }); b.pose = !hoop && u < 0.6 ? 'freeze' : 'ashamed'; }
    } else if (line) {
      const s = now - line.heard > 400 ? 'silence' : line.state === 'unclear' ? 'normal' : line.state;
      b.level = VOICE.has(s) ? 0.35 + 0.65 * clamp(line.level ?? 0.5) : 0; b.pose = VOICE.has(s) ? s : 'idle';
      this.sway += (((SWAY[s] || 0) + (s === 'laugh' && !calm ? 0.07 * Math.abs(Math.sin(w.time * 9)) : 0)) - this.sway) * (1 - Math.exp(-dt * 6));
      if (id === 'ghost') { sit(); if (this.key !== 'hoop') this.fresh = true; this.rest('hoop', -1.05); if (b.pose === 'idle') b.pose = 'haunt'; dark = 1; }
      else if (L.perch) { sit(); this.rest('hoop', L.gaze ?? 0.3); dark = L.perch === 'dark' ? 1 : 0; }
      else if (w.stage) this.company(w);
      else if (line.u > 0.985) { const h = this.shoulder(P); this.rest('meera', h); }
      else {
        const h = this.route(w, line.u); this.on = null; const y = this.sway * clamp(line.u * 8) * clamp((1 - line.u) * 8); this.to.y += y + (calm ? 0 : 0.03 * Math.sin(w.time * 2.3) * clamp(line.u * 8));
        this.rest('line', h, { air: line.u > 0.01 || L.decoy ? 1 : 0, dur: 0.3 });
        if (this.leg) { b.wantAir = 1; b.heading = h; }
      }
    } else if (w.isActing) { // face to face on the thief's raised hand
      const h = this.hand(T, 'R'); this.to.x += 0.04; this.rest('hand', h + Math.PI + 0.5); b.pose = 'listen';
    } else if (w.isThinking) {
      if (id === 'ghost') { sit(); this.rest('hoop', -1.05); dark = 1; } else if (L.perch) { sit(); this.rest('hoop', L.gaze ?? 0.3); } else if (w.stage) this.company(w); else this.rest('thief', this.shoulder(T));
      b.pose = 'rehearse';
    } else { if (L.perch) { sit(); this.rest('hoop', L.gaze ?? 0.3); } else if (w.stage && id !== 'ghost') this.company(w); else this.rest('thief', this.shoulder(T)); b.pose = 'idle'; }
    if (b.pose === 'idle' && w.since?.('amused') < 2.5 && !end) b.pose = 'proud';
    if (w.talking?.who === 'mithu' && (!line || end)) { b.pose = { whisper: 'whisper', shout: 'shout' }[w.talking.feel] || 'normal'; b.level = 0.5 + 0.3 * Math.sin(w.time * 11) * Math.sin(w.time * 4.3); }
    b.dark = dark * 0.86; b.glint = dark;
    b.root.visible = order?.to !== 'away' && !(this.on && !this.leg && !this.on.group.visible); // he leaves on somebody's shoulder
    b.size = w.tight ? 1.4 : 1.2; b.root.scale.setScalar(b.size); // still easy to see on a phone
    b.update(dt, calm); b.mouth(this.beak);
  }

  /** The story tells him where to go: see beats.js. */
  follow(w, { to, at, flight, key }, hoop, sit) {
    const b = this.bird; b.pose = 'idle';
    if (to === 'away') return;
    if (to === 'hoop' && hoop) { sit(); if (this.rest(this.key === 'hoop' ? 'hoop' : key, w.L.gaze ?? (w.id === 'ghost' ? -1.05 : 0.3), { dur: flight })) this.key = 'hoop'; b.dark = 0; return; }
    if (Array.isArray(to)) { // one stop after another
      let age = w.time - at, i = 0; while (i < to.length - 1 && age > to[i][4]) age -= to[i++][4];
      const [x, y, z, h] = to[i]; this.to.set(x, y, z); this.rest(key + i, h, { air: 1, dur: 0.75 }); b.wantAir = 1; return;
    }
    const c = to === 'meera' ? w.partner : w.thief, seat = 'on ' + to, h = this.shoulder(c); this.rest(seat, h, { dur: flight });
  }

  /** At the party he sits with the disguised thief. */
  company(w) {
    this.hand(w.thief, 'R'); const n = (w.noble || w.guards[0] || w.cast[0]).c.group.position; // held out for all to admire
    this.rest('show', Math.atan2(n.x - this.to.x, n.z - this.to.z) - (w.noble ? 0.35 : 0.55));
  }
  dispose() { this.bird.dispose(); }
}
