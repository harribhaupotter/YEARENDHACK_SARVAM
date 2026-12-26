// Chupke. One tap sends Mithu. The server writes the line and judges the clip; the 3D haveli reacts to it.
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k != null && k !== false)); return e; };
let S, L, H, lang = localStorage.getItem('chupke-tongue') || 'hindi', at = -1, world, code, tries, sound, run = 0; // run: a new number stops whatever was playing
const won = new Set(), night = []; // night: every line sent in this game, for the report
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));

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

function speak(k) {
  lang = S.languages[k] ? k : 'hindi'; L = S.languages[lang];
  document.documentElement.lang = L.code; $('#tongue').textContent = L.name;
}

function steps() {
  $('#tongue').hidden = at < 0;
  $('#steps').replaceChildren(...(at < 0 ? [] : L.scenes.map((s, i) => {
    const b = button(won.has(s.id) ? '✓' : i + 1, () => open(i), won.has(s.id) ? 'done' : ''); b.setAttribute('aria-label', `${i + 1}. ${s.do}`);
    if (i === at) b.setAttribute('aria-current', 'step'); return b;
  })));
}

function stage() { const s = L.scenes[at]; world?.setLevel(s?.id || 'sleeping'); if (s?.limit) world?.setPatrol(s.limit); }

// The first screen: a language and the story in that language.
function start() {
  stop(); at = -1; steps(); stage();
  const langs = el('div', { id: 'langs' }, ...Object.entries(S.languages).map(([k, x]) => {
    const b = button(x.name, () => { speak(k); localStorage.setItem('chupke-tongue', k); start(); $('#langs [aria-pressed=true]').focus(); }); b.lang = x.code; b.setAttribute('aria-pressed', k === lang); return b;
  }));
  panel(text('line', L.intro), langs, row(button(L.ui.play, () => { won.clear(); night.length = 0; open(0); }, 'go')), !S.live && text('note', 'Add SARVAM_API_KEY to .env and restart to hear Mithu.'));
  if (listening) $('#panel .go').replaceWith(button(W().only, () => ear(null, null), 'go'));
  else if (H) $('#panel .row').append(el('a', { className: 'btn', href: '/chupke/listen', textContent: W().only }));
}

function open(i) { stop(); at = i; tries = 1; code = String(1000 + Math.floor(Math.random() * 9000)); steps(); stage(); tell([L.scenes[i].story], choose); }

// One page of the story at a time, over the scene it is about.
function tell([now, ...rest], then) { panel(text('line tale', now), row(button(L.ui.next, () => (rest.length ? tell(rest, then) : then()), 'go'))); }

const fill = (t) => t.replace('{code}', [...code].join(' '));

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
  stop(); stage();
  const s = L.scenes[at], order = [...s.choices].sort(() => Math.random() - 0.5);
  const goal = text('do', s.do); if (s.id === 'code') goal.append(': ', el('b', { textContent: code }));
  const list = el('div', { className: 'choices', role: 'group' }, ...order.map((c) => el('button', { type: 'button', onclick: () => send(c) }, ...card(c)))); list.setAttribute('aria-label', L.ui.ask);
  panel(el('div', {}, text('see', s.see), goal), text('note', L.ui.ask), list);
}

const words = (parts) => el('p', { className: 'said' }, ...parts.flatMap((p) => [el('span', { textContent: p.text, className: p.asked || p.way }), ' ']));

async function send(c) {
  const mine = ++run, s = L.scenes[at], said = c.steps.filter((x) => x.text != null).map((x) => ({ ...x, text: fill(x.text) }));
  panel(text('note', L.ui.going), words(said)); world?.thinking(true);
  try {
    const r = await api('/play', { lang, level: s.id, choice: c.id, code: s.id === 'code' ? code : null, attempt: tries });
    if (mine !== run) return;
    world?.thinking(false);
    if (r.outcome === 'edit') throw new Error(r.tips.join(' '));
    if (!night.some((x) => x.id === r.id)) night.push({ id: r.id, scene: at, choice: c, right: r.fault !== 'you' });
    await play(r, mine);
    if (mine !== run) return;
    if (s.id === 'code') { world?.lock(r.digits || ''); await wait(1500); }
    const good = r.outcome === 'success' || r.fault === 'nobody'; // when the judges are not sure, the player gets the benefit of the doubt
    await world?.finish(good ? 'success' : r.outcome);
    if (mine === run) result(r, c, good);
  } catch (e) {
    if (mine !== run) return;
    world?.thinking(false); stage();
    panel(text('line', e.message), row(button(L.ui.again, () => send(c), 'go'), button(L.ui.choose, choose)));
  }
}

function stop() { run++; sound?.pause(); sound = null; world?.thinking(false); }

// Plays the clip and moves everything from the audio's own clock.
async function play(r, mine, replay = false) {
  const audio = sound = new Audio(`/api/chupke/turn/${r.id}/audio`), line = replay ? null : words(r.parts), spans = line?.querySelectorAll('span');
  if (!replay) { panel(line); stage(); }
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
      for (; next < r.events.length && r.events[next].t <= t; next++) {
        happen(r.events[next]);
        if (r.events[next].state === 'awake') setTimeout(() => { if (mine === run) audio.pause(); }, 700); // caught: the line is cut short
      }
      r.parts.forEach((p, k) => spans[k].toggleAttribute('data-on', t >= p.start - 0.05 && t <= p.end + 0.2));
      requestAnimationFrame(frame);
    })();
  });
  if (mine === run) for (; next < r.events.length; next++) if (r.events[next].t <= audio.currentTime + 0.3) happen(r.events[next]);
}

