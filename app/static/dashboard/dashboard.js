// The dashboard. Every number comes from chupke/dashboard.py; this file only draws it.
const $ = (s, at = document) => at.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.flat(Infinity).filter((k) => k != null && k !== false)); return e; };
const NS = 'http://www.w3.org/2000/svg';
const s = (tag, props = {}, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(props)) if (v != null) e.setAttribute(k, v); e.append(...kids.flat(Infinity).filter((k) => k != null && k !== false)); return e; };
const pc = (k, n) => (n ? Math.round((100 * k) / n) : 0), num = (n) => n.toLocaleString('en-IN'), title = (k) => k[0].toUpperCase() + k.slice(1);
const recorded = window.chupkeRecorded; // set by the recorded website, which keeps its clips in a folder
const D = await (await fetch(recorded ? 'dashboard.json' : '/api/dashboard')).json();
const LANGS = Object.keys(D.langs);

// ---- one box that explains whatever is under the pointer, or has the keyboard's focus ----
const tip = $('#tip');
function explain(e, x, y) {
  const [head, ...rest] = e.dataset.tip.split('\n'); tip.replaceChildren(el('b', { textContent: head }), rest.join(' ')); tip.hidden = false;
  const r = tip.getBoundingClientRect(); tip.style.transform = `translate(${Math.max(8, Math.min(innerWidth - r.width - 8, x - r.width / 2))}px,${y - r.height - 14 < 8 ? y + 18 : y - r.height - 14}px)`;
}
document.addEventListener('pointermove', (ev) => { const e = ev.target.closest?.('[data-tip]'); if (e) explain(e, ev.clientX, ev.clientY); else tip.hidden = true; });
document.addEventListener('pointerdown', (ev) => { const e = ev.target.closest?.('[data-tip]'); if (e) explain(e, ev.clientX, ev.clientY); });
document.addEventListener('focusin', (ev) => { const e = ev.target; if (!e.dataset?.tip || !e.matches(':focus-visible')) return; const r = e.getBoundingClientRect(); explain(e, r.x + r.width / 2, r.y); });
document.addEventListener('focusout', () => (tip.hidden = true)); addEventListener('scroll', () => (tip.hidden = true), { passive: true });
const told = (text, props = {}) => ({ 'data-tip': text, 'aria-label': text.replace('\n', ': '), role: 'img', ...props });

// ---- charts are drawn at their real size, so text stays readable on a phone ----
const seen = new IntersectionObserver((all) => all.forEach((x) => { if (x.isIntersecting) { x.target.classList.add('seen'); seen.unobserve(x.target); } }), { threshold: 0.2 });
/** draw(width) gives an <svg>. rows: the same numbers as a table, for everyone who cannot use the picture. min: scroll below this width. */
function chart(id, draw, rows, { min = 0, legend } = {}) {
  const box = $('#' + id), plot = el('div', { className: 'plot' + (min ? ' scroll' : '') }); let last = 0;
  box.querySelectorAll('.plot,.legend,.scale,details').forEach((e) => e.remove());
  box.append(plot, ...(legend ? [legend] : []), el('details', {}, el('summary', { textContent: 'Show the numbers' }), el('div', { className: 'numbers' }, table(rows))));
  const paint = () => { const w = Math.max(min, Math.floor(plot.clientWidth)); if (!w || w === last) return; last = w; const v = draw(w); if (min) v.style.width = w + 'px'; plot.replaceChildren(v); };
  box.watch?.disconnect(); box.watch = new ResizeObserver(paint); box.watch.observe(plot); paint(); seen.observe(box);
}
const table = ([head, ...rows]) => el('table', {}, el('thead', {}, el('tr', {}, ...head.map((x) => el('th', { textContent: x })))), el('tbody', {}, ...rows.map((r) => el('tr', {}, ...r.map((x) => el('td', { textContent: x }))))));
const legend = (...items) => el('div', { className: 'legend' }, ...items.map(([cls, t]) => el('span', { className: cls, textContent: t })));
const svg = (w, h, label, ...kids) => s('svg', { viewBox: `0 0 ${w} ${h}`, height: h, role: 'group', 'aria-label': label }, ...kids);
const text = (x, y, t, props = {}) => { const e = s('text', { x, y, ...props }); e.textContent = t; return e; };
/** A bar with round corners only at its end. */
const column = (x, y, w, h, r = 4) => { r = Math.min(r, h, w / 2); return `M${x} ${y + h}V${y + r}q0 ${-r} ${r} ${-r}h${w - 2 * r}q${r} 0 ${r} ${r}V${y + h}z`; };
const beam = (x, y, w, h, r = 4) => { r = Math.min(r, w); return `M${x} ${y}h${w - r}q${r} 0 ${r} ${r}v${h - 2 * r}q0 ${r} ${-r} ${r}h${r - w}z`; };
const middle = (a) => { const b = [...a].sort((x, y) => x - y), i = b.length >> 1; return b.length % 2 ? b[i] : (b[i - 1] + b[i]) / 2; };

