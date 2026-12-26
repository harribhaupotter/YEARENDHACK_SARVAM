import * as mic from './mic.js';
const $ = (s) => document.querySelector(s);
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const STATE = { whisper: 'Whisper', normal: 'Full voice', shout: 'Shout', unclear: 'Not sure', silence: 'Pause', laugh: 'Laugh', cry: 'Cry', sigh: 'Sigh', cough: 'Cough' };
const PLACE = [-68, 0, 68]; // needle angle for whisper, normal and shout
const best = JSON.parse(localStorage.getItem('chupke-best') || '{}');
const drafts = {}, STYLES = ['whisper', 'normal', 'shout'], SOUNDS = ['laugh', 'cough', 'cry', 'sigh'];
let setup, level, code, tries = 1, world, drawn, last, busy = false, playing = 0, poll, cards = [], chosen = false, take = null;

const clip = window.chupkeClip || ((path) => path); // the recorded demo keeps its clips elsewhere

async function api(path, body) {
  const r = await fetch('/api/chupke' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong on the server. Look at its terminal window.');
  return data;
}

function show(id) {
  for (const s of ['desk', 'booth', 'play', 'result']) $('#' + s).hidden = s !== id;
  $('#meter').hidden = id !== 'play'; $('#tags').hidden = id !== 'desk';
}

function scenes() {
  $('#scenes').replaceChildren(...setup.levels.map((x, i) => {
    const b = make('button', null, best[x.id] != null ? 'won' : ''); b.type = 'button';
    b.append(make('i', best[x.id] != null ? '✓' : i + 1), make('span', x.title));
    b.setAttribute('aria-current', x === level); b.title = x.title;
    b.setAttribute('aria-label', `Scene ${i + 1}, ${x.title}${best[x.id] != null ? `, done, ${best[x.id]} of 100 points` : ''}`);
    b.onclick = () => { if (!busy) open(x); };
    return b;
  }));
  $('#scenes [aria-current=true]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
}

// Name tags over the people, so nobody has to guess who is who.
function tags() {
  requestAnimationFrame(tags);
  if (!world?.at || !level || $('#tags').hidden) return;
  const who = level.id === 'ghost' ? [['thief', 'You'], ['parrot', 'Mithu']] : [['thief', 'You and Mithu']];
  who.push(['meera', 'Meera'], ['guard', level.sounds.length ? 'Guard, awake' : level.id === 'distraction' ? 'Guard, awake' : level.limit ? 'Patrol' : 'Guard, asleep']);
  if (level.id === 'party') who.push(['noble', 'Nobleman']);
  const box = $('#tags'), floor = $('#desk').getBoundingClientRect().top - 30;
  while (box.children.length < who.length) box.append(make('span'));
  [...box.children].forEach((e, i) => {
    const at = who[i] && world.at(who[i][0]), on = !!at?.seen && at.y > 70 && at.y < floor;
    e.hidden = !on; if (!on) return;
    if (e.textContent !== who[i][1]) e.textContent = who[i][1];
    e.style.transform = `translate(${Math.round(at.x)}px,${Math.round(at.y)}px) translate(-50%,-100%)`;
  });
}

// A line is a row of cards: {text, style} is a sentence and {sound} is a laugh, cough, cry or sigh.
const split = (text) => (text.match(/[^।.!?…\n]*[।.!?…\n]+|[^।.!?…\n]+$/g) || []).map((x) => x.trim()).filter((x) => /[\p{L}\p{N}]/u.test(x));
const key = () => level.id + $('#lang').value;
const fresh = () => split(level.starters[$('#lang').value].replace('{code}', [...code].join(' '))).map((text) => ({ text, style: unset() }));
const unset = () => (level.sounds.length ? 'normal' : null); // where the style is the puzzle, nothing is chosen for you
const spoken = () => cards.filter((c) => c.text);

// Cards to the text Sarvam gets. A style tag lasts until the next one, so it is only written when the style changes.
function script() {
  let now = 'normal';
  return cards.map((c) => {
    if (c.sound) return `[${c.sound.toUpperCase()}]`;
    const mark = !c.style || c.style === now ? '' : c.style === 'normal' ? `</${now}>` : `<${c.style}>`;
    now = c.style || now; return mark + c.text;
  }).join(' ');
}

function draw(focus) {
  drafts[key()] = cards;
  const noisy = level.sounds.length || cards.some((c) => c.sound), out = [], lack = level.sounds.some((k) => !cards.some((c) => c.sound === k));
  const gap = (i) => {
    const box = make('details', null, lack ? 'gap want' : 'gap'), head = make('summary', '+ Sound'), menu = make('div');
    head.setAttribute('aria-label', i ? `Add a sound after “${cards[i - 1].text || STATE[cards[i - 1].sound]}”` : 'Add a sound before the line');
    for (const k of SOUNDS) { const b = make('button', STATE[k], k); b.type = 'button'; b.onclick = () => { cards.splice(i, 0, { sound: k }); draw(); $('#say').focus(); }; menu.append(b); }
    box.append(head, menu); return box;
  };
  cards.forEach((c, i) => {
    if (noisy) out.push(gap(i));
    const e = make('div', null, `card ${c.sound || c.style || 'unset'}`);
    if (c.sound) {
      const b = make('button', 'Remove', 'plain'); b.type = 'button'; b.setAttribute('aria-label', `Remove the ${c.sound}`); b.onclick = () => { cards.splice(i, 1); draw(); };
      e.append(make('p', STATE[c.sound]), b);
    } else {
      const pick = make('div', null, 'pick'); pick.setAttribute('role', 'group'); pick.setAttribute('aria-label', `How to say “${c.text}”`);
      for (const k of STYLES) { const b = make('button', STATE[k], k); b.type = 'button'; b.setAttribute('aria-pressed', c.style === k); b.onclick = () => { c.style = k; $('#tips').textContent = ''; draw([i, k]); }; pick.append(b); }
      e.append(make('p', c.text), pick);
    }
    out.push(e);
  });
  if (noisy) out.push(gap(cards.length));
  $('#line').replaceChildren(...out);
  if (focus) [...$('#line').querySelectorAll('.card')][focus[0]]?.querySelector('.pick .' + focus[1])?.focus();
  const said = spoken(), open = said.filter((c) => !c.style);
  $('#same').hidden = !(said.length > 2 && open.length && open.length < said.length);
  $('#desk').classList.toggle('ready', !open.length && !lack);
}

function wording(on) {
  const box = $('#script');
  if (on) { typed = box.value = spoken().map((c) => c.text).join(' '); }
  else if (!$('#own').hidden) { // each sentence keeps its style, and each sound its place
    const old = spoken(), texts = split(box.value), next = texts.map((text, i) => ({ text, style: old[i] ? old[i].style : unset() }));
    let n = 0; const marks = cards.flatMap((c) => c.sound ? [[Math.min(n, next.length), c]] : (n++, []));
    if (next.length) { for (const [at, c] of marks.reverse()) next.splice(at, 0, c); cards = next; }
    draw();
  }
  $('#own').hidden = !on; $('#line').hidden = on; $('#words').textContent = on ? 'Use these words' : 'Change the words'; if (on) $('#same').hidden = true;
  if (on) box.focus();
}

// Words in another language, or Hindi in English letters, become the language Mithu speaks here. If that fails, they stay as typed.
let typed = '';
async function settle() {
  const box = $('#script'), text = box.value.trim();
  if ($('#own').hidden) return;
  let did = '';
  if (setup.writers && setup.live && text && text !== typed) {
    $('#words').disabled = true; $('#words').textContent = 'Reading your words…';
    try { const r = await api('/words', { lang: $('#lang').value, text }); box.value = r.text; did = r.did || ''; } catch (e) { did = `Your words were not translated. ${e.message}`; }
    $('#words').disabled = false;
  }
  wording(false); $('#tips').textContent = did; return did;
}

async function wish() {
  const idea = $('#wish').value.trim(), at = level, l = $('#lang').value, b = $('#write');
  if (!idea) { $('#wish').focus(); return; }
  b.disabled = true; b.textContent = 'Writing…'; $('#tips').textContent = '';
  try {
    const r = await api('/write', { level: level.id, lang: l, idea, code: level.id === 'code' ? code : null, writer: $('#writer').value });
    if (level !== at || $('#lang').value !== l || $('#own').hidden) return;
    $('#script').value = typed = r.text; wording(false); $('#tips').textContent = r.did; $('#line .card button')?.focus();
  } catch (e) { if (level === at) $('#tips').textContent = e.message; } finally { b.disabled = false; b.textContent = 'Write it for me'; }
}

// The goal and rule in the player's own language. Mithu still speaks Hindi or English.
async function reading() {
  const to = $('#reads').value || 'en-IN', x = level, put = (t) => {
    $('#brief h2').textContent = t.goal + (x.id === 'code' ? `: ${code}` : ''); $('#about1 span').textContent = t.brief; $('#about1 b').textContent = t.rule; $('#watch').textContent = t.watch;
    for (const e of [$('#brief h2'), $('#about1'), $('#watch')]) { e.lang = t === x ? 'en' : to; e.dir = 'auto'; }
    $('#aloud').hidden = t !== x && !t.aloud; $('#by').textContent = t.by ? `Translated by ${t.by}. In English: ${x.rule}` : '';
  };
  put(x);
  if (to === 'en-IN') return;
  try { x.read ??= {}; x.read[to] ??= await api('/scene', { level: x.id, to }); if (level === x && $('#reads').value === to) put(x.read[to]); }
  catch (e) { if (level === x) $('#by').textContent = `Still in English. ${e.message}`; }
}

async function voiced(path, body) { // a clip that is not a test: the goal read aloud, or Meera's answer
  const r = await fetch('/api/chupke' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || 'The clip could not be made.');
  const a = new Audio(URL.createObjectURL(await r.blob())); a.onended = () => URL.revokeObjectURL(a.src); return a;
}

async function aloud() {
  const b = $('#aloud'), at = level; b.disabled = true; $('#by').textContent = '';
  try { const a = await voiced('/scene/audio', { level: level.id, to: $('#reads').value }); if (level === at && !busy && !$('#desk').hidden) { stop(); sound = a; await a.play(); } }
  catch (e) { if (level === at) $('#by').textContent = e.message; } finally { b.disabled = false; }
}

async function meera(r) { // she answers in the scenes where the line is for her
  if (setup.demo || !setup.live || $('#mode').value !== 'sarvam' || level.listener || r.fault === 'nobody') return;
  try { const a = await voiced('/reply', { lang: $('#lang').value, outcome: r.outcome }); if (last === r && !busy) { sound = a; a.volume = 0.7; await a.play(); } } catch { /* the result says it all */ }
}

function open(x) {
  stop(); mic.cancel();
  level = x; tries = 1; code = setup.code || String(1000 + Math.floor(Math.random() * 9000));
  $('#where').textContent = `Scene ${setup.levels.indexOf(x) + 1} of ${setup.levels.length}: ${x.title}`;
  reading();
  $('#step1').textContent = x.sounds.length ? `Put the ${x.sounds.join(' and the ')} in the right place` : x.sentences > 1 ? 'Choose how Mithu says each sentence' : 'Choose how Mithu says it';
  $('#speed').hidden = !x.limit; $('#pace').value = '1';
  if (!chosen) voices();
  deal();
  world?.setLevel(x.id); if (x.limit) world?.setPatrol(x.limit);
  scenes(); edit();
}

function deal() { $('#own').hidden = true; wording(false); cards = (level.id !== 'code' && drafts[key()]) || fresh(); draw(); }

function edit() { stop(); $('#tips').textContent = ''; show('desk'); }

function voices() {
  const m = $('#mode').value, l = $('#lang').value, cast = setup.cast[m][l], order = setup.order[m][l];
  $('#voice').replaceChildren(...Object.entries(cast).map(([id, name]) => new Option(name, id)));
  $('#voice').value = order[0];
}

async function say(e) {
  e?.preventDefault();
  if (busy) return;
  if (!$('#own').hidden) { busy = true; try { await settle(); } finally { busy = false; } }
  if (!spoken().length) { $('#tips').textContent = 'Mithu needs something to say.'; return; }
  if (spoken().some((c) => !c.style)) { $('#tips').textContent = 'First choose Whisper, Full voice or Shout for every sentence.'; $('#line .unset button')?.focus(); return; }
  busy = true;
  const m = $('#mode').value, l = $('#lang').value, v = $('#voice').value;
  $('#tips').textContent = ''; $('#say').disabled = $('#mic').disabled = true; $('#say').textContent = 'Mithu is on his way…'; world?.thinking(true);
  try {
    const r = await api('/turn', { mode: m, level: level.id, script: script(), voice: v, lang: l, pace: +$('#pace').value, code: level.id === 'code' ? code : null, attempt: tries });
    await drawn; world?.thinking(false);
    if (r.outcome === 'edit') { if (r.cards) { cards = r.cards.map((c) => ({ ...c })); draw(); } $('#tips').textContent = r.tips.join(' '); return; }
    const o = setup.order[m][l]; o.push(...o.splice(o.indexOf(v), 1)); // the next scene gets another voice
    last = r;
    await perform(r);
    finish(r);
  } catch (err) {
    world?.thinking(false); show('desk'); $('#tips').textContent = err.message;
  } finally { busy = false; $('#say').disabled = false; $('#mic').disabled = !setup.live || !mic.ready(); $('#say').textContent = 'Send Mithu'; }
}

// The player acts the line. The first time, Mithu also needs to hear their normal voice, to know what is a whisper for them.
const mine = () => { try { return JSON.parse(sessionStorage.getItem('chupke-normal')); } catch { return null; } };

async function act() {
  if (busy || take) return;
  if (!$('#own').hidden) { take = true; try { await settle(); } finally { take = null; } }
  const base = mine();
  $('#booth h2').textContent = base ? 'Act it out' : 'First, your normal voice';
  $('#cue').textContent = base ? (level.sounds.length ? `Say it exactly as Mithu should. Really ${level.sounds.join(' and ')}, out loud, where it belongs.` : 'Say it exactly as Mithu should. If it must be a whisper, whisper.')
    : 'Read this the way you talk to a friend. Mithu only needs it once.';
  $('#read').textContent = base ? spoken().map((c) => c.text).join(' ') : setup.normal[$('#lang').value];
  $('#keep').textContent = base ? 'Your recording goes to Sarvam to find the words. It is not saved.' : 'This recording stays on this computer and is not saved.';
  $('#done').disabled = false; $('#done').textContent = "I'm done"; $('#tips').textContent = '';
  let quit = false, more = false; $('#cancel').onclick = () => { quit = true; take = null; mic.cancel(); world?.acting?.(false); edit(); };
  show('booth'); take = true;
  try {
    const rec = await mic.record((v) => { $('#vu i').style.transform = `scaleX(${v})`; }, 24, () => $('#done').click());
    if (quit) return rec.cancel();
    world?.acting?.(true); $('#done').focus();
    await new Promise((ok) => { $('#done').onclick = ok; });
    if (quit) return;
    $('#done').disabled = true; $('#done').textContent = 'Mithu is listening…';
    const audio = await rec.stop(); world?.acting?.(false);
    const r = await api('/act', { audio, level: level.id, lang: $('#lang').value, lines: spoken().map((c) => c.text), base });
    if (quit) return;
    take = null;
    if (r.base) { sessionStorage.setItem('chupke-normal', JSON.stringify(r.base)); more = true; return; }
    cards = r.cards; draw(); show('desk'); $('#line').classList.remove('new'); void $('#line').offsetWidth; $('#line').classList.add('new');
    $('#tips').textContent = 'This is how Mithu heard you. Send him, or change it with the buttons.'; $('#say').focus();
  } catch (e) {
    if (quit) return;
    show('desk'); $('#tips').textContent = e.name === 'NotAllowedError' ? 'The microphone is blocked. Allow it for this page, or use the buttons instead.' : e.name === 'NotFoundError' ? 'No microphone was found. Use the buttons instead.' : e.message;
  } finally { if (!quit) { take = null; mic.cancel(); world?.acting?.(false); if (more) act(); } }
}

let sound;
function stop() { playing++; sound?.pause(); sound = null; clearInterval(poll); }

// Plays the clip and moves everything from the audio's own clock.
async function perform(r, replay = false) {
  stop();
  const mine = playing, audio = sound = new Audio(clip(`/api/chupke/turn/${r.id}/audio`));
  $('#lines').replaceChildren(...r.parts.map((p) => make('li', p.text)));
  $('#strip').replaceChildren(...r.moments.map((m) => make('span', null, m.state)), make('i'));
  const cells = $('#strip').children, rows = $('#lines').children, needle = $('#needle');
  $('#meter').hidden = false;
  if (!replay) { show('play'); world?.setLevel(level.id); if (level.limit) world?.setPatrol(level.limit); }
  await new Promise((ok, no) => { audio.oncanplaythrough = ok; audio.onerror = () => no(new Error('The clip could not be played.')); audio.load(); });
  if (!replay) world?.startLine(r.duration);
  await audio.play().catch(() => { throw new Error('Your browser blocked the sound. Allow sound for this page and try again.'); });
  let angle = -90, next = 0, shown = 0;
  await new Promise((done) => {
    let over = false;
    const end = () => { if (!over) { over = true; done(); } };
    audio.onended = end; audio.onpause = end;
    (function frame() {
      if (over || mine !== playing) return end();
      const t = audio.currentTime, i = Math.min(r.moments.length - 1, Math.round(t / 0.05)), m = r.moments[i];
      if (!replay) {
        world?.update({ t, duration: r.duration, state: m.state, level: m.level });
        for (; next < r.events.length && r.events[next].t <= t; next++) {
          const ev = r.events[next]; happen(ev);
          if (ev.state === 'awake') setTimeout(() => { if (mine === playing) audio.pause(); }, 700); // caught: the line is cut short
        }
      }
      const want = m.p ? m.p.reduce((a, p, k) => a + p * PLACE[k], 0) : -90;
      angle += (want - angle) * 0.2; needle.style.transform = `rotate(${angle}deg)`;
      $('#meter').dataset.state = m.state; if ($('#now').textContent !== STATE[m.state]) $('#now').textContent = STATE[m.state];
      for (; shown <= i; shown++) cells[shown].classList.add('on');
      $('#strip i').style.left = `${100 * t / r.duration}%`;
      r.parts.forEach((p, k) => rows[k].toggleAttribute('data-on', t >= p.start - 0.05 && t <= p.end + 0.2));
      requestAnimationFrame(frame);
    })();
  });
  if (mine !== playing) return;
  if (!replay) for (; next < r.events.length; next++) if (r.events[next].t <= audio.currentTime + 0.3) happen(r.events[next]);
}

function happen(ev) { if (ev.cue) world?.cue?.(ev.cue); else world?.guard(ev.guard, ev.state); }

function card(el, title, score) {
  el.replaceChildren();
  const h = make('h3', title); h.append(make('span', `${score.total} of 100`)); el.append(h);
  const dl = make('dl');
  for (const s of score.rows) { const dt = make('dt', s.name); dt.append(make('span', `${s.got}/${s.of}`)); dl.append(dt, make('dd', s.note)); }
  el.append(dl);
}

async function finish(r) {
  if (last !== r) return;
  if (level.id === 'code') { world?.lock(r.digits || ''); await new Promise((ok) => setTimeout(ok, 1500)); }
  await world?.finish(r.outcome);
  if (last !== r) return;
  if (r.outcome === 'success') { best[level.id] = Math.max(best[level.id] || 0, r.you.total); localStorage.setItem('chupke-best', JSON.stringify(best)); }
  if (r.outcome === 'caught') tries++;
  scenes();
  const all = setup.levels.every((x) => best[x.id]);
  $('#result').dataset.outcome = r.outcome;
  $('#result h2').textContent = r.outcome === 'retry' && r.fault === 'nobody' ? 'Too close to call' : r.headline;
  $('#why').textContent = r.detail + (r.outcome === 'retry' ? ' This try is free.' : r.outcome === 'caught' ? ` ${level.rule}` : '') + (r.outcome === 'success' && all ? ` All ${setup.levels.length} scenes done, ${Object.values(best).reduce((a, b) => a + b)} of ${setup.levels.length * 100} points.` : '');
  const slip = r.outcome === 'retry';
  $('#retry').textContent = slip ? 'Send him again' : r.outcome === 'caught' ? 'Fix my line' : 'Play it again';
  $('#change').hidden = !slip;
  const chip = (name, ok, text) => { const e = make('p', null, ok == null ? 'maybe' : ok ? 'yes' : 'no'); e.append(make('b', name), make('span', text)); return e; };
  $('#blame').replaceChildren(chip('Your choice', r.fault !== 'you', r.fault === 'you' ? 'wrong for this scene' : 'right'),
    chip("Mithu's voice", r.fault === 'voice' ? false : r.fault === 'nobody' ? null : r.fault === 'you' ? (r.parts.some((p) => p.ok === false) ? false : true) : true,
      r.fault === 'voice' ? 'slipped' : r.fault === 'nobody' ? 'hard to tell' : r.parts.some((p) => p.ok === false) ? 'slipped too' : 'did as told'));
  $('#retry').className = r.outcome === 'success' ? '' : 'go'; $('#next').className = r.outcome === 'success' ? 'go' : '';
  r.you ? card($('#you'), 'Your directing', r.you) : $('#you').replaceChildren();
  r.voice ? card($('#them'), "Mithu's voice", r.voice) : $('#them').replaceChildren();
  $('#scores').hidden = !r.you; $('#scores').open = false; if (r.you) $('#scores summary').textContent = `You ${r.you.total} of 100, Mithu's voice ${r.voice.total} of 100`;
  const NOTE = { ok: (s) => s.status === 'ok' ? `${STATE[s.kind]}, as you asked` : 'Mournful enough to scare him', missing: () => 'It never came', moved: () => 'It came in the wrong place', other: (s) => `It sounded like a ${s.heard}`, unclear: () => 'Too close to call' };
  const row = (text, ok, note) => { const li = make('li', null, ok == null ? 'maybe' : ok ? 'yes' : 'no'); li.append(make('span', text), make('small', note)); return li; };
  const low = (x) => STATE[x].toLowerCase(), wrong = (p) => p.asked !== p.need && p.need && p.heard !== p.need;
  const items = r.parts.map((p) => row(p.text, wrong(p) ? false : p.quiet ? true : p.heard === 'unclear' ? null : p.heard === p.asked || p.ok,
    wrong(p) ? `You asked for a ${low(p.asked)}. This scene needs a ${low(p.need)}` : p.quiet ? 'Quiet enough for him' : p.heard === 'unclear' ? 'Too close to call' : p.heard === p.asked ? `${STATE[p.heard]}, as you asked` : p.ok ? STATE[p.heard] : `You asked for a ${low(p.asked)}. Mithu used a ${low(p.heard)}`));
  for (const s of [...(r.sounds || [])].sort((a, b) => a.pos - b.pos).reverse()) items.splice(s.pos, 0, row(STATE[s.kind], s.game === 'ok' ? true : s.game === 'unclear' ? null : false, NOTE[s.game](s)));
  $('#heard').replaceChildren(...items);
  const h = $('#notes'); h.replaceChildren();
  if (r.transcript != null) h.append(make('p', `${level.listener || 'Meera'} heard: “${r.transcript}”`));
  if (r.note) h.append(make('p', r.note));
  for (const w of r.warnings || []) h.append(make('p', `Sarvam said: ${w}`));
  $('#again').textContent = r.fault === 'you' ? "Your choice did not fit the scene. That is never counted against the voice." : r.fault === 'nobody' ? 'Our two judges were not sure, so we blame nobody.' : r.fault === 'voice' ? 'The voice did not do what it was told. The clip is saved for Sarvam.' : 'The voice did what it was told. The clip is saved as one that worked.';
  if (r.retesting) follow(r);
  show('result'); $('#result').focus({ preventScroll: true });
  setTimeout(() => meera(r), 300);
}

// After a slip: is it a real bug, and what makes it go away?
function follow(r) {
  clearInterval(poll);
  const look = async () => {
    const d = await api(`/turn/${r.id}/retests`).catch(() => null);
    if (last !== r) return clearInterval(poll);
    if (!d) return;
    const same = d.rows.filter((x) => x.kind === 'same'), bad = same.filter((x) => x.failed).length, tried = d.rows.filter((x) => x.kind.startsWith('fix:') && x.failed != null);
    const best = Object.keys(d.names).map((k) => { const t = tried.filter((x) => x.kind === 'fix:' + k); return { name: d.names[k], clip: t.find((x) => !x.failed)?.id, n: t.length, ok: t.filter((x) => !x.failed).length }; }).filter((x) => x.ok).sort((a, b) => b.ok / b.n - a.ok / a.n)[0];
    $('#again').textContent = same.length < r.retesting && d.running ? `Was that bad luck or a real bug? Sending the same line again, ${same.length} of ${r.retesting}.`
      : !d.running && !bad ? (same.length ? `The same line was fine ${same.length} more times, so this was bad luck.` : 'This line could not be checked again.')
      : `The same line went wrong again in ${bad} of ${same.length} tries. ` + (d.running ? 'Now looking for what fixes it.' : tried.length ? (best ? `What helped most: ${best.name}, right in ${best.ok} of ${best.n}.` : 'Nothing we tried fixed it.') + ' Saved in Insights.' : 'Saved in Insights.');
    if (!d.running) {
      clearInterval(poll);
      if (best && bad) { const b = make('button', 'Hear the version that worked'); b.type = 'button'; b.onclick = () => { if (busy) return; sound?.pause(); sound = new Audio(clip(`/api/chupke/retest/${best.clip}/audio`)); sound.play().catch(() => {}); }; $('#again').append(make('br'), b); }
    }
  };
  look(); poll = setInterval(look, 1500);
}

(async () => {
  try { setup = await api(''); } catch (e) { $('#loading').remove(); $('#fail').hidden = false; $('#fail').textContent = `The game could not start: ${e.message}`; return; }
  try {
    const load = () => import('./world.js');
    const { World } = await load().catch(load); // one more try if a file did not arrive
    world = new World($('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches });
  } catch (e) { console.error(e); $('#fail').hidden = false; $('#fail').textContent = 'The 3D scene needs WebGL, which this browser has switched off. You can still play with sound and the meter.'; }
  if (!setup.live) { $('#mode').value = 'practice'; $('#mode').options[0].disabled = true; $('#mode').options[0].text = 'Sarvam, needs a key'; }
  drawn = new Promise((ok) => { (function wait() { if (!world || world.renderer.info.render.frame > 1) { $('#loading').remove(); ok(); } else requestAnimationFrame(wait); })(); });
  if (localStorage.getItem('chupke-lang')) $('#lang').value = localStorage.getItem('chupke-lang');
  const extra = setup.live && !setup.demo; $('#tongue').hidden = $('#idea').hidden = $('#any').hidden = $('#pens').hidden = !extra;
  if (extra) {
    $('#writer').replaceChildren(...Object.entries(setup.writers).map(([k, name]) => new Option(name, k)));
    $('#reads').replaceChildren(...Object.entries(setup.reads).map(([k, name]) => new Option(name, k))); $('#reads').value = localStorage.getItem('chupke-reads') || 'en-IN';
    $('#reads').onchange = () => { localStorage.setItem('chupke-reads', $('#reads').value); stop(); reading(); };
    $('#aloud').onclick = aloud; $('#write').onclick = wish; $('#wish').onkeydown = (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); wish(); } };
  }
  voices();
  $('#desk').onsubmit = say;
  $('#mode').onchange = voices;
  $('#lang').onchange = () => { chosen = false; voices(); deal(); sessionStorage.removeItem('chupke-normal'); tongue(); };
  const tongue = () => document.querySelectorAll('[data-lang]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.lang === $('#lang').value)); tongue();
  document.querySelectorAll('[data-lang]').forEach((b) => { b.onclick = () => { $('#lang').value = b.dataset.lang; localStorage.setItem('chupke-lang', b.dataset.lang); $('#lang').onchange(); }; });
  $('#same').onclick = () => { const k = spoken().find((c) => c.style).style; spoken().forEach((c) => { c.style ??= k; }); draw(); $('#say').focus(); };
  $('#ask').onclick = () => { $('#begin').textContent = 'Back to the game'; $('#help').showModal(); };
  $('#help').onclose = () => localStorage.setItem('chupke-met', 1);
  $('#voice').onchange = () => { chosen = true; };
  $('#words').onclick = () => $('#own').hidden ? wording(true) : settle();
  $('#mic').onclick = act; $('#relearn').onclick = () => { sessionStorage.removeItem('chupke-normal'); $('#settings').open = false; act(); };
  if (!setup.live || !mic.ready()) { $('#mic').disabled = $('#relearn').disabled = true; $('#mic').title = setup.live ? 'This browser cannot record here' : 'Needs a Sarvam key'; }
  document.addEventListener('click', (e) => document.querySelectorAll('#desk details[open]').forEach((d) => { if (!d.contains(e.target)) d.open = false; }));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') document.querySelectorAll('#desk details[open]').forEach((d) => { d.open = false; }); });
  $('#script').onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); settle(); } };
  $('#retry').onclick = () => { world?.setLevel(level.id); if (level.limit) world?.setPatrol(level.limit); const again = last?.outcome === 'retry'; last = null; edit(); if (again) say(); else $('#line .card button')?.focus(); };
  $('#change').onclick = () => { last = null; edit(); $('#line .card button')?.focus(); };
  $('#next').onclick = () => { last = null; open(setup.levels[(setup.levels.indexOf(level) + 1) % setup.levels.length]); };
  $('#replay').onclick = async () => { if (!last || busy) return; busy = true; const r = last; try { await perform(r, true); } catch (e) { $('#why').textContent = e.message; } finally { busy = false; $('#meter').hidden = true; if (last === r && r.retesting) follow(r); } };
  window.chupke = { get world() { return world; } };
  open(setup.levels.find((x) => best[x.id] == null) || setup.levels[0]); // carry on where you stopped
  tags();
  if (!localStorage.getItem('chupke-met')) $('#help').showModal();
})();
