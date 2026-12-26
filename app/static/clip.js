// Pieces that the results page and the reading page share.
export const $ = (q) => document.querySelector(q);
export const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k != null && k !== false)); return e; };
export const p = (text, cls = '') => el('p', { textContent: text, className: cls });
export const cap = (s) => s[0].toUpperCase() + s.slice(1);

// One recording with what the computer noticed, and buttons for the ear.
export function clip(c, title) {
  const now = el('span', { className: 'note', textContent: c.ear ? `You said: ${c.ear}` : '' });
  const say = (v) => el('button', { textContent: { right: 'Sounds right', wrong: 'Sounds wrong', unsure: 'Not sure' }[v], onclick: async () => {
    const r = await fetch('/api/breaks/ear', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ clip: c.id, ear: v }) }).catch(() => null);
    now.textContent = r?.ok ? `You said: ${v}` : 'Not saved. Try again.';
  } });
  return el('div', { className: 'clip' }, title && el('b', { textContent: title }), el('audio', { controls: true, preload: 'none', src: `/api/breaks/clip/${c.id}` }), p(c.flags.map((f) => f.note).join('. '), 'note'),
    c.heard && p(`Saaras heard: ${c.heard}`, 'note'), c.second && p(`Whisper heard: ${c.second}`, 'note'), el('div', { className: 'ear' }, ...['right', 'wrong', 'unsure'].map(say), now), el('code', { textContent: `${c.voice} · ${c.request_id ?? 'no request id'}` }));
}