// ---- 1. a web of skills, and a ring of all clips ----
function radar() {
  const k = D.sweep.skills, order = [0, 5, 2, 9, 4, 8, 1, 6, 3, 7].map((i) => k[i]).filter(Boolean), list = order.length === k.length ? order : k; // good and bad skills mixed, so the shape is readable
  const share = (x) => x.all[0] / Math.max(1, x.all[0] + x.all[1]);
  chart('radar', (w) => {
    const h = Math.min(430, Math.max(330, w * 0.8)), cx = w / 2, cy = h / 2, R = Math.min(h / 2 - 42, w / 2 - 92), at = (i, v) => { const a = (i / list.length) * 2 * Math.PI - Math.PI / 2; return [cx + Math.cos(a) * R * v, cy + Math.sin(a) * R * v]; };
    const ring = (v) => 'M' + list.map((_, i) => at(i, v).join(' ')).join('L') + 'Z';
    return svg(w, h, 'Skills of the voice',
      [0.25, 0.5, 0.75, 1].map((v) => s('path', { d: ring(v), class: 'grid' })), list.map((_, i) => s('path', { d: `M${cx} ${cy}L${at(i, 1).join(' ')}`, class: 'grid' })),
      s('g', { class: 'open', style: `--ox:${cx}px;--oy:${cy}px` }, s('path', { d: 'M' + list.map((x, i) => at(i, share(x)).join(' ')).join('L') + 'Z', fill: '#338ced2e', stroke: 'var(--right)', 'stroke-width': 2, 'stroke-linejoin': 'round' }),
        list.map((x, i) => { const [px, py] = at(i, share(x)); return s('g', told(`${x.name}\n${x.all[0]} of ${x.all[0] + x.all[1]} came out right. ${x.all[2]} too close to call.`, { tabindex: 0 }), s('circle', { cx: px, cy: py, r: 15, fill: 'transparent' }), s('circle', { cx: px, cy: py, r: 5, class: share(x) < 0.8 ? 'w' : 'r', stroke: 'var(--card)', 'stroke-width': 2 })); })),
      list.map((x, i) => { const [px, py] = at(i, 1), dx = px - cx, side = Math.abs(dx) < 12 ? 'middle' : dx > 0 ? 'start' : 'end', ox = side === 'middle' ? 0 : Math.sign(dx) * 11, oy = side === 'middle' ? (py < cy ? -22 : 20) : 0; return s('g', { 'text-anchor': side }, text(px + ox, py + oy, x.name, { class: 'ink' }), text(px + ox, py + oy + 16, `${Math.round(100 * share(x))}%`, share(x) < 0.8 ? { style: 'fill:#ff9cc3' } : {})); }));
  }, [['Skill', 'Right', 'Wrong', 'Too close to call', 'Likely range'], ...k.map((x) => [x.name, ...x.all, x.range ? x.range.map((v) => Math.round(100 * v) + '%').join(' to ') : ''])]);
}
function ring() {
  const [ok, bad, un] = D.sweep.ends, all = ok + bad + un, parts = [['Came out as asked', ok, 'right'], ['Slipped', bad, 'wrong'], ['Too close to call', un, 'unsure']];
  chart('ends', (w) => {
    const h = 300, cx = w / 2, cy = h / 2, R = Math.min(124, w / 2 - 6), r = R * 0.68; let from = -Math.PI / 2;
    const arc = (a, b) => { const p = (t, q) => `${cx + Math.cos(t) * q} ${cy + Math.sin(t) * q}`, big = b - a > Math.PI ? 1 : 0; return `M${p(a, R)}A${R} ${R} 0 ${big} 1 ${p(b, R)}L${p(b, r)}A${r} ${r} 0 ${big} 0 ${p(a, r)}Z`; };
    return svg(w, h, 'All scene clips', s('g', { class: 'open', style: `--ox:${cx}px;--oy:${cy}px` }, parts.map(([name, n, cls]) => { const to = from + (n / all) * 2 * Math.PI, d = arc(from + 0.012, to - 0.012); from = to; return s('path', { d, class: cls[0], tabindex: 0, ...told(`${name}\n${n} of ${all} clips, ${pc(n, all)}%.`) }); })),
      text(cx, cy + 5, pc(ok, all) + '%', { class: 'big', 'text-anchor': 'middle' }), text(cx, cy + 27, 'as asked', { 'text-anchor': 'middle' }));
  }, [['Result', 'Clips'], ...parts.map(([a, b]) => [a, b])], { legend: legend(...parts.map(([t, n, c]) => [c, `${t} (${n})`])) });
}

