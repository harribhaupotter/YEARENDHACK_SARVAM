import { $, cap, clip, el, p } from '/static/clip.js';
const pct = (x) => `${Math.round(x * 100)}%`, of = (r) => `${r.k} of ${r.n}`, range = (r) => `${pct(r.range[0])} to ${pct(r.range[1])}`;
const KIND = { words: 'wrong words', count: 'wrong number of repeats', gap: 'long silence', tail: 'silence at the end', silent: 'no sound', length: 'odd length', distorted: 'distorted', status: 'unexpected answer from the server' };
const h = (text) => el('h2', { textContent: text });
const table = (cls, head, rows) => el('div', { className: 'scroll' }, el('table', { className: cls }, el('thead', {}, el('tr', {}, ...head.map((t) => el('th', { textContent: t, scope: 'col' })))), el('tbody', {}, ...rows)));
const tr = (name, ...cells) => el('tr', {}, el('th', { textContent: name, scope: 'row' }), ...cells.map((c) => (c instanceof Node ? el('td', {}, c) : el('td', { textContent: c ?? '–' }))));

// Darker means more marked takes. Every cell also shows the count.
const step = (k, n) => (!k ? 0 : k / n < 0.1 ? 1 : k / n < 0.25 ? 2 : k / n < 0.5 ? 3 : 4);
const cell = (r) => (r ? el('span', { className: 'b' + step(r.k, r.n), textContent: `${r.k}/${r.n}`, title: `${r.k} of ${r.n} takes marked (${pct(r.k / r.n)})` }) : el('span', { className: 'none', textContent: '–', title: 'Not tested' }));

function wide(d) {
  if (!d.table.length) return [];
  const key = el('div', { className: 'key' }, ...['none', 'under 10%', '10–24%', '25–49%', '50% or more'].map((t, i) => el('span', {}, el('i', { className: 'b' + i }), t)));
  return [h('The wide test'), p('Marked takes out of all takes, for each kind of text. This finds suspects. It does not prove anything yet.'),
    table('grid', ['', 'All', ...d.langs.map(cap)], d.table.map((t) => tr(cap(t.what), cell(t.all), ...d.langs.map((l) => cell(t.langs[l]))))), key,
    d.unread > 0 && p(`${d.unread} clips are not counted, because the two readers that compare script and transcript could not agree.`, 'note')];
}

const short = (s = '') => (s.length > 90 ? s.slice(0, 88) + '…' : s);
function repeats(d) {
  if (!d.repeats.length) return [];
  const item = (r) => {
    const box = el('details', { className: 'item' }, el('summary', {}, el('span', { className: 'rate', textContent: of(r.rate) }), ` ${cap(r.lang)}, ${r.cat}. `, el('span', { className: 'note', textContent: short(r.clips[0]?.flags[0]?.note) })), p(r.script, 'said'), r.explain?.means && p(`Rough meaning, by Sarvam Translate: ${r.explain.means}`, 'note'),
      p(`True rate: ${range(r.rate)}. ${Object.entries(r.kinds).map(([k, n]) => `${cap(KIND[k] ?? k)}: ${n}`).join(', ')}.${r.second.n ? ` A second transcriber found a problem in ${of(r.second)} of the marked clips it checked.` : ''}`));
    box.addEventListener('toggle', () => box.open && !box.querySelector('.clip') && box.append(...r.clips.map((c) => clip(c))));
    return box;
  };
  const yes = d.repeats.filter((r) => r.breaks), no = d.repeats.filter((r) => !r.breaks);
  return [h('The worst texts, with fresh takes'), p('The takes that chose a text are not counted here. A text is on the first list when its true rate of marked takes is above 10%, even at the low end of the range.'),
    ...(yes.length ? yes.map(item) : [p('No text stayed above 10%.')]), no.length > 0 && el('details', { className: 'group' }, el('summary', { textContent: `${no.length} texts that did not hold up` }), ...no.map(item))];
}

const TEST = { swap: 'Test word: say "Elephant" for "Zebra"' }, WAY = { 'as it is': 'As written', dictionary: 'With a pronunciation dictionary', 'written another way': 'Spelled another way' };
function fixes(list) {
  if (!list.length) return [];
  return [h('How to fix a word'), p('The same sentence, sent in different ways. Sarvam says its pronunciation dictionary is for v3 and v4 Flash, but it works on the new model too.'),
    table('plain', ['Word', 'Sent', 'Said correctly', 'True rate'], list.map((f) => tr(TEST[f.test] ?? f.test, WAY[f.arm] ?? f.arm, of(f), range(f))))];
}

