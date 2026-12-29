// (Mithu, the parrot who does all the talking, is in mithu.js.)
// The three scenes with their own story: signal, party and ghost. Each says how people behave while the line
// plays (act), what the guard on duty does (guard), and how a failed try ends (end, with u running from 0 to 1). A success is in beats.js.
import * as THREE from 'three';
import { walk } from './beats.js';

const RIGHT = Math.PI / 2;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
const mix = (a, b, t) => a + (b - a) * t;
const face = (a, b) => Math.atan2(b.x - a.x, b.z - a.z);

const speaks = (w) => w.isThinking || (w.line && !['silence', 'unclear'].includes(w.line.state));

function caught(w, u) {
  const T = w.thief, g = w.guards[0];
  T.pose = u < 0.45 ? 'startled' : 'caught'; T.heading = mix(face(T.group.position, g.c.group.position), 0, 0.35);
}

/** Everybody on a stage without its own story looks at whoever is talking. */
function listen(w, c, rest) { const s = w.speaker(); if (s && s !== c) c.heading = mix(rest, face(c.group.position, s.group.position), 0.75); else c.heading = rest; }

export const STAGES = {
  // People meet and talk. exit: how it ends well. 'open' the gate opens, 'stay' everyone is happy.
  meet: {
    cues: [], seconds: { success: 2.6, caught: 1.6, retry: 1.8 },
    folk(w) { for (const x of w.cast) { x.c.pose = x.spec.pose || 'stand'; listen(w, x.c, x.spec.h); } },
    act(w) { this.folk(w); for (const [c, h] of [[w.thief, w.L.thief[2]], [w.partner, w.L.partner[2]]]) { c.pose = w.L.hide ? 'crouch' : w.isActing && c === w.thief ? 'chat' : 'stand'; listen(w, c, h); } },
    guard(w, g) { const { c, spec } = g; c.lift = 0; c.pose = 'guard'; listen(w, c, spec.h + (w.speaker() ? 0 : 0.2 * Math.sin(w.time * 0.6))); g.mood.set(w.ending && w.ending.outcome !== 'success' ? 'ask' : null); },
    end(w, u, outcome, from) {
      const T = w.thief, P = w.partner, exit = w.L.exit; this.act(w);
      if (outcome !== 'success') { T.pose = w.L.hide ? 'crouch' : 'stand'; return; }
      if (!exit) return;
      if (exit === 'open') w.swing(ease((u - 0.2) / 0.5));
      if (u < 0.95) T.pose = P.pose = exit === 'open' ? 'bow' : 'celebrate';
      if (exit === 'stay') for (const x of w.cast) if (!x.spec.sour && u < 0.95) x.c.pose = 'celebrate';
    },
    eye: (w) => w.L.focus,
  },

  // Mithu shouts from his ring. While the guards look at him, the two of them run. Between shouts they duck behind the bushes. w.dash: { u: how far, on: running }.
  crossing: {
    cues: [], seconds: { success: 3.4, caught: 2.4, retry: 2 },
    act(w) {
      const { u, on } = w.dash, [a, b] = w.L.path;
      for (const [c, back] of [[w.partner, 0], [w.thief, 0.95]]) { c.group.position.x = mix(a, b, u) - back; c.group.position.z = w.L.partner[1] + (back ? 0.2 : 0); c.heading = on ? RIGHT : RIGHT - 0.5; c.pose = on ? 'stand' : 'crouch'; }
    },
    guard(w, g) {
      const { c } = g, loud = w.line?.state === 'shout'; c.lift = loud ? 0.15 : 0; c.pose = 'guard';
      const hunt = w.ending?.outcome === 'caught'; // between shouts he looks over the courtyard, and only finds them if they move
      c.heading = loud ? face(c.group.position, w.mithu.pos) : hunt ? face(c.group.position, w.partner.group.position) : g.spec.h + (w.line ? 0.4 * Math.sin(w.time * 1.1 + g.spec.x) : 0); g.mood.set(loud ? 'bang' : null);
    },
    end(w, u, outcome, from) {
      if (outcome === 'success') { this.act(w); return; }
      w.thief.pose = w.partner.pose = outcome === 'caught' ? (u < 0.5 ? 'startled' : 'caught') : 'crouch';
    },
    eye: (w) => mix(w.L.focus, w.partner.group.position.x, 0.6),
  },

  // A chat under the moon, so that Meera can slip past behind the guard.
  signal: {
    cues: ['look', 'go'], seconds: { success: 5.4, caught: 2.6, retry: 2.2 },
    act(w) {
      const T = w.thief, P = w.partner, [px, pz, ph] = w.L.partner, went = w.since('go');
      T.pose = 'crouch'; T.heading = w.L.thief[2]; // both of them stay out of sight; Mithu does the talking
      if (went < Infinity) { walk(P, [[px, pz], w.L.wait], went / 1.35); P.pose = 'crouch'; if (went > 1.35) P.heading = -0.7; }
      else { P.pose = 'crouch'; P.heading = ph; P.group.position.x = px - (w.calm ? 0 : 0.07 * (1 + Math.sin(w.time * 0.9))); }
    },
    guard(w, g) {
      const { c, spec } = g, end = w.ending?.outcome, look = w.since('look');
      c.lift = 0; c.pose = 'guard';
      if (end === 'caught' || end === 'retry') { const u = w.endAt; c.heading = u < 0.6 ? 1.15 : -1.2; g.mood.set('ask'); return; } // looks round
      g.mood.set(null);
      if (look < Infinity) { c.heading = -2.0 + 0.06 * Math.sin(w.time * 0.7); c.lift = 0.26 * ease(look / 0.6); return; } // the moon is over there
      const glance = Math.sin(w.time * 0.75) > 0.72 ? 1.5 : 0; // checks over his shoulder now and then
      c.heading = spec.h + glance; if (!speaks(w) && !glance && Math.sin(w.time * 0.5) > -0.2) c.pose = 'chat';
    },
    end(w, u, outcome, from) {
      const T = w.thief, P = w.partner, [px, pz, ph] = w.L.partner;
      if (outcome === 'success') { T.pose = P.pose = 'crouch'; return; }
      walk(P, [[from[1].x, from[1].z], [px, pz]], u / 0.3); P.pose = 'crouch'; if (u > 0.3) P.heading = ph;
      if (outcome === 'caught') caught(w, u); else T.pose = 'crouch';
    },
    eye: (w) => (w.since('go') < Infinity && !w.ending ? mix(w.L.focus, w.partner.group.position.x, 0.6) : w.L.focus),
  },

  // A nobleman tells a story; the thief has to be good company.
  party: {
    cues: ['amused', 'suspicious'], seconds: { success: 5.4, caught: 2.7, retry: 2.4 },
    act(w) {
      const T = w.thief, P = w.partner;
      T.pose = w.isActing ? 'chat' : 'work';
      T.heading = face(T.group.position, w.noble.c.group.position) - 0.55; P.pose = 'crouch'; P.heading = w.L.partner[2];
      this.host(w);
    },
    host(w) {
      const { c, mood } = w.noble, happy = w.since('amused'), sour = w.since('suspicious'), end = w.ending?.outcome, u = w.endAt, [, , h] = w.L.noble, thief = face(c.group.position, w.thief.group.position);
      c.lift = 0; c.pose = 'listenSit'; c.heading = h + 0.45 * Math.sin(w.time * 0.45);
      const angry = end === 'caught' || end === 'retry' || (!end && sour < happy);
      mood.set(angry && end !== 'caught' ? 'ask' : null);
      if (angry) { c.heading = thief + 0.2; c.lift = -0.3 * (end ? 1 : ease(sour / 0.5)); }
      else if (end === 'success') { c.heading = u < 0.4 ? thief + 0.35 : RIGHT - 0.7; c.pose = u < 0.16 ? 'laughSit' : u < 0.5 ? 'clapSit' : 'listenSit'; }
      else if (happy < 3.2) { c.heading = thief + 0.4; c.pose = happy < 1.5 ? 'laughSit' : 'clapSit'; }
    },
    guard(w, g, dt) {
      const { c, spec } = g, end = w.ending?.outcome, wary = end === 'retry' || (!end && w.since('suspicious') < w.since('amused')), p = c.group.position, k = 1 - Math.exp(-dt * 3);
      const [x, z] = wary ? spec.step : [spec.x, spec.z];
      p.x += (x - p.x) * k; p.z += (z - p.z) * k; c.pose = 'guard'; c.lift = 0; g.mood.set(wary ? 'ask' : null);
      c.heading = wary ? face(p, w.thief.group.position) + 0.2 : spec.h + 0.35 * Math.sin(w.time * 0.6);
    },
    end(w, u, outcome, from) {
      const T = w.thief, P = w.partner;
      this.host(w); P.pose = 'crouch';
      if (outcome === 'success') { T.pose = 'stand'; return; }
      if (outcome === 'caught') caught(w, u);
      else { T.pose = 'stand'; T.heading = face(T.group.position, w.noble.c.group.position) - 0.4; }
    },
    eye: (w) => w.L.focus,
  },

  // Two thieves, one pillar and a nervous guard.
  ghost: {
    cues: ['shiver'], seconds: { success: 6, caught: 2.6, retry: 2.4 },
    act(w) {
      const T = w.thief, P = w.partner;
      T.pose = w.isActing ? 'chat' : 'crouch';
      T.heading = RIGHT - 0.45; P.pose = 'crouch'; P.heading = RIGHT - 0.6;
    },
    guard(w, g) {
      const { c, spec } = g, end = w.ending?.outcome, n = w.count('shiver'), age = w.since('shiver'), p = c.group.position, u = w.endAt;
      c.lamp.visible = true; c.lift = 0;
      if (end === 'success') { c.pose = 'shiver'; return; }
      if (end) { c.pose = 'alert'; g.mood.set('ask'); c.heading = -RIGHT - 0.15; p.x = mix(g.from ??= p.x, spec.x - 1.5, ease(u / 0.85)); return; } // comes to look
      g.from = null;
      const back = spec.x + Math.min(1, 0.26 * n); p.x += (back - p.x) * 0.06;
      const scared = age < 1.3 + 0.35 * n;
      c.pose = scared ? 'shiver' : 'guard'; g.mood.set(scared ? 'ask' : null);
      c.heading = scared ? -1.15 : -1.1 + 0.55 * Math.sin(w.time * 0.55) * (n ? 1.3 : 1);
    },
    light(w) { // lamps burn lower after every fright
      const n = w.count('shiver'), age = w.since('shiver'), end = w.ending?.outcome;
      if (end === 'success') return 0.3 + 0.9 * ease((w.endAt - 0.16) / 0.16);
      const low = [1, 0.62, 0.4, 0.24][Math.min(3, n)], t = w.time;
      return low * (age < 1.7 && !w.calm ? 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 31) * Math.sin(t * 12.7 + 1)) : 1);
    },
    veil(w) {
      const n = w.count('shiver'), age = w.since('shiver'), howl = w.line && !w.ending && ['laugh', 'cry', 'sigh', 'cough'].includes(w.line.state) ? 0.3 : 0;
      return Math.max(howl, age < 2 ? Math.sin(clamp(age / 2) * Math.PI) * Math.min(1, 0.55 + 0.2 * n) : 0);
    },
    end(w, u, outcome, from) {
      const T = w.thief, P = w.partner;
      if (outcome !== 'success') {
        if (outcome === 'caught') { caught(w, u); P.pose = 'startled'; } else { T.pose = P.pose = 'crouch'; }
        return;
      }
      T.pose = P.pose = 'crouch';
    },
    eye: (w) => w.L.focus,
  },
};