// ---- 2. languages: a heat map with two views ----
const mix = (a, b, t) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - t) + parseInt(b.slice(i, i + 2), 16) * t).toString(16).padStart(2, '0')).join('');
function heat(kind) {
  const hard = kind === 'hard', to = hard ? '#ff7db1' : '#6ab2ff', from = '#19224d';
  const rows = hard ? D.texts.rows.map((r) => ({ name: r.name, what: r.what, cells: LANGS.map((l) => r.langs[l] || null) })) : D.sweep.skills.map((r) => ({ name: r.name, cells: LANGS.map((l) => { const c = r.langs[l]; return c && c[0] + c[1] ? [c[0], c[0] + c[1], c[2]] : null; }) }));
  const box = $('#heat'); $('figcaption b', box).textContent = hard ? 'Difficult text that went wrong' : 'Skills that came out right'; $('figcaption span', box).textContent = hard ? 'Percent of clips, by kind of text and language' : 'Percent of clips that could be judged, by skill and language';
  chart('heat', (w) => {
    const left = 142, top = 34, cw = (w - left) / LANGS.length, ch = 40;
    return svg(w, top + rows.length * ch, $('figcaption b', box).textContent, LANGS.map((l, i) => text(left + cw * (i + 0.5), 16, title(l), { 'text-anchor': 'middle' })),
      rows.map((r, y) => [text(0, top + ch * (y + 0.5) + 4, r.name, { class: 'ink' }), r.cells.map((c, i) => {
        const v = c ? c[0] / c[1] : 0, x = left + cw * i + 1, name = `${r.name}, ${title(LANGS[i])}`;
        return s('g', { class: 'show', style: `--d:${(i + y) * 0.018}s`, tabindex: 0, ...told(c ? `${name}\n${c[0]} of ${c[1]} clips ${hard ? 'went wrong' : 'came out right'}.${c[2] ? ` ${c[2]} too close to call.` : ''}` : `${name}\n${hard ? 'Not tested.' : 'No clip could be judged.'}`) },
          s('rect', { x, y: top + ch * y + 1, width: cw - 2, height: ch - 2, rx: 5, fill: c ? mix(from, to, v) : 'none', stroke: c ? null : 'var(--line)' }), text(x + cw / 2 - 1, top + ch * (y + 0.5) + 4, c ? pc(...c) : '–', { 'text-anchor': 'middle', style: `fill:${!c ? 'var(--mute)' : v > 0.55 ? '#0b1130' : '#f6efe0'}` }));
      })]));
  }, [['', ...LANGS.map(title)], ...rows.map((r) => [r.name, ...r.cells.map((c) => (c ? `${c[0]} of ${c[1]}` : '–'))])], { min: 860 });
  const scale = el('div', { className: 'scale' }, '0%', el('i'), '100%'); scale.style.setProperty('--from', from); scale.style.setProperty('--to', to); $('#heat .plot').after(scale);
}

