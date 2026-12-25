const $ = (s) => document.querySelector(s);
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const STATE = { whisper: 'Whisper', normal: 'Full voice', shout: 'Shout', unclear: 'Not sure', silence: 'Pause', laugh: 'Laugh', cry: 'Cry', sigh: 'Sigh', cough: 'Cough' };
const PLACE = [-68, 0, 68]; // needle angle for whisper, normal and shout
const best = JSON.parse(localStorage.getItem('chupke-best') || '{}');
const drafts = {};
let setup, level, code, tries = 1, world, drawn, last, busy = false, playing = 0, poll;

async function api(path, body) {
  const r = await fetch('/api/chupke' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong on the server. Look at its terminal window.');
  return data;
}

function show(id) { for (const s of ['desk', 'play', 'result']) $('#' + s).hidden = s !== id; $('#meter').hidden = id !== 'play'; }

function scenes() {
  $('#scenes').replaceChildren(...setup.levels.map((x) => {
    const b = make('button', x.title); b.type = 'button';
    b.setAttribute('aria-current', x === level);
    if (best[x.id]) b.append(make('b', best[x.id]));
    b.onclick = () => { if (!busy) open(x); };
    return b;
  }));
  $('#scenes [aria-current=true]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
}

const starter = () => level.starters[$('#lang').value].replace('{code}', [...code].join(' '));

function open(x) {
  stop();
  level = x; tries = 1; code = String(1000 + Math.floor(Math.random() * 9000));
  $('#brief h2').textContent = x.title + (x.id === 'code' ? ': ' + code : '');
  $('#brief p').textContent = `${x.brief} ${x.tip}`;
  $('#script').value = x.id === 'code' ? starter() : drafts[x.id + $('#lang').value] ?? starter();
  world?.setLevel(x.id); if (x.limit) world?.setPatrol(x.limit);
  scenes(); edit();
}

function edit() { stop(); $('#tips').textContent = ''; show('desk'); }

function voices() {
  const cast = setup.cast[$('#mode').value][$('#lang').value];
  $('#voice').replaceChildren(...Object.entries(cast).map(([id, name]) => new Option(name, id)));
}

// Put the tag in front of the sentence the cursor is in.
function tag(name) {
  const box = $('#script'), text = box.value, at = box.selectionStart;
  const before = text.slice(0, at).match(/^[\s\S]*[।.!?…\n]\s*(?=[^।.!?…\s])/), from = before ? before[0].length : 0;
  const rest = text.slice(from).replace(/^(\s*<\/?(whisper|shout)>)+\s*/, '');
  const open = [...text.slice(0, from).matchAll(/<(\/?)(whisper|shout)>/g)].pop();
  const mark = name ? `<${name}>` : open && !open[1] ? `</${open[2]}>` : '';
  box.value = (text.slice(0, from) + mark + rest).slice(0, 500);
  box.focus(); box.selectionStart = box.selectionEnd = Math.min(box.value.length, from + mark.length + rest.search(/[।.!?…]|$/));
}

// Put a sound where the cursor is, between two words.
function addSound(name) {
  const box = $('#script'), text = box.value; let at = box.selectionStart;
  while (at < text.length && /\S/.test(text[at]) && at > 0 && /\S/.test(text[at - 1])) at++;
  const left = text.slice(0, at).trimEnd(), right = text.slice(at).trimStart(), mark = `[${name}]`;
  box.value = ((left ? left + ' ' : '') + mark + (right ? ' ' + right : '')).slice(0, 500);
  box.focus(); box.selectionStart = box.selectionEnd = Math.min(box.value.length, (left ? left.length + 1 : 0) + mark.length);
}

async function say(e) {
  e.preventDefault();
  if (busy) return;
  const script = $('#script').value.trim();
  if (!script) { $('#tips').textContent = 'Write what you want to say first.'; return; }
  busy = true; drafts[level.id + $('#lang').value] = script;
  $('#tips').textContent = ''; $('#say').disabled = true; $('#say').textContent = 'Taking a breath…'; world?.thinking(true);
  try {
    const r = await api('/turn', { mode: $('#mode').value, level: level.id, script, voice: $('#voice').value, lang: $('#lang').value, pace: +$('#pace').value, code: level.id === 'code' ? code : null, attempt: tries });
    await drawn; world?.thinking(false);
    if (r.outcome === 'edit') { $('#tips').textContent = r.tips.join(' '); return; }
    last = r;
    await perform(r);
    finish(r);
  } catch (err) {
    world?.thinking(false); show('desk'); $('#tips').textContent = err.message;
  } finally { busy = false; $('#say').disabled = false; $('#say').textContent = 'Say it'; }
}

let sound;
function stop() { playing++; sound?.pause(); sound = null; clearInterval(poll); }

// Plays the clip and moves everything from the audio's own clock.
async function perform(r, replay = false) {
  stop();
  const mine = playing, audio = sound = new Audio(`/api/chupke/turn/${r.id}/audio`);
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
  $('#why').textContent = r.detail + (r.outcome === 'retry' ? ' This try does not count against you.' : '') + (r.outcome === 'success' && all ? ` All ${setup.levels.length} scenes done, ${Object.values(best).reduce((a, b) => a + b)} of ${setup.levels.length * 100} points.` : '');
  $('#retry').textContent = r.outcome !== 'success' ? 'Try again' : r.you.total === 100 ? 'Play again' : 'Improve my score';
  $('#retry').className = r.outcome === 'success' ? '' : 'go'; $('#next').className = r.outcome === 'success' ? 'go' : '';
  r.you ? card($('#you'), 'Your direction', r.you) : $('#you').replaceChildren();
  r.voice ? card($('#them'), 'The voice', r.voice) : $('#them').replaceChildren();
  const h = $('#heard'); h.replaceChildren(make('h3', 'What the guard heard'));
  const ul = make('ul');
  for (const p of r.parts) {
    const li = make('li', p.text + ' ', p.heard);
    li.append(make('br'), make('small', p.heard === 'unclear' ? 'Not sure' : p.heard === p.asked || p.ok ? STATE[p.heard] : `You asked: ${STATE[p.asked].toLowerCase()}. It came out: ${STATE[p.heard].toLowerCase()}`)); ul.append(li);
  }
  const NOTE = { ok: (s) => s.status === 'ok' ? STATE[s.kind] : 'Mournful enough to scare him', missing: () => 'It never came', moved: () => 'It came in the wrong place', other: (s) => `It sounded like a ${s.heard}`, unclear: () => 'Not sure' };
  for (const s of r.sounds || []) {
    const li = make('li', `You asked for a ${s.kind} `, s.game === 'ok' ? s.kind : s.game === 'unclear' ? 'unclear' : 'shout');
    li.append(make('br'), make('small', NOTE[s.game](s))); ul.append(li);
  }
  h.append(ul);
  if (r.transcript != null) h.append(make('p', `${level.listener || 'Meera'} heard: “${r.transcript}”`));
  if (r.note) h.append(make('p', r.note));
  for (const w of r.warnings || []) h.append(make('p', `Sarvam said: ${w}`));
  $('#again').textContent = '';
  if (r.retesting) follow(r);
  show('result'); $('#result').focus({ preventScroll: true });
}

function follow(r) {
  clearInterval(poll);
  const look = async () => {
    const rows = (await api(`/turn/${r.id}/retests`).catch(() => [])).filter((x) => x.kind === 'same');
    if (last !== r) return clearInterval(poll);
    const bad = rows.filter((x) => x.failed).length;
    $('#again').textContent = rows.length < r.retesting ? `Checking if this is a real bug: sent the same line again ${rows.length} of ${r.retesting} times.`
      : `Sent the same line ${r.retesting} more times. It went wrong in ${bad} of them. Saved in Findings.`;
    if (rows.length >= r.retesting) clearInterval(poll);
  };
  look(); poll = setInterval(look, 1500);
}

(async () => {
  try { setup = await api(''); } catch (e) { $('#loading').remove(); $('#fail').hidden = false; $('#fail').textContent = `The game could not start: ${e.message}`; return; }
  try {
    const load = () => import('/static/chupke/world.js');
    const { World } = await load().catch(load); // one more try if a file did not arrive
    world = new World($('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches });
  } catch (e) { console.error(e); $('#fail').hidden = false; $('#fail').textContent = 'The 3D scene needs WebGL, which this browser has switched off. You can still play with sound and the meter.'; }
  if (!setup.live) { $('#mode').value = 'practice'; $('#mode').options[0].disabled = true; $('#mode').options[0].text = 'Sarvam, needs a key'; }
  drawn = new Promise((ok) => { (function wait() { if (!world || world.renderer.info.render.frame > 1) { $('#loading').remove(); ok(); } else requestAnimationFrame(wait); })(); });
  voices();
  $('#desk').onsubmit = say;
  $('#mode').onchange = voices;
  $('#lang').onchange = () => { voices(); $('#script').value = level.id === 'code' ? starter() : drafts[level.id + $('#lang').value] ?? starter(); };
  document.querySelectorAll('[data-tag]').forEach((b) => { b.onclick = () => tag(b.dataset.tag); });
  document.querySelectorAll('[data-sound]').forEach((b) => { b.onclick = () => addSound(b.dataset.sound); });
  $('#script').onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('#desk').requestSubmit(); } };
  $('#retry').onclick = () => { world?.setLevel(level.id); if (level.limit) world?.setPatrol(level.limit); last = null; edit(); $('#script').focus(); };
  $('#next').onclick = () => { last = null; open(setup.levels[(setup.levels.indexOf(level) + 1) % setup.levels.length]); };
  $('#replay').onclick = async () => { if (!last || busy) return; busy = true; const r = last; try { await perform(r, true); } catch (e) { $('#why').textContent = e.message; } finally { busy = false; $('#meter').hidden = true; if (last === r && r.retesting) follow(r); } };
  window.chupke = { get world() { return world; } };
  open(setup.levels[0]);
})();
