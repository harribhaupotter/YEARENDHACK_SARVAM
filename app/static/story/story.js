// Faryaad. The page tells the story; the server speaks and checks; the 3D court only reacts.
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k != null && k !== false)); return e; };
const press = (b, on) => { b.setAttribute('aria-pressed', on); return b; };
const SPEAKER = { Raghu: 'farmer', Dhanraj: 'lender' };
let S, world, lang = localStorage.getItem('faryaad-lang') || 'hindi', at = -1, results = [], sound;

async function api(path, body) {
  const r = await fetch('/api/story' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong on the server. Look at its terminal window.');
  return data;
}

function panel(...kids) { const p = $('#panel'); p.replaceChildren(...kids.filter(Boolean)); p.scrollTop = 0; p.querySelector('[data-focus]')?.focus({ preventScroll: true }); }
function steps() {
  $('#steps').replaceChildren(...S.scenes.map((s, i) => { const li = el('li', { textContent: s.title, className: i < at ? 'done' : '' }); if (i === at) li.setAttribute('aria-current', 'step'); return li; }));
}
const button = (text, onclick, cls = 'go') => { const b = el('button', { textContent: text, onclick, className: cls }); if (cls === 'go') b.dataset.focus = ''; return b; };
const speaker = (who) => { if (world) world.speaker = SPEAKER[who] || null; };

// One line at a time, like a book.
function tell(lines, then) {
  const [now, ...rest] = lines;
  speaker(now.who);
  panel(now.who && el('p', { className: 'who', textContent: now.who }), el('p', { className: 'line', textContent: now.text }),
    el('div', { className: 'row' }, button('Continue', () => (rest.length ? tell(rest, then) : then()))));
}

function start() {
  at = -1; results = []; steps(); speaker(); world?.setLevel('darbar');
  const langs = el('div', { id: 'langs' }, ...Object.entries(S.languages).map(([k, x]) => press(el('button', { textContent: x.name, onclick() { lang = k; localStorage.setItem('faryaad-lang', k); for (const b of langs.children) press(b, b === this); } }), k === lang)));
  panel(el('p', { className: 'line', textContent: 'Which language does Raghu speak? The story is told in English, and he pleads in the language you choose.' }), langs,
    !S.live && el('p', { className: 'note', textContent: 'There is no Sarvam key in .env, so you can read the story but not hear Raghu.' }),
    el('div', { className: 'row' }, button('Enter the court', () => tell(S.intro, next))));
}

function next() { at++; steps(); if (at >= S.scenes.length) return finish(); tell(S.scenes[at].lines, choose); }

function choose() {
  speaker();
  const scene = S.scenes[at], says = S.languages[lang].sayings, order = [scene.meaning, ...scene.others].sort(() => Math.random() - 0.5);
  let meaning, mood;
  const go = button('Say it to the king', () => say(meaning, mood)); go.disabled = true; delete go.dataset.focus;
  const sync = () => { go.disabled = !(meaning && mood); };
  const list = el('div', { className: 'choices', role: 'group' }, ...order.map((m) => press(el('button', { onclick() { meaning = m; for (const b of list.children) press(b, b === this); sync(); } },
    el('b', { textContent: says[m].text }), el('span', { textContent: says[m].literal })), false)));
  const moods = el('div', { className: 'row', role: 'group' }, ...scene.moods.map((k) => press(el('button', { textContent: S.moods[k], onclick() { mood = k; for (const b of moods.children) press(b, b === this); sync(); } }), false)));
  list.setAttribute('aria-label', 'What to say'); moods.setAttribute('aria-label', 'How to say it');
  panel(el('p', { className: 'line', style: 'min-height:0', textContent: scene.ask }), el('p', { className: 'ask', textContent: 'Each saying means more than its words. Which one fits?' }), list, el('div', { className: 'row', style: 'justify-content:space-between' }, moods, go));
}

async function say(meaning, mood) {
  const scene = S.scenes[at], text = S.languages[lang].sayings[meaning].text;
  panel(el('p', { className: 'who', textContent: 'Raghu' }), el('p', { className: 'said', textContent: text }), el('p', { className: 'note', textContent: 'He takes a breath…' }));
  world?.thinking(true);
  let r;
  try {
    r = S.live ? await api('/say', { lang, scene: scene.id, meaning, mood }) : { fits: meaning === scene.meaning, reply: scene[meaning === scene.meaning ? 'right' : 'wrong'], status: null };
    world?.thinking(false);
    if (r.id) await play(r, mood);
  } catch (e) {
    world?.thinking(false);
    if (!r) { panel(el('p', { className: 'line', textContent: e.message }), el('div', { className: 'row' }, button('Try again', () => say(meaning, mood)), button('Choose again', choose, ''))); return; }
    r.note = e.message;
  }
  results[at] = { ...r, text, scene: scene.title };
  react(r, meaning, mood);
}

async function play(r, mood) {
  sound?.pause(); sound = new Audio(`/api/story/turn/${r.id}/audio`);
  if (mood) world?.startLine(r.duration);
  const state = mood === 'whisper' || mood === 'shout' ? mood : 'normal', me = sound;
  await me.play().catch(() => { throw new Error('Your browser blocked the sound. Press “Hear it again”.'); });
  await new Promise((done) => {
    me.onended = me.onpause = me.onerror = done;
    (function frame() { if (me.paused || me.ended) return; if (mood) world?.update({ t: me.currentTime, duration: r.duration, state, level: 0.6 }); requestAnimationFrame(frame); })();
  });
  if (mood) world?.update({ t: r.duration, duration: r.duration, state: 'silence', level: 0 });
}

function react(r, meaning, mood) {
  const scene = S.scenes[at], lost = r.status === 'lost', text = S.languages[lang].sayings[meaning].text;
  world?.cue(r.fits && !lost ? 'amused' : 'suspicious');
  if (r.fits && !lost && scene.id === 'page') world?.cue('exposed');
  const check = r.status === 'kept' ? el('p', { className: 'note' }, el('span', { className: 'kept', textContent: 'The words came through.' }), ` Saaras heard: ${r.heard}`)
    : r.heard != null && r.status ? el('p', { className: 'note' }, el('span', { className: 'lost', textContent: lost ? 'The words did not come through.' : 'Some words may be wrong.' }), ` Saaras heard: ${r.heard || 'nothing'}`) : null;
  panel(el('p', { className: 'who', textContent: 'King' }),
    el('p', { className: 'line', style: 'min-height:0', textContent: lost ? 'I could not make out your words. That is the voice\'s fault, not yours.' : r.reply }),
    el('p', { className: 'note', textContent: `${text} It means: ${S.meanings[meaning].toLowerCase()}.` }),
    check, r.note && el('p', { className: 'note', textContent: r.note }), r.id && ears(r, mood),
    el('div', { className: 'row' }, button(at === S.scenes.length - 1 ? 'Hear the end' : 'Go on', next), r.id && button('Hear it again', () => play(r).catch(() => {}), ''),
      lost && button('Say it again', () => say(meaning, mood), ''), !r.fits && !lost && button('Choose another saying', choose, '')));
}

// What a machine cannot judge: two taps.
function ears(r, mood) {
  const answer = {}, thanks = el('span', { className: 'note', role: 'status' });
  const ask = (key, question) => {
    const pick = (value, label) => press(el('button', { textContent: label, async onclick() {
      answer[key] = value; for (const b of this.parentNode.querySelectorAll('button')) press(b, b === this);
      if (answer.words && answer.feeling) try { await api(`/turn/${r.id}/ear`, answer); Object.assign(results[at], answer); thanks.textContent = 'Saved. Thank you.'; } catch (e) { thanks.textContent = e.message; }
    } }), false);
    return el('div', {}, el('span', { textContent: question }), pick('right', 'Yes'), pick('wrong', 'No'));
  };
  return el('div', { className: 'ear' }, ask('words', 'Were the words right?'), ask('feeling', mood === 'plain' ? 'Did it sound natural?' : `Did it sound like “${S.moods[mood].toLowerCase()}”?`), thanks);
}

async function finish() {
  speaker();
  world?.finish('success');
  const fits = results.filter((r) => r?.fits).length, spoken = results.filter((r) => r?.id);
  const word = (r) => (!r.id ? '' : r.status === 'kept' ? 'Words came through' : r.status === 'lost' ? 'Words were lost' : r.status ? 'Some words may be wrong' : 'Not checked');
  panel(el('p', { className: 'line', style: 'min-height:0', textContent: fits === S.scenes.length ? 'Raghu walks home to his own field. Every saying you chose found its mark.' : `Raghu walks home to his own field. ${fits} of your ${S.scenes.length} sayings found their mark.` }),
    el('ul', { className: 'recap' }, ...results.map((r) => el('li', {}, el('span', { textContent: r.text }), el('span', { className: r.status === 'lost' ? 'lost' : 'note', textContent: word(r) })))),
    spoken.length && el('p', { className: 'note', textContent: `You also tested Bulbul ${spoken.length} times in ${S.languages[lang].name}.` }),
    el('div', { className: 'row' }, button('Play in another language', start), el('a', { className: 'btn', href: '/story/findings', textContent: 'See what we found' })));
}

try {
  S = await api('');
  try { const { World } = await import('/static/chupke/world.js'); world = new World($('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches }); } catch (e) { console.error(e); } // the story works without 3D
  window.faryaad = { get world() { return world; } };
  start();
} catch (e) { panel(el('p', { className: 'line', textContent: `The game could not start: ${e.message}` })); }