// ---- 3. whispers: a falling line, and bars ----
function whispers() {
  const f = D.sweep.fade.map(([a, b, c]) => ({ v: a / (a + b), k: a, n: a + b, c }));
  chart('fade', (w) => {
    const h = 270, l = 44, r = 26, t = 26, b = 34, x = (i) => l + 14 + ((w - l - r - 14) * i) / (f.length - 1), y = (v) => t + (h - t - b) * (1 - v), d = 'M' + f.map((p, i) => `${x(i)} ${y(p.v)}`).join('L');
    return svg(w, h, 'Whisper by sentence', [0, 0.5, 1].map((v) => [s('path', { d: `M${l} ${y(v)}H${w}`, class: 'grid' }), text(l - 8, y(v) + 4, v * 100 + '%', { 'text-anchor': 'end' })]),
      s('path', { d: `${d}L${x(f.length - 1)} ${y(0)}L${x(0)} ${y(0)}Z`, fill: '#338ced1f', class: 'show', style: '--d:.5s' }), s('path', { d, pathLength: 1, fill: 'none', stroke: 'var(--right)', 'stroke-width': 2, 'stroke-linejoin': 'round', class: 'draw' }),
      f.map((p, i) => [s('g', { tabindex: 0, ...told(`Sentence ${i + 1}\nStill a whisper in ${p.k} of ${p.n} clips. ${p.c} too close to call.`) }, s('rect', { x: x(i) - 24, y: t, width: 48, height: h - t - b, fill: 'transparent' }), s('circle', { cx: x(i), cy: y(p.v), r: 5, class: 'r', stroke: 'var(--card)', 'stroke-width': 2 })),
        text(x(i), h - 10, w < 380 ? i + 1 : `Sentence ${i + 1}`, { 'text-anchor': 'middle' }), (!i || i === f.length - 1) && text(x(i), y(p.v) - 13, pc(p.k, p.n) + '%', { class: 'b', 'text-anchor': 'middle' })]));
  }, [['Sentence', 'Whispered', 'Not whispered', 'Too close to call'], ...D.sweep.fade.map((x, i) => [i + 1, ...x])]);
  chart('before', (w) => {
    const h = 270, row = 78, R = w - 52;
    return svg(w, h, 'Whispers after another sound', D.before.map((x, i) => { const y = 34 + i * row, v = x.k / x.n; return s('g', { tabindex: 0, ...told(`${x.name}\n${x.k} of ${x.n} clips were whispered.`) }, s('rect', { x: 0, y: y - 22, width: w, height: row - 8, fill: 'transparent' }), text(0, y - 6, x.name, { class: 'ink' }), s('path', { d: beam(0, y + 5, R, 18), fill: '#1c2653' }), v > 0 && s('path', { d: beam(0, y + 5, R * v, 18), class: 'r grow' }), text(w, y + 19, `${x.k}/${x.n}`, { class: 'b', 'text-anchor': 'end' })); }));
  }, [['Request', 'Whispered', 'Clips'], ...D.before.map((x) => [x.name, x.k, x.n])]);
  $('#before').append(el('small', { style: 'color:var(--mute);margin-top:10px;line-height:1.45', textContent: 'A second experiment, on 10 Hindi and English voices, 28 December 2026.' }));
  $('#fades').append(...D.sweep.fades.map((c) => player(c.clip, c.kind === 'bad' ? 'wrong' : 'right', c.kind === 'bad' ? 'A whisper that fades' : 'A whisper that holds', [el('p', { textContent: c.text, lang: 'x' }), el('small', { textContent: `${title(c.lang)}. The same request, sent twice.` })])));
}

