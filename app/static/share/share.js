// The first page of the recorded website: pairs of real clips that differ in one thing.
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(Boolean)); return e; };
let sound;

function take(side, clip, end) {
  const icon = el('i', { textContent: '▶' }), b = el('button', { type: 'button', className: `take ${side}` }, icon, el('b', { textContent: side === 'good' ? 'Came out as asked' : 'Went wrong' }), el('code', { textContent: clip.text, lang: clip.lang === 'hindi' ? 'hi' : 'en' }));
  const mark = (on) => { icon.textContent = on ? '❚❚' : '▶'; b.toggleAttribute('data-on', on); };
  b.onclick = () => {
    const again = sound?.owner === b && !sound.paused; sound?.pause(); if (again) return;
    sound = new Audio(`clips/${clip.id}.${end}`); sound.owner = b; sound.onplay = () => mark(true); sound.onpause = sound.onended = () => mark(false);
    sound.play().catch(() => mark(false));
  };
  return b;
}

const name = (v) => v.split('_')[0].replace(/^./, (c) => c.toUpperCase());
function pair(a, end) {
  const { bad, good } = a.pair, same = bad.voice === good.voice;
  return el('article', { className: 'pair' }, el('h3', { textContent: a.ask }), el('p', { textContent: a.text }), el('div', { className: 'two' }, take('bad', bad, end), take('good', good, end)),
    el('p', { className: 'note', textContent: `${a.a.name}: right in ${a.a.k} of ${a.a.n} clips. ${a.b.name}: ${a.b.k} of ${a.b.n}. Voice: ${same ? name(bad.voice) : `${name(bad.voice)} and ${name(good.voice)}`}.` }));
}

try {
  const f = await (await fetch('findings.json')).json();
  // The surest answers first. What is only a hint says so in its own text.
  const found = f.answers.filter((a) => ['clear', 'hint'].includes(a.verdict) && a.pair.bad && a.pair.good).slice(0, 3);
  document.querySelector('#pairs').replaceChildren(...found.map((a) => pair(a, f.end)));
} catch (e) { console.error(e); document.querySelector('#pairs').textContent = 'The clips could not be loaded. They are also on the findings page.'; }

import('../chupke/world.js').then(({ World }) => new World(document.querySelector('#world'), { reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches }).setLevel('sleeping')).catch(console.error);