const NAMES = { code: 'The code', fade: 'Where the whisper stopped', sound: 'Which sound', emotion: 'Which emotion', join: 'Which message was joined' };
function ears(x) {
  const rows = Object.entries(x.kinds).map(([k, t]) => tr(NAMES[k], String(t.answers), String(t.people), t.right ? `${of(t.right)} (${range(t.right)})` : t.held ? `${of(t.held)} heard a whisper to the end` : '–', t.chance == null ? '–' : t.chance < 0.01 ? 'under 1%' : pct(t.chance), t.machine ? of(t.machine) : '–', t.agree.n ? of(t.agree) : '–'));
  return [h('What people heard'), rows.length ? p(`${x.people} listeners, ${x.left_out} left out because they missed too many control clips.`) : p('Nobody has judged a clip yet. The clips are ready in all 11 languages.'),
    rows.length ? table('plain', ['Question', 'Answers', 'People', 'Heard what was asked for', 'By guessing', 'Same as the computer', 'Pairs who agree'], rows) : el('a', { className: 'btn', href: '/chupke/listen', textContent: 'Listen and judge' })];
}

const ARM = { whisper: 'whispered', normal: 'normal voice', shout: 'shouted', once: 'one whisper tag at the start', each: 'a whisper tag on every sentence' };
function machine(x) {
  if (!x.machine.length) return [];
  return [h('What the computer thinks of the same clips'), p('Compare this with the ears above before you trust it.'),
    table('plain', ['Scene', 'Asked for', 'Right', 'Wrong', 'Not sure'], x.machine.map((m) => tr(NAMES[m.kind], cap(ARM[m.arm] ?? m.arm), String(m.right), String(m.wrong), String(m.unclear))))];
}

function chapters(c) {
  if (!c) return [];
  const say = (v, unit) => (v ? `${v.seam} ${unit} at joins, ${v.inside} inside` : '–'), sure = (v) => (v.luck < 0.05 ? 'More than chance would give.' : 'No more than chance would give.');
  return [h('Long readings'), p('A long text must be cut into requests of 500 characters. This compares the sentence breaks between two requests with those inside one.'),
    c.pitch && c.loud && p(`All languages: the pitch moves ${say(c.pitch, 'semitones')}. ${sure(c.pitch)} The volume moves ${say(c.loud, 'dB')}. ${sure(c.loud)}`),
    table('plain', ['Language', 'Requests', 'Minutes', 'Pitch change', 'Volume change'], c.langs.map((l) => tr(cap(l.lang), String(l.parts), String(l.minutes), say(l.pitch, 'semitones'), say(l.loud, 'dB'))))];
}

function small(d) {
  const codes = (s) => Object.entries(s).map(([k, n]) => `${k} (${n})`).join(', ');
  const rows = (list) => list.map((t) => tr(`${t.name}, ${cap(t.lang)}`, codes(t.status), `${t.wrong} of ${t.n}`, `${t.warned} of ${t.n}`, t.error || t.heard || '–'));
  const part = (title, note, list) => (list.length ? [h(title), p(note), el('details', { className: 'group' }, el('summary', { textContent: `${list.length} texts` }), table('plain', ['Text', 'Server answer', 'Marked', 'With a warning', 'Heard, or the error'], rows(list)))] : []);
  return [...part('Tags', 'Wrong, unknown and badly closed tags. A good answer is a clear error or a warning.', d.tags), ...part('Length limits', 'Texts around the limit of 500 characters.', d.length)];
}

try {
  const r = await fetch('/api/breaks'); if (!r.ok) throw new Error();
  const d = await r.json(), stat = (n, t) => el('div', {}, el('b', { textContent: n }), t), good = d.repeats.filter((x) => x.breaks).length;
  $('#stats').append(stat(d.clips, 'clips in the wide test'), stat(d.prompts, 'different texts'), stat(d.repeats.length ? `${good} of ${d.repeats.length}` : '–', 'worst texts still marked in fresh takes'), stat(Object.values(d.hear.clips).reduce((a, b) => a + b, 0), 'clips waiting for ears'));
  $('#out').replaceChildren(...[...fixes(d.fixes), ...repeats(d), ...wide(d), ...(d.odd.length ? [h('Silence and broken sound'), el('details', { className: 'group' }, el('summary', { textContent: `${d.odd.length} clips` }), ...d.odd.map((c) => clip(c, c.prompt)))] : []), ...ears(d.hear), ...machine(d.hear), ...chapters(d.chapters), ...small(d)].filter(Boolean));
} catch (e) { console.error(e); $('#out').replaceChildren(p('The results could not be loaded. Reload the page to try again.', 'bad')); }