// ---- 4. difficult texts: dots with their likely range, and before to after ----
function words() {
  const t = D.texts, rows = [...t.rows].sort((a, b) => b.all[0] / b.all[1] - a.all[0] / a.all[1]), clean = t.rows.find((r) => r.id === 'clean');
  $('#wordsay').textContent = `We sent ${t.prompts} texts that people really type: prices, names, links, half-English sentences. ${clean ? `Plain sentences went wrong in ${clean.all[0]} of ${clean.all[1]} clips. ` : ''}When we repeated the ${t.repeated} most suspicious texts, ${t.broken} of them kept failing.`;
  chart('range', (w) => {
    const row = 36, l = 142, r = 46, x = (v) => l + (w - l - r) * v, h = rows.length * row + 30;
    return svg(w, h, 'How often each kind of text went wrong', [0, 0.5, 1].map((v) => [s('path', { d: `M${x(v)} 0V${h - 26}`, class: 'grid' }), text(x(v), h - 6, v * 100 + '%', { 'text-anchor': 'middle' })]),
      rows.map((q, i) => { const y = i * row + 18, v = q.all[0] / q.all[1]; return s('g', { tabindex: 0, ...told(`${q.name}\n${q.what}. ${q.all[0]} of ${q.all[1]} went wrong, likely ${q.range.map((z) => Math.round(100 * z) + '%').join(' to ')}.`) }, s('rect', { x: 0, y: y - 17, width: w, height: row - 2, fill: 'transparent' }), text(0, y + 4, q.name, { class: 'ink' }),
        s('path', { d: `M${x(q.range[0])} ${y}H${x(q.range[1])}`, stroke: 'var(--wrong)', 'stroke-width': 2, 'stroke-linecap': 'round', opacity: 0.6, class: 'grow' }), s('circle', { cx: x(v), cy: y, r: 6, class: 'w', stroke: 'var(--card)', 'stroke-width': 2 }), text(w, y + 4, pc(...q.all) + '%', { class: 'b', 'text-anchor': 'end' })); }));
  }, [['Kind of text', 'What it is', 'Went wrong', 'Clips'], ...rows.map((q) => [q.name, q.what, ...q.all])]);
  chart('fixes', (w) => {
    const row = 92, h = t.fixes.length * row + 24, x = (v) => 10 + (w - 20) * v;
    return svg(w, h, 'Before and after one change', t.fixes.map((f, i) => { const y = i * row + 52, a = x(f.before[0] / f.before[1]), b = x(f.after[0] / f.after[1]); return s('g', { tabindex: 0, ...told(`${f.name}\n${f.before[0]} of ${f.before[1]} right before, ${f.after[0]} of ${f.after[1]} after. ${f.how}.`) }, s('rect', { x: 0, y: y - 46, width: w, height: row - 6, fill: 'transparent' }),
      text(0, y - 34, f.name, { class: 'b' }), text(0, y - 16, f.how), s('path', { d: `M${x(0)} ${y + 6}H${x(1)}`, class: 'grid' }), s('path', { d: `M${a} ${y + 6}H${b}`, stroke: 'var(--unsure)', 'stroke-width': 3, class: 'grow' }), s('circle', { cx: a, cy: y + 6, r: 7, class: 'w', stroke: 'var(--card)', 'stroke-width': 2 }), s('circle', { cx: b, cy: y + 6, r: 7, class: 'r', stroke: 'var(--card)', 'stroke-width': 2 }),
      text(Math.max(0, a - 4), y + 30, f.before[0]), text(Math.min(w, b + 6), y + 30, f.after[0], { 'text-anchor': 'end' })); }));
  }, [['Text', 'Right before', 'Right after', 'What changed'], ...t.fixes.map((f) => [f.name, f.before.join(' of '), f.after.join(' of '), f.how])], { legend: legend(['wrong', 'Before'], ['right', 'After']) });
  $('#examples').append(...t.examples.map((x) => player(x.clip, 'wrong', `${x.cat}, ${title(x.lang)}: wrong ${x.k} of ${x.n} times`, [el('p', { textContent: x.text }), x.heard && el('p', {}, el('small', { textContent: 'Heard as: ' }), el('mark', { textContent: short(x.heard, 210) })), x.means && el('small', { textContent: `Meaning: ${x.means}` })])));
}
const short = (t, n) => (t.length > n ? t.slice(0, n) + '…' : t);

