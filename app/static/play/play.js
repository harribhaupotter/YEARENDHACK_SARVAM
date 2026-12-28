// Chupke. One story in 16 scenes. The server writes Mithu's line and judges the clip; the 3D world reacts to it.
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.flat().filter((k) => k != null && k !== false)); return e; };
let S, L, H, lang = localStorage.getItem('chupke-tongue') || 'hindi', at = -1, world, code, tries, sound, mithu, run = 0; // run: a new number stops whatever was playing
const won = new Set(), night = [], first = new Map(); // night: every line sent in this game. first: was the first try in a scene right?
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms)), mixed = (list) => list.map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);

async function api(path, body, root = '/api/chupke') {
  const r = await fetch(root + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong on the server. Look at its terminal window.');
  return data;
}

function panel(...kids) { const p = $('#panel'); p.replaceChildren(...kids.filter(Boolean)); p.scrollTop = 0; p.querySelector('.go')?.focus({ preventScroll: true }); }
const button = (text, onclick, cls = '') => el('button', { type: 'button', textContent: text, onclick, className: cls });
const row = (...kids) => el('div', { className: 'row' }, ...kids);
const text = (cls, t) => el('p', { className: cls, textContent: t });
const file = window.chupkeClip || ((path) => path); // the recorded website keeps its clips somewhere else (recorded.js)
const scene = () => L.scenes[at], mark = (good) => { if (!first.has(at)) first.set(at, good); };

function speak(k) {
  lang = S.languages[k] ? k : Object.keys(S.languages)[0]; L = S.languages[lang];
  document.documentElement.lang = L.code; $('#tongue').textContent = L.name;
}

function steps() {
  $('#tongue').hidden = at < 0;
  $('#steps').replaceChildren(...(at < 0 ? [] : L.scenes.map((s, i) => {
    const b = button(won.has(s.id) ? '✓' : i + 1, () => open(i), won.has(s.id) ? 'done' : ''); b.setAttribute('aria-label', `${i + 1}. ${s.place}`); b.title = s.place;
    if (i === at) b.setAttribute('aria-current', 'step'); return b;
  })));
  $('#steps [aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
}

function stage() { const s = L.scenes[Math.max(0, at)]; world?.setLevel(s.id); if (s.limit) world?.setPatrol(s.limit); }

// The first screen: a language and the story in that language.
function start() {
  stop(); at = -1; steps(); stage();
  const langs = el('div', { id: 'langs' }, ...Object.entries(S.languages).map(([k, x]) => {
    const b = button(x.name, () => { speak(k); localStorage.setItem('chupke-tongue', k); start(); $('#langs [aria-pressed=true]').focus(); }); b.lang = x.code; b.setAttribute('aria-pressed', k === lang); return b;
  }));
  const play = async () => { won.clear(); first.clear(); night.length = 0; mithu = (await api(`/voice/${lang}`).catch(() => ({}))).voice; open(0); };
  panel(text('line', L.intro), langs, row(button(L.ui.play, play, 'go'), voiceSwitch()), !S.live && text('note', 'Add SARVAM_API_KEY to .env and restart to hear the voices.'), S.recorded && text('note', 'Every voice here was recorded from Sarvam’s models, mistakes included. If Mithu slips, that really happened. Turn your sound on.'));
  if (listening) $('#panel .go').replaceWith(button(W().only, () => ear(null, null), 'go'));
}

function open(i) {
  stop(); at = i; tries = 1; code = S.code || String(1000 + Math.floor(Math.random() * 9000)); steps(); stage(); ahead();
  const s = scene(), talk = () => converse('talk', null, challenge);
  if (s.act == null) talk(); else panel(text('place', `${s.act + 1} / ${L.acts.length}`), text('act', L.acts[s.act]), row(button(L.ui.next, talk, 'go')));
}

// ---- the people who talk ----
// Their lines are spoken by Sarvam's voices. Text always comes first: without a voice, the story still works.
let voices = localStorage.getItem('chupke-voices') !== 'off', broken = 0, queue = 0;
const clips = new Map();
const lineUrl = (id, part, n) => `/api/chupke/say/${lang}/${id}/${part}/${n}?mithu=${mithu || ''}`;
function clip(url) {
  if (!clips.has(url)) clips.set(url, broken > 2 || !S.live ? Promise.resolve(null) : fetch(url).then((r) => (r.ok ? r.blob() : Promise.reject(r.status))).then((b) => { broken = 0; return URL.createObjectURL(b); }).catch(() => { broken++; return null; }));
  return clips.get(url);
}
/** Gets the next lines ready, one at a time. */
async function ahead() {
  const mine = ++queue, i = at, want = [[i, 'talk'], [i, 'after'], [i + 1, 'talk']];
  for (const [k, part] of want) for (let n = 0; n < (L.scenes[k]?.[part].length || 0); n++) { if (mine !== queue || !voices) return; await clip(lineUrl(L.scenes[k].id, part, n)); }
}
function voiceSwitch() {
  const b = button('', () => { voices = !voices; localStorage.setItem('chupke-voices', voices ? 'on' : 'off'); draw(); if (voices) { if (at >= 0) ahead(); } else sound?.pause(); }, 'small'), draw = () => { b.textContent = `${voices ? '🔊' : '🔇'} ${L.ui.voices}`; b.setAttribute('aria-pressed', voices); };
  draw(); return b;
}
const person = (who) => ({ mithu: L.ui.mithu, meera: L.ui.meera, guard: L.ui.guard, zamindar: L.ui.noble })[who] || L.cast[who] || '';

/** Plays the lines of one part, then calls then(). only: the number of a single line. */
function converse(part, only, then) {
  const s = scene(), mine = run, lines = s[part].map((x, n) => ({ ...x, n })).filter((x) => only == null || x.n === only); let i = -1;
  async function next() {
    if (mine !== run) return;
    sound?.pause(); sound = null;
    if (++i >= lines.length) { world?.talk?.(null); then(); return; }
    const x = lines[i], me = i, here = () => mine === run && me === i;
    world?.talk?.(x.who, x.feel);
    panel(x.who === 'n' ? text('place', s.place) : text(`who ${x.who}`, person(x.who)), text(x.who === 'n' ? 'tale' : 'tale spoken', x.text), row(button(L.ui.next, next, 'go'), voiceSwitch()));
    const url = voices && await clip(lineUrl(s.id, part, x.n));
    if (!url || !here() || !voices) return;
    const a = sound = new Audio(url); a.onended = () => setTimeout(() => { if (here() && voices) next(); }, 450);
    a.play().catch(() => {}); // no sound allowed: the text stays, and the button goes on
  }
  next();
}

// ---- what the player does ----
const KINDS = { ways: choose, feel: choose, words: pick, dial: () => send(scene().choices[0]), order: arrange, moment: () => send(scene().choices[0]), direct };
function challenge() { stop(); stage(); KINDS[scene().kind](); }

const fill = (t) => t.replace('{code}', [...code].join(' '));
const goal = (s) => el('div', {}, text('see', s.see), text('do', s.do));

// What the voice will do, shown the way it will sound. The way is written once for sentences that share it.
function card(c) {
  const out = []; let now;
  if (c.pace) out.push(el('span', { className: 'way pace', textContent: L.ways[c.pace] }));
  for (const s of c.steps) {
    if (s.text == null) { out.push(el('span', { className: 'way sound', textContent: L.ways[s.way] })); continue; }
    if (s.way !== now) out.push(el('span', { className: 'way ' + s.way, textContent: L.ways[s.way] })); // a sound does not end a way of speaking
    now = s.way; out.push(el('span', { className: 'words ' + s.way, textContent: fill(s.text) }));
  }
  return out;
}

function choose() {
  const s = scene(), list = el('div', { className: 'choices', role: 'group' }, ...mixed(s.choices).map((c) => el('button', { type: 'button', onclick: () => send(c) }, ...card(c)))); list.setAttribute('aria-label', L.ui.ask);
  panel(goal(s), list);
}

// The words are the choice. Only the right ones are worth a clip.
function pick() {
  const s = scene(), right = s.choices[0].steps.map((x) => x.text).join(' ');
  const no = (k) => () => { mark(false); converse('wrong', k, challenge); };
  panel(goal(s), el('div', { className: 'choices', role: 'group' }, ...mixed([[right, () => send(s.choices[0])], ...s.others.map((t, k) => [t, no(k)])]).map(([t, go]) => el('button', { type: 'button', onclick: go }, el('span', { className: 'words', textContent: t })))));
}

// Four sentences, in the order they are tapped. Tapping one again takes it back.
function arrange() {
  const s = scene(), right = s.choices[0].steps.map((x) => x.text), picked = [];
  const list = el('div', { className: 'order', role: 'group' }, ...mixed(right).map((t) => {
    const b = el('button', { type: 'button', onclick: () => { const i = picked.indexOf(t); if (i < 0) picked.push(t); else picked.splice(i, 1); draw(); } }, el('i'), el('span', { textContent: t })); b.t = t; return b;
  }));
  const ok = button(L.ui.next, () => { if (picked.every((t, i) => t === right[i])) send(s.choices[0]); else { mark(false); converse('wrong', 0, challenge); } }, 'go');
  const draw = () => { for (const b of list.children) { const i = picked.indexOf(b.t); b.firstChild.textContent = i < 0 ? '' : i + 1; b.setAttribute('aria-pressed', i >= 0); } ok.disabled = picked.length < right.length; };
  draw(); panel(goal(s), list, row(ok));
}

// The last scene: the player directs every sentence, and may put a laugh in front.
function direct() {
  const s = scene(), said = s.choices[0].steps.map((x) => x.text), ways = said.map(() => null); let laugh = false;
  const ok = button(L.ui.play, () => send({ id: 0, pace: null, steps: [...(laugh ? [{ way: 'laugh', text: null }] : []), ...said.map((t, i) => ({ way: ways[i], text: t }))] }, [...(laugh ? ['laugh'] : []), ...ways].join(' ')), 'go'); ok.disabled = true;
  const one = (t, i) => {
    const chips = ['normal', 'happy', 'sad', 'angry', 'whisper', 'shout'].map((k) => { const b = button(L.ways[k], () => { ways[i] = k; chips.forEach((c) => c.setAttribute('aria-pressed', c === b)); words.className = 'words ' + k; ok.disabled = ways.includes(null); }, `chip ${k}`); b.setAttribute('aria-pressed', false); return b; }), words = el('p', { className: 'words', textContent: t });
    return el('div', { role: 'group', className: 'direct' }, words, row(...chips));
  };
  const joy = button(L.ways.laugh, () => { laugh = !laugh; joy.setAttribute('aria-pressed', laugh); }, 'chip sound'); joy.setAttribute('aria-pressed', false);
  panel(goal(s), ...said.map(one), row(ok, joy));
}

const words = (parts) => el('p', { className: 'said' }, ...parts.flatMap((p) => [el('span', { textContent: p.text, className: p.asked || p.way }), ' ']));

// ---- sending Mithu ----
async function send(c, ways) {
  stop(); stage();
  const mine = run, s = scene(), hidden = s.kind === 'dial' || s.kind === 'moment', said = c.steps.filter((x) => x.text != null).map((x) => ({ ...x, text: fill(x.text) }));
  panel(text('note', L.ui.going), hidden ? goal(s) : words(said)); world?.thinking(true);
  const again = () => send(c, ways);
  try {
    const r = await api('/play', { lang, level: s.id, choice: c.id, code: s.id === 'code' ? code : null, attempt: tries, ways, voice: mithu });
    if (mine !== run) return;
    world?.thinking(false);
    if (r.outcome === 'edit') throw new Error(r.tips.join(' '));
    if (!night.some((x) => x.id === r.id)) night.push({ id: r.id, scene: at, choice: c, right: c.id === 0 || r.fault !== 'you' && s.kind !== 'feel' });
    if (s.kind === 'dial') { await listen(r, mine, again); return; }
    if (s.kind === 'moment') { ready(r, mine, again); return; }
    await play(r, mine);
    if (mine !== run) return;
    if (s.kind === 'feel') { await feel(r); if (mine !== run) return; }
    const good = r.outcome === 'success' || r.fault === 'nobody'; // when the judges are not sure, the player gets the benefit of the doubt
    if (s.kind === 'feel' && c.id) { mark(false); tries++; converse('wrong', c.id - 1, challenge); }
    else if (good) { if (s.kind !== 'direct') mark(true); success(); }
    else if (r.outcome === 'caught') { mark(false); tries++; panel(text('verdict caught', L.ui.caught)); await world?.finish('caught'); if (mine === run) { stage(); converse('wrong', Math.max(0, c.id - 1), challenge); } }
    else { mark(true); slipped(r, again); }
  } catch (e) {
    if (mine !== run) return;
    world?.thinking(false); stage();
    panel(text('line', e.message), row(button(L.ui.again, again, 'go'), button(L.ui.choose, challenge)));
  }
}

function stop() { run++; sound?.pause(); sound = null; world?.thinking(false); }

/** The scene is won: a moment to enjoy it, and the story goes on. */
async function success() {
  const mine = run; won.add(scene().id); steps(); panel(text('verdict won', L.ui.won));
  await (world?.finish('success') ?? wait(900));
  if (mine === run) onward();
}
function onward() { stop(); converse('after', null, () => (at < L.scenes.length - 1 ? open(at + 1) : end())); }

/** The player did well and the voice did not. Sending him again is free of blame, and so is going on. */
async function slipped(r, again) {
  const mine = run; panel(text('verdict slipped', L.ui.slipped)); await world?.finish('retry'); if (mine !== run) return;
  panel(text('verdict slipped', L.ui.slipped), row(button(L.ui.again, again, 'go'), button(L.ui.next, onward), hearAgain(r)));
}
const hearAgain = (r) => r.parts.length > 0 && button(L.ui.hear, () => { sound?.pause(); play(r, run, { replay: true }).catch(() => {}); });

// How did he sound? Asked before anything else is said about it, because the first answer is worth the most.
const feel = (r) => new Promise((done) => {
  const say = (v) => () => { api('/felt', { turn: r.id, kind: 'feel', heard: v }).catch(console.error); done(v); };
  panel(text('do', L.ui.felt), row(...mixed(['happy', 'sad', 'angry']).map((k) => button(L.ways[k], say(k))), button(L.ui.flat, say('none'))), row(hearAgain(r)));
});

// The player is at the lock and only has Mithu's whisper.
async function listen(r, mine, again) {
  const s = scene(); let n = 0;
  const hear = async () => { stage(); await play(r, mine, { head: goal(s) }); if (mine === run) lock(); };
  const lock = (note) => { world?.lock(''); panel(text('do', note || s.do), el('div', { className: 'answers' }, ...wheels(set)), row(button(L.ui.hear, hear), n > 1 && button(L.ui.again, again))); };
  async function set(value) {
    if (!n++) api('/felt', { turn: r.id, kind: 'dial', heard: value }).catch(console.error);
    await wait(900); if (mine !== run) return;
    if (value === code) { success(); return; }
    lock(L.ui.misheard);
  }
  await hear();
}

// Run while he shouts. The clip decides when that is.
const REACH = 0.6, SLOW_S = 0.6; // the share of the shouting that must be used, and how long a run may go on after it
function ready(r, mine, again) {
  const s = scene(), loud = r.parts.filter((p) => p.asked === 'shout').map((p) => [p.start - 0.1, p.end + 0.2]), all = loud.reduce((n, [a, b]) => n + b - a, 0) * REACH || 1;
  const begin = (note) => { stage(); panel(note && text('verdict caught', note), goal(s), row(button(L.ui.play, go, 'go'))); };
  async function go() {
    stage(); let held = false, ran = 0, over = 0, last = 0, seen = false;
    const bar = el('progress', { max: 1, value: 0 }), hold = button(L.ui.run, null, 'hold'), set = (on) => (e) => { if (e.type.startsWith('key')) { if (![' ', 'Enter'].includes(e.key)) return; e.preventDefault(); } held = on; hold.toggleAttribute('data-on', on); };
    hold.onpointerdown = (e) => { hold.setPointerCapture?.(e.pointerId); set(true)(e); }; hold.onpointerup = hold.onpointercancel = hold.onblur = set(false); hold.onkeydown = set(true); hold.onkeyup = set(false); hold.oncontextmenu = (e) => e.preventDefault();
    const tick = (t) => {
      const dt = Math.max(0, Math.min(0.3, t - last)), on = loud.some(([a, b]) => t >= a && t <= b); last = t;
      if (held && on) { ran += dt; over = 0; } else if (held) over += dt; else over = 0;
      hold.textContent = held && !on ? L.ui.stop : L.ui.run; bar.value = Math.min(1, ran / all); world?.run?.(bar.value, held && bar.value < 1);
      if (over > SLOW_S && bar.value < 1) return (seen = true);
    };
    const shown = play(r, mine, { head: el('div', { className: 'dash' }, hold, bar), tick }); hold.focus();
    await shown; if (mine !== run) return;
    if (!seen && bar.value >= 1) { mark(true); success(); return; }
    if (r.fault === 'voice') { slipped(r, again); return; } // he did not shout where he should have, so nobody could have done it
    mark(false); if (seen) { panel(text('verdict caught', L.ui.seen)); await world?.finish('caught'); if (mine !== run) return; }
    begin(seen ? L.ui.seen : L.ui.slow);
  }
  begin();
}

/** Plays the clip and moves everything from the audio's own clock. head: shown instead of the words. tick(t): true ends it. */
async function play(r, mine, { replay = false, head, tick } = {}) {
  const audio = sound = new Audio(file(`/api/chupke/turn/${r.id}/audio`)), line = replay || head ? null : words(r.parts), spans = line?.querySelectorAll('span');
  if (!replay) { panel(head || line); stage(); }
  await new Promise((ok, no) => { audio.oncanplaythrough = ok; audio.onerror = () => no(new Error('The clip could not be played.')); audio.load(); });
  if (mine !== run) return;
  if (!replay) world?.startLine(r.duration);
  await audio.play().catch(() => { if (mine === run) throw new Error('Your browser blocked the sound. Allow sound for this page and try again.'); });
  if (replay) return;
  let next = 0;
  const happen = (ev) => { if (ev.cue) world?.cue?.(ev.cue); else world?.guard(ev.guard, ev.state); };
  await new Promise((done) => {
    let over = false; const end = () => { over = true; done(); };
    audio.onended = audio.onpause = end;
    (function frame() {
      if (over || mine !== run) return end();
      const t = audio.currentTime, m = r.moments[Math.min(r.moments.length - 1, Math.round(t / 0.05))];
      world?.update({ t, duration: r.duration, state: m.state, level: m.level });
      if (tick?.(t)) audio.pause();
      for (; next < r.events.length && r.events[next].t <= t; next++) {
        happen(r.events[next]);
        if (r.events[next].state === 'awake') setTimeout(() => { if (mine === run) audio.pause(); }, 700); // caught: the line is cut short
      }
      if (spans) r.parts.forEach((p, k) => spans[k].toggleAttribute('data-on', t >= p.start - 0.05 && t <= p.end + 0.2));
      requestAnimationFrame(frame);
    })();
  });
  if (mine === run) for (; next < r.events.length; next++) if (r.events[next].t <= audio.currentTime + 0.3) happen(r.events[next]);
}

// ---- the player's own ears ----
// On /chupke/listen the player becomes Meera or a guard and hears saved clips. What they do next is the measurement, so the
// words stay hidden until they have answered, and nothing says if the answer was right.
const EARS = { corridor: 'fade', signal: 'join', code: 'code', party: 'sound', ghost: 'emotion' }, EACH = 2; // the place each kind of clip is heard in
let place; // the scene behind a clip, kept for a world that loads late
const listening = location.pathname.endsWith('/listen'), W = () => H.words[lang];
const me = (() => { let id = localStorage.getItem('chupke-ears'); if (!id) { id = [...crypto.getRandomValues(new Uint8Array(12))].map((x) => x.toString(16).padStart(2, '0')).join(''); localStorage.setItem('chupke-ears', id); } return id; })();
const native = () => localStorage.getItem('chupke-native-' + lang);

// kind: what to judge, or null for a mix. then: what comes after EACH clips, or null to go on until there are none left.
async function ear(kind, then, left = EACH) {
  stop(); const mine = run, w = W();
  if (native() == null) {
    const say = (v) => () => { localStorage.setItem('chupke-native-' + lang, v); ear(kind, then, left); };
    panel(text('do', w.native), row(button(w.mine, say('1'), 'go'), button(w.other, say('0')))); return;
  }
  let c; try { ({ clip: c } = await api(`/next?lang=${lang}&player=${me}${kind ? '&kind=' + kind : ''}`, null, '/api/hear')); } catch (e) { console.error(e); }
  if (mine !== run) return;
  if (!c) { if (then) then(); else panel(text('line', w.done), row(button(L.ui.restart, start, 'go'))); return; }
  if (listening) world?.setLevel(place = Object.keys(EARS).find((k) => EARS[k] === c.kind));
  world?.lock('');
  const heard = new Set(); let plays = 0, since;
  const answers = el('div', { className: 'answers', hidden: true }), ask = text('note', ' '), pips = c.spans && el('div', { className: 'pips' }, ...c.spans.map((_, i) => el('span', { textContent: i + 1 })));
  const sides = Array.from({ length: c.sides }, (_, i) => button(c.sides > 1 ? `▶ ${[w.first, w.second][i]}` : `▶ ${w.listen}`, () => hearClip(i), i ? '' : 'go'));

  async function hearClip(i) {
    sound?.pause(); const audio = sound = new Audio(`/api/hear/clip/${c.id}/${i + 1}`); plays++;
    audio.onended = () => { if (mine !== run) return; heard.add(i); pips?.querySelectorAll('span').forEach((s) => s.removeAttribute('data-on')); if (heard.size === c.sides && answers.hidden) { answers.hidden = false; ask.textContent = w['ask_' + c.kind]; since = performance.now(); } };
    audio.ontimeupdate = () => pips && [...pips.children].forEach((s, k) => s.toggleAttribute('data-on', audio.currentTime >= c.spans[k][0] - 0.1 && audio.currentTime <= c.spans[k][1] + 0.1));
    await audio.play().catch(() => { if (mine === run) ask.textContent = 'Your browser blocked the sound. Allow sound for this page and try again.'; });
  }
  async function answer(value) {
    sound?.pause(); answers.querySelectorAll('button').forEach((b) => (b.disabled = true));
    try {
      const r = await api('/answer', { clip: c.id, player: me, answer: value, native: native() === '1', ms: Math.round(performance.now() - since), replays: Math.min(99, plays - c.sides), origin: listening ? 'listen' : 'game' }, '/api/hear');
      if (mine !== run) return;
      const next = () => (then && left <= 1 ? then() : ear(kind, then, left - 1));
      panel(text('note', w.saved), text('said', r.said), row(button(L.ui.next, next, 'go')));
    } catch (e) { if (mine === run) panel(text('line', e.message), row(button(L.ui.next, () => (then ? then() : ear(kind, then)), 'go'))); }
  }

  if (c.kind === 'code') answers.append(...wheels(answer));
  else {
    const label = { never: w.never, none: w.none }, name = (o) => label[o] || (c.kind === 'join' ? [w.first, w.second][o - 1] : c.kind === 'emotion' ? w.feelings[o] : L.ways[o] || o);
    const last = ['never', 'none', 'neutral'], order = ['sound', 'emotion'].includes(c.kind) ? [...c.options].sort((a, b) => last.includes(a) - last.includes(b) || Math.random() - 0.5) : c.options;
    answers.append(...order.map((o) => button(name(o), () => answer(o))));
  }
  panel(text('line', w[c.kind]), row(...sides), pips, ask, answers);
}

// The lock: tapping digits turns the four wheels in the scene.
function wheels(done) {
  let code = ''; const show = el('output', { className: 'lock' }), ok = button(L.ui.next, () => done(code), 'go');
  const draw = () => { show.textContent = code.padEnd(4, '·').split('').join(' '); ok.disabled = code.length < 4; world?.lock(code); };
  const keys = el('div', { className: 'keys' }, ...'1234567890'.split('').map((d) => button(d, () => { if (code.length < 4) { code += d; draw(); } })), button('⌫', () => { code = code.slice(0, -1); draw(); }));
  draw(); return [show, keys, ok];
}

function end() { stop(); steps(); report(); }

// What the choices did, and where this voice fits. The server counts; the page only shows it.
async function report() {
  const w = L.report, mine = run;
  let d; try { d = await api('/ending', { turns: night.map((x) => x.id) }); } catch (e) { panel(text('line', e.message), row(button(L.ui.again, report, 'go'))); return; }
  if (mine !== run) return;
  const by = Object.fromEntries(d.turns.map((x) => [x.id, x])), of = (r) => `${r.k} / ${r.n}`, name = (k) => L.ways[k] || (k === 'none' ? L.ui.flat : /^\d+$/.test(k) ? [...k].join(' ') : w.unsure), tried = [...first.values()];
  const number = (label, value) => el('div', {}, el('b', { textContent: value }), el('span', { textContent: label }));
  const use = (u) => el('li', {}, el('b', { textContent: L.uses[u.use] || L.ways[u.use] }), el('span', { className: 'note', textContent: `${u.now.n ? `${w.now}: ${of(u.now)} · ` : ''}${w.all}: ${of(u.all)}${u.early ? ` (${w.early})` : ''}` }));
  const group = (title, cls, items) => items.length > 0 && el('section', {}, el('h2', { className: cls, textContent: title }), el('ul', {}, ...items.map(use)));
  const line = (x) => {
    const r = by[x.id] || {}, state = r.ok === true ? ['won', w.did] : r.ok === false ? ['caught', w.slip] : ['note', w.unsure];
    const why = [...(r.slips || []).map((s) => `${name(s.asked)} → ${s.heard ? name(s.heard) : '✗'}`), r.heard && `“${r.heard}”`].filter(Boolean).join(', ');
    return el('li', {}, el('i', { textContent: x.scene + 1 }),
      el('div', {}, el('span', { textContent: [...new Set([x.choice.pace, ...x.choice.steps.map((s) => s.way)].filter(Boolean))].map(name).join(' + ') }), !x.right && el('small', { className: 'slipped', textContent: w.wrong })),
      el('div', {}, el('span', { className: state[0], textContent: `${L.ui.mithu}: ${state[1]}` }), why && el('small', { textContent: why })),
      button('▶', () => { sound?.pause(); play({ id: x.id }, run, { replay: true }).catch(() => {}); }));
  };
  const list = el('ol', { className: 'lines' }, ...night.map(line)); list.querySelectorAll('button').forEach((b) => b.setAttribute('aria-label', L.ui.hear));
  panel(text('verdict', w.title), el('div', { className: 'numbers' }, number(w.right, `${tried.filter(Boolean).length} / ${tried.length}`), number(w.voice, of(d.voice))),
    el('div', { className: 'uses' }, group(w.fits, 'won', d.uses.filter((u) => u.fits)), group(w.avoid, 'caught', d.uses.filter((u) => !u.fits))),
    el('h2', { textContent: w.choices }), list, row(button(L.ui.restart, start, 'go'), el('a', { className: 'btn', href: S.recorded ? 'findings.html' : '/chupke/findings', textContent: w.more }), H && el('a', { className: 'btn', href: '/chupke/listen', textContent: W().only })));
  $('#panel').scrollTop = 0;
}

// Names over the people, so nobody has to guess who is who.
function tags() {
  requestAnimationFrame(tags);
  const box = $('#tags'), s = L.scenes[at], u = L.ui;
  const young = ['gate', 'ghost', 'truth', 'sunrise'].includes(s?.id), who = !s || !world?.at ? [] : [['thief', u.you], ['parrot', u.mithu], ['meera', u.meera], ['guard', young ? L.cast.young : u.guard], ['noble', u.noble], ...(world.L?.cast || []).filter((c) => c.who).map((c) => [c.who, person(c.who)])];
  while (box.children.length < 9) box.append(el('span', { hidden: true }));
  const floor = $('#panel').getBoundingClientRect().top - 20, taken = [];
  [...box.children].forEach((e, i) => {
    const p = who[i] && world.at(who[i][0]), on = !!p?.seen && p.y > 70 && p.y < floor && !taken.some((q) => Math.abs(q.x - p.x) < 80 && Math.abs(q.y - p.y) < 26);
    e.hidden = !on; if (!on) return;
    taken.push(p); if (e.textContent !== who[i][1]) e.textContent = who[i][1];
    e.style.transform = `translate(${Math.round(p.x)}px,${Math.round(p.y)}px) translate(-50%,-100%)`;
  });
}

try {
  S = await api('/play'); if (S.recorded && !localStorage.getItem('chupke-tongue')) lang = navigator.language.startsWith('hi') ? 'hindi' : 'english'; H = await api('/words', null, '/api/hear').catch(() => null); speak(lang); $('#tongue').onclick = start; start();
  try { const { World } = await import('../chupke/world.js'); world = new World($('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches }); if (place) world.setLevel(place); else stage(); } catch (e) { console.error(e); } // it can be played without 3D
  window.chupke = { get world() { return world; } };
  tags();
} catch (e) { $('#panel').textContent = `The game could not start: ${e.message}`; }
