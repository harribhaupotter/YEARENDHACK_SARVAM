import { $, cap, el, p } from '/static/clip.js';
const spell = {}; // word: how it sounds, given by the author
let stories = [], shown = '';
const player = (run, name, title) => el('div', {}, el('h4', { textContent: title }), el('audio', { controls: true, preload: 'none', src: `/api/narrate/${run}/${name}.wav` }));
const say = (issues) => issues.map((i) => `${i.name}: ${i.note}`).join('. ');
const stat = (value, label) => el('div', {}, el('b', { textContent: value }), label);

function choose() {
  const s = stories[$('#story').value];
  $('#text').value = s.text; $('#lang').value = s.lang; $('#credit').textContent = s.credit ?? '';
  for (const k in spell) delete spell[k];
}

function ask(word) { // a wrong name cannot be guessed, so the author writes it as it sounds
  const box = el('input', { type: 'text', value: spell[word] ?? '' }), go = el('button', { textContent: 'Try this spelling' });
  box.setAttribute('aria-label', `How ${word} sounds`); box.placeholder = 'For example: Raghu nath puram';
  go.onclick = () => { if (box.value.trim()) { spell[word] = box.value.trim(); read(); } else box.focus(); };
  box.onkeydown = (e) => { if (e.key === 'Enter') go.click(); };
  return el('div', { className: 'row' }, el('span', { textContent: `Write “${word}” the way it sounds:` }), box, go);
}

function part(d, run, n, text) {
  if (!d.before.length) return el('p', { className: 'fine', textContent: `Part ${n + 1}: nothing found. ${d.script.slice(0, 90)}${d.script.length > 90 ? '…' : ''}` });
  const open = d.after.length > 0, item = el('div', { className: 'item' }, el('p', { className: `state ${open ? 'open' : 'fixed'}`, textContent: `Part ${n + 1}: ${open ? 'needs you' : 'repaired'}` }), p(d.script, 'want'));
  item.append(el('ol', {}, el('li', { textContent: `First reading. ${say(d.before)}` }), ...d.steps.map((s) => el('li', { textContent: `${s.what}. ${s.issues.length ? say(s.issues) : 'Nothing wrong was found.'}` }))));
  item.append(el('div', { className: 'voices' }, player(run, `${n}-before`, 'Before'), d.changed && player(run, `${n}-after`, 'After')));
  const words = new Set(d.after.filter((i) => i.kind === 'misread').map((i) => i.word)); // as written in the script, not in lower case
  for (const w of text.match(/[\p{L}\p{M}\p{N}\u200c\u200d]+/gu) ?? []) if (words.delete(w.toLowerCase()) || words.delete(w)) item.append(ask(w));
  return item;
}

async function read() {
  const text = $('#text').value.trim(); if (!text) { $('#state').textContent = 'Choose or write a story first.'; return; }
  $('#go').disabled = true; $('#state').textContent = 'Reading, checking and repairing…';
  const r = await fetch('/api/narrate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, lang: $('#lang').value, say_as: spell, plant: $('#plant').checked }) }).catch(() => null);
  const d = await r?.json().catch(() => null); $('#go').disabled = false;
  if (!r?.ok) { $('#state').textContent = typeof d?.detail === 'string' ? d.detail : 'That did not work. Try again.'; return; }
  $('#state').textContent = '';
  $('#stats').replaceChildren(stat(`${d.wrong_before} of ${d.parts.length}`, 'parts wrong before'), stat(`${d.wrong_after} of ${d.parts.length}`, 'parts wrong after'), stat(`+${Math.round(100 * d.sent.repair / d.sent.first)}%`, 'text sent for repairs'),
    ...(d.planted ? [stat(`${d.planted.caught} of ${d.planted.planted}`, 'mistakes caught'), stat(`${d.planted.false} of ${d.planted.clean}`, 'good parts flagged')] : []));
  for (const x of ['before', 'after']) $(`#${x}`).src = `/api/narrate/${d.id}/${x}.wav`;
  $('#parts').replaceChildren(...d.parts.map((x, n) => part(x, d.id, n, x.script)));
  $('#result').hidden = false; if (shown !== text) $('#result').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); shown = text;
}

const d = await (await fetch('/api/narrate/stories')).json(); stories = d.stories;
$('#lang').append(...d.langs.map((x) => el('option', { value: x, textContent: cap(x) })));
$('#story').append(...stories.map((s, i) => el('option', { value: i, textContent: `${cap(s.lang)}: ${s.name}` })));
$('#story').onchange = choose; $('#go').onclick = read; choose();