// ---- 5. speed: a histogram, dots, and stacked columns ----
function speed() {
  const { first, tags, load } = D.speed, mid = Math.round(middle(first)), last = load.at(-1), [k, n] = D.otp;
  $('#speedsay').textContent = `Half of all clips made their first sound within ${mid} milliseconds. With ${last.at} requests at the same time, ${last.refused} of ${last.ok + last.refused} were turned away.${k ? ` Watch the digits too: one six-digit code was read with a wrong or extra digit in ${k} of ${n} clips.` : ''}`;
  const step = 20, lo = 80, hi = 260, bins = Array.from({ length: (hi - lo) / step }, (_, i) => [lo + i * step, first.filter((v) => v >= lo + i * step && v < lo + (i + 1) * step).length]); bins.push([hi, first.filter((v) => v >= hi).length]);
  const below = first.filter((v) => v < lo).length; if (below) bins[0][1] += below;
  const H = 250, base = H - 34, top = 24;
  chart('first', (w) => {
    const most = Math.max(...bins.map((b) => b[1])), bw = w / bins.length, i0 = Math.min(bins.length - 1, (mid - lo) / step);
    return svg(w, H, 'Time until the first sound', s('path', { d: `M0 ${base}H${w}`, class: 'grid' }), bins.map(([a, c], i) => [s('g', { tabindex: 0, ...told(`${i === bins.length - 1 ? `${a} ms or more` : `${a} to ${a + step} ms`}\n${c} of ${first.length} clips.`) }, s('rect', { x: i * bw, y: top, width: bw, height: base - top, fill: 'transparent' }), c > 0 && s('path', { d: column(i * bw + 1, base - ((base - top) * c) / most, bw - 2, ((base - top) * c) / most), class: 'm rise' })), i % 3 === 0 && text(i * bw + 1, H - 12, a + (i === bins.length - 1 ? '+' : ''))]),
      s('path', { d: `M${i0 * bw} ${top - 8}V${base}`, stroke: 'var(--mute)', 'stroke-width': 1.5, 'stroke-dasharray': '6 4' }), text(i0 * bw + 7, top - 2, `Middle: ${mid} ms`, { class: 'ink' }));
  }, [['Milliseconds', 'Clips'], ...bins.map(([a, c], i) => [i === bins.length - 1 ? `${a} or more` : `${a} to ${a + step}`, c])]);
  const peak = Math.ceil(Math.max(...tags.flatMap((t) => t.ms)) / 500) * 500;
  chart('tags', (w) => {
    const l = 42, cw = (w - l) / tags.length, y = (v) => base - ((base - 8) * v) / peak;
    return svg(w, H, 'Time by number of feelings', [0, peak / 2, peak].map((v) => [s('path', { d: `M${l} ${y(v)}H${w}`, class: 'grid' }), text(l - 8, y(v) + 4, num(v), { 'text-anchor': 'end' })]), tags.map((t, i) => { const cx = l + cw * (i + 0.5), m = Math.round(middle(t.ms)); return s('g', { tabindex: 0, ...told(`${t.tags} feeling tag${t.tags === 1 ? '' : 's'}\nMiddle clip: ${num(m)} ms. ${t.ms.length} clips, ${num(t.ms[0])} to ${num(t.ms.at(-1))} ms.`) }, s('rect', { x: cx - cw / 2, y: 0, width: cw, height: base, fill: 'transparent' }), t.ms.map((v, j) => s('circle', { cx: cx + (((j * 7) % 15) / 14 - 0.5) * Math.min(26, cw * 0.6), cy: y(v), r: 3.5, class: 'm show', opacity: 0.6, style: `--d:${j * 0.03}s` })), s('rect', { x: cx - 13, y: y(m) - 1.5, width: 26, height: 3, rx: 1.5, fill: 'var(--ink)' })); }), tags.map((t, i) => text(l + cw * (i + 0.5), H - 12, t.tags, { 'text-anchor': 'middle' })));
  }, [['Feeling tags', 'Clips', 'Fastest', 'Middle', 'Slowest'], ...tags.map((t) => [t.tags, t.ms.length, t.ms[0], Math.round(middle(t.ms)), t.ms.at(-1)])]);
  const tall = Math.max(...load.map((x) => x.ok + x.refused));
  chart('load', (w) => {
    const cw = w / load.length, bw = Math.min(24, cw - 10), u = (base - top) / tall;
    return svg(w, H, 'Requests at the same time', s('path', { d: `M0 ${base}H${w}`, class: 'grid' }), load.map((x, i) => { const cx = cw * (i + 0.5); return [s('g', { tabindex: 0, ...told(`${x.at} at once\n${x.ok} clips made, ${x.refused} turned away.`) }, s('rect', { x: cx - cw / 2, y: 0, width: cw, height: base, fill: 'transparent' }), x.refused ? s('rect', { x: cx - bw / 2, y: base - u * x.ok, width: bw, height: u * x.ok, class: 'r rise' }) : s('path', { d: column(cx - bw / 2, base - u * x.ok, bw, u * x.ok), class: 'r rise' }), x.refused > 0 && s('path', { d: column(cx - bw / 2, base - u * (x.ok + x.refused), bw, u * x.refused - 2), class: 'w rise' })), text(cx, base - u * (x.ok + x.refused) - 7, x.ok + x.refused, { class: 'b', 'text-anchor': 'middle' }), text(cx, H - 12, `${x.at}`, { 'text-anchor': 'middle' })]; }));
  }, [['At once', 'Made', 'Turned away'], ...load.map((x) => [x.at, x.ok, x.refused])], { legend: legend(['right', 'Clip made'], ['wrong', 'Turned away']) });
}

