// Chupke. One tap sends Mithu. The server writes the line and judges the clip; the 3D haveli reacts to it.
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k != null && k !== false)); return e; };
let S, L, lang = localStorage.getItem('chupke-tongue') || 'hindi', at = -1, world, code, tries, sound, run = 0; // run: a new number stops whatever was playing
const won = new Set();
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));

async function api(path, body) {
  const r = await fetch('/api/chupke' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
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
  panel(text('line', L.ui.story), langs, row(button(L.ui.play, () => open(0), 'go')), !S.live && text('note', 'Add SARVAM_API_KEY to .env and restart to hear Mithu.'));
}

function open(i) { stop(); at = i; tries = 1; code = String(1000 + Math.floor(Math.random() * 9000)); steps(); choose(); }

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
  const onward = () => (at < last ? open(at + 1) : end()), hear = r.parts.length > 0 && button(L.ui.hear, () => { sound?.pause(); play(r, run, true).catch(() => {}); });
  panel(text('verdict ' + (good ? 'won' : slip ? 'slipped' : 'caught'), good ? L.ui.won : slip ? L.ui.slipped : L.ui.caught),
    good ? row(button(L.ui.next, onward, 'go'), hear) : slip ? row(button(L.ui.again, () => send(c), 'go'), button(L.ui.next, onward), hear) : row(button(L.ui.choose, choose, 'go'), hear));
}

function end() { stop(); steps(); panel(text('verdict won', L.ui.end), row(button(L.ui.restart, () => { won.clear(); start(); }, 'go'))); }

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
  S = await api('/play'); speak(lang); $('#tongue').onclick = start; start();
  try { const { World } = await import('/static/chupke/world.js'); world = new World($('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches }); stage(); } catch (e) { console.error(e); } // it can be played without 3D
  window.chupke = { get world() { return world; } };
  tags();
} catch (e) { $('#panel').textContent = `The game could not start: ${e.message}`; }