function result(r, c, good) {
  const s = L.scenes[at], last = L.scenes.length - 1, slip = !good && r.outcome === 'retry';
  if (good) won.add(s.id); else if (!slip) tries++;
  steps();
  const go = () => (at < last ? open(at + 1) : end()), onward = () => (H && EARS[s.id] ? ear(EARS[s.id], go) : go()), hear = r.parts.length > 0 && button(L.ui.hear, () => { sound?.pause(); play(r, run, true).catch(() => {}); });
  panel(text('verdict ' + (good ? 'won' : slip ? 'slipped' : 'caught'), good ? L.ui.won : slip ? L.ui.slipped : L.ui.caught),
    good ? row(button(L.ui.next, onward, 'go'), hear) : slip ? row(button(L.ui.again, () => send(c), 'go'), button(L.ui.next, onward), hear) : row(button(L.ui.choose, choose, 'go'), hear));
}

// ---- the player's own ears ----
// After some scenes the player becomes Meera or a guard and hears a saved clip. What they do next is the measurement, so the
// words stay hidden until they have answered, and nothing says if the answer was right.
const EARS = { corridor: 'fade', signal: 'join', code: 'code', party: 'sound', ghost: 'emotion' }, EACH = 2;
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

function end() { stop(); steps(); tell(L.ending, report); }

// What the choices did, and where this voice fits. The server counts; the page only shows it.
async function report() {
  const w = L.report, mine = run;
  let d; try { d = await api('/ending', { turns: night.map((x) => x.id) }); } catch (e) { panel(text('line', e.message), row(button(L.ui.again, report, 'go'))); return; }
  if (mine !== run) return;
  const by = Object.fromEntries(d.turns.map((x) => [x.id, x])), of = (r) => `${r.k} / ${r.n}`, name = (k) => L.ways[k] || w.unsure;
  const first = L.scenes.map((_, i) => night.find((x) => x.scene === i)).filter(Boolean);
  const number = (label, value) => el('div', {}, el('b', { textContent: value }), el('span', { textContent: label }));
  const use = (u) => el('li', {}, el('b', { textContent: L.uses[u.use] || L.ways[u.use] }), el('span', { className: 'note', textContent: `${u.now.n ? `${w.now}: ${of(u.now)} · ` : ''}${w.all}: ${of(u.all)}${u.early ? ` (${w.early})` : ''}` }));
  const group = (title, cls, items) => items.length > 0 && el('section', {}, el('h2', { className: cls, textContent: title }), el('ul', {}, ...items.map(use)));
  const line = (x) => {
    const r = by[x.id] || {}, state = r.ok === true ? ['won', w.did] : r.ok === false ? ['caught', w.slip] : ['note', w.unsure];
    const why = [...(r.slips || []).map((s) => `${name(s.asked)} → ${s.heard ? name(s.heard) : '✗'}`), r.heard && `“${r.heard}”`].filter(Boolean).join(', ');
    return el('li', {}, el('i', { textContent: x.scene + 1 }),
      el('div', {}, el('span', { textContent: [...new Set([x.choice.pace, ...x.choice.steps.map((s) => s.way)].filter(Boolean))].map(name).join(' + ') }), !x.right && el('small', { className: 'slipped', textContent: w.wrong })),
      el('div', {}, el('span', { className: state[0], textContent: `${L.ui.mithu}: ${state[1]}` }), why && el('small', { textContent: why })),
      button('▶', () => { sound?.pause(); play({ id: x.id }, run, true).catch(() => {}); }));
  };
  const list = el('ol', { className: 'lines' }, ...night.map(line)); list.querySelectorAll('button').forEach((b) => b.setAttribute('aria-label', L.ui.hear));
  panel(text('verdict', w.title), el('div', { className: 'numbers' }, number(w.right, `${first.filter((x) => x.right).length} / ${first.length}`), number(w.voice, of(d.voice))),
    el('div', { className: 'uses' }, group(w.fits, 'won', d.uses.filter((u) => u.fits)), group(w.avoid, 'caught', d.uses.filter((u) => !u.fits))),
    el('h2', { textContent: w.choices }), list, row(button(L.ui.restart, start, 'go'), el('a', { className: 'btn', href: '/chupke/findings', textContent: w.more })));
  $('#panel').scrollTop = 0;
}

// Names over the people, so nobody has to guess who is who.
function tags() {
  requestAnimationFrame(tags);
  const box = $('#tags'), s = L.scenes[at], u = L.ui;
  const who = !s || !world?.at ? [] : [['thief', u.you], ['parrot', u.mithu], ['meera', u.meera], ['guard', u.guard], ...(s.id === 'party' ? [['noble', u.noble]] : [])];
  while (box.children.length < 5) box.append(el('span', { hidden: true }));
  const floor = $('#panel').getBoundingClientRect().top - 20, taken = [];
  [...box.children].forEach((e, i) => {
    const p = who[i] && world.at(who[i][0]), on = !!p?.seen && p.y > 70 && p.y < floor && !taken.some((q) => Math.abs(q.x - p.x) < 80 && Math.abs(q.y - p.y) < 26);
    e.hidden = !on; if (!on) return;
    taken.push(p); if (e.textContent !== who[i][1]) e.textContent = who[i][1];
    e.style.transform = `translate(${Math.round(p.x)}px,${Math.round(p.y)}px) translate(-50%,-100%)`;
  });
}

try {
  S = await api('/play'); H = await api('/words', null, '/api/hear').catch(() => null); speak(lang); $('#tongue').onclick = start; start();
  try { const { World } = await import('/static/chupke/world.js'); world = new World($('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches }); if (place) world.setLevel(place); else stage(); } catch (e) { console.error(e); } // it can be played without 3D
  window.chupke = { get world() { return world; } };
  tags();
} catch (e) { $('#panel').textContent = `The game could not start: ${e.message}`; }