// ---- 6. feelings: what was asked for against what a person heard ----
function feelings() {
  const order = ['happy', 'sad', 'angry', 'fear', 'confused', 'lust', 'whisper', 'shout', 'neutral'], names = order.filter((o) => D.ears.some((p) => p.includes(o))), right = D.ears.filter(([a, b]) => a === b).length, label = (o) => ({ fear: 'Afraid', lust: 'Longing' })[o] || title(o);
  if (!names.length) { $('#feelings').hidden = true; return; }
  $('#guesssay').textContent = `${right} of ${D.ears.length} guesses were right`;
  chart('guess', (w) => {
    const l = 82, top = 30, cw = (w - l) / names.length, ch = 42;
    return svg(w, top + names.length * ch, 'Asked for, and heard', names.map((o, i) => text(l + cw * (i + 0.5), 14, label(o), { 'text-anchor': 'middle' })), names.map((a, y) => [text(0, top + ch * (y + 0.5) + 4, label(a), { class: 'ink' }), names.map((b, x) => { const c = D.ears.filter(([p, q]) => p === a && q === b).length, all = D.ears.filter(([p]) => p === a).length; return s('g', { class: 'show', style: `--d:${(x + y) * 0.03}s`, ...(c ? { tabindex: 0, ...told(`Asked for ${label(a).toLowerCase()}\nHeard as ${label(b).toLowerCase()} in ${c} of ${all}.`) } : {}) }, s('rect', { x: l + cw * x + 1, y: top + ch * y + 1, width: cw - 2, height: ch - 2, rx: 5, fill: !c ? (a === b ? '#1f2a5c' : '#161f49') : mix('#19224d', a === b ? '#4b9df2' : '#e24d8b', 0.35 + (0.65 * c) / all) }), c > 0 && text(l + cw * (x + 0.5), top + ch * (y + 0.5) + 4, c, { 'text-anchor': 'middle', style: 'fill:#fff;font-weight:650' })); })]));
  }, [['Asked for', 'Heard as'], ...D.ears.map((p) => p.map(label))], { min: 620, legend: legend(['right', 'Heard correctly'], ['wrong', 'Heard as something else']) });
}