/** Light and air of each scene. */
const night = { hemi: ['#6f8cf0', '#3d2c4a', 1.25], fill: ['#a9b6ff', 1.3], moon: ['#a9c4ff', 6.5], lamp: 7.5, flame: '#ff9a45', alarm: 6, exposure: 1.15, fog: '#141d45', dust: ['#a9c4ff', '#ffc98a'] };
export const MOODS = {
  night,
  court: { ...night, hemi: ['#7fa0ff', '#3a3050', 1.5], moon: ['#b4ccff', 8], lamp: 6, exposure: 1.18, dust: ['#d4ff8a', '#a9c4ff'] },
  party: { ...night, hemi: ['#ffb98c', '#5a2a40', 0.95], fill: ['#ffd2b0', 1.35], moon: ['#9db4ff', 2], lamp: 4.8, flame: '#ff9c4a', exposure: 1.1, dust: ['#ffd98a', '#ff9f5a'] },
  sunset: { ...night, hemi: ['#ffb48a', '#6a3a3e', 1.25], fill: ['#ffc49a', 1.5], moon: ['#ff9a58', 3.6], lamp: 3, exposure: 1.05, fog: '#9a5048', dust: ['#ffd98a', '#ffb070'] },
  dawn: { ...night, hemi: ['#ffe6c4', '#8a6450', 1.5], fill: ['#fff0d8', 1.7], moon: ['#ffd79a', 4.2], lamp: 1.5, exposure: 1.05, fog: '#dcae88', dust: ['#fff0b8', '#ffe0a0'] },
  fire: { ...night, hemi: ['#d99a78', '#4a2a30', 1.05], fill: ['#ffcfa8', 1.2], moon: ['#9db4ff', 2.4], lamp: 7, flame: '#ff8a3c', dust: ['#ffb870', '#ff9f5a'] },
  dark: { ...night, hemi: ['#5a7ad8', '#2a2648', 1.0], fill: ['#8aa4f0', 0.85], lamp: 3, exposure: 1.05 },
  ghost: { ...night, hemi: ['#3f6fd0', '#16264e', 0.8], fill: ['#6f98f0', 0.55], moon: ['#8db6ff', 5.5], lamp: 1.5, alarm: 7, exposure: 0.95, fog: '#0c1838', dust: ['#8fc0ff', '#bfe0ff'] },
  relit: { ...night, hemi: ['#4a74d8', '#22284e', 1.0], fill: ['#86a4f4', 0.85], moon: ['#96baff', 6], lamp: 4, exposure: 1.05, fog: '#0f1b3e' },
};