// ---- 7. the 12 tests ----
const MARK = { held: ['right', 'Held', 'M5 10.5l3.4 3.4L15 7'], broke: ['wrong', 'Broke', 'M6.5 6.5l7 7M13.5 6.5l-7 7'], baseline: ['unsure', 'Baseline', 'M6 10h8'] };
function verdict(v) { const [cls, name, d] = MARK[v] || MARK.baseline; return el('span', { className: `verdict ${cls}` }, s('svg', { viewBox: '0 0 20 20', 'aria-hidden': 'true' }, s('circle', { cx: 10, cy: 10, r: 10, fill: 'var(--c)' }), s('path', { d, stroke: '#fff', 'stroke-width': 2, fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' })), name); }
function tests() {
  const list = $('#list'), count = (v) => D.tests.filter((t) => t.verdict === v).length;
  list.append(...D.tests.map((t) => { const d = el('details', { className: 'test' }, el('summary', {}, el('span', {}, el('b', { textContent: t.name }), el('small', { textContent: t.ask })), verdict(t.verdict), el('span', { textContent: t.headline })),
    el('div', { className: 'inside' }, el('p', { textContent: t.how }), el('h4', { textContent: `What we sent (${title(t.lang)}, ${t.clips} clips)` }), el('pre', { textContent: t.input }), t.listen.length > 0 && el('h4', { textContent: 'Listen' }),
      ...t.listen.map((c) => player(c.clip, c.kind === 'Broke' ? 'wrong' : 'right', c.kind === 'Broke' ? c.why : 'This one was fine', [el('p', { textContent: c.text }), c.kind === 'Broke' && c.heard && el('small', { textContent: `Heard as: ${c.heard}` })]))));
    d.dataset.v = t.verdict; return d; }));
  const pick = (v) => { list.querySelectorAll('.test').forEach((d) => (d.hidden = v && d.dataset.v !== v)); $('#show').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.v === v)); };
  $('#show').append(...[['', `All ${D.tests.length}`], ['broke', `Broke (${count('broke')})`], ['held', `Held (${count('held')})`]].map(([v, t]) => { const b = el('button', { type: 'button', textContent: t, onclick: () => pick(v) }); b.v = v; return b; })); pick('');
}

// ---- one clip at a time ----
let sound;
const PLAY = 'M6 4l10 6-10 6z', PAUSE = 'M5 4h3.5v12H5zM11.5 4H15v12h-3.5z';
function player(id, cls, name, kids) {
  const shape = s('path', { d: PLAY }), b = el('button', { type: 'button' }, s('svg', { viewBox: '0 0 20 20', 'aria-hidden': 'true' }, shape)), mark = (on) => { shape.setAttribute('d', on ? PAUSE : PLAY); b.setAttribute('aria-pressed', on); }; b.setAttribute('aria-label', `Play: ${name}`); b.setAttribute('aria-pressed', false);
  b.onclick = () => {
    const mine = sound?.owner === b && !sound.paused; sound?.pause(); if (mine) return;
    const a = sound = new Audio(recorded ? `clips/${id}.${D.end}` : `/api/dashboard/clip/${id}`); a.owner = b; a.onplay = () => mark(true); a.onpause = a.onended = () => mark(false); a.play().catch(() => mark(false));
  };
  return el('article', { className: `clip ${cls}` }, b, el('b', { textContent: name }), ...kids);
}

const count = (v) => D.tests.filter((t) => t.verdict === v).length;
$('#totals').append(...[[num(D.clips), 'clips of the real voice'], [LANGS.length, 'languages'], [num(D.texts.prompts), 'difficult texts'], [D.tests.length, `stress tests: ${count('broke')} broke it, ${count('held')} held`]].map(([n, t]) => el('div', {}, el('dt', { textContent: t }), el('dd', { textContent: n }))));
// A new copy of the project has no saved clips. Say so instead of drawing empty charts.
if (!D.sweep.clips || !D.texts.clips || !D.tests.length) { document.querySelectorAll('main section:not(.hero)').forEach((x) => x.remove()); $('main').append(el('section', {}, el('h2', { textContent: 'No saved tests here yet' }), el('p', { textContent: 'The clips stay on the computer that made them. Run the tests from the Stress lab, or open the dashboard on the public website.' }))); throw new Error('Nothing to draw yet.'); }
radar(); ring(); heat('hard'); whispers(); words(); speed(); feelings(); tests();
document.querySelectorAll('[data-map]').forEach((b) => (b.onclick = () => { document.querySelectorAll('[data-map]').forEach((x) => x.setAttribute('aria-pressed', x === b)); heat(b.dataset.map); }));

// The menu shows where you are.
const links = [...document.querySelectorAll('.bar nav a')], here = new IntersectionObserver((all) => all.forEach((x) => { if (x.isIntersecting) links.forEach((a) => { const on = a.hash === '#' + x.target.id; if (on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); if (on) a.parentElement.scrollTo({ left: a.offsetLeft - 60, behavior: 'smooth' }); }); }), { rootMargin: '-30% 0px -60%' });
links.forEach((a) => here.observe($(a.hash)));
if (location.hash) $(location.hash)?.scrollIntoView();
