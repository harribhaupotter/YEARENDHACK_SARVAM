import { $, cap, clip, el, p } from '/static/clip.js';
const ask = async (path, body, raw) => {
  const r = await fetch('/api/read/' + path, { method: 'POST', body: raw ? body : JSON.stringify(body), headers: raw ? {} : { 'Content-Type': 'application/json' } }).catch(() => null);
  const d = await r?.json().catch(() => null);
  if (!r?.ok) throw new Error(typeof d?.detail === 'string' ? d.detail : 'That did not work. Try again.');
  return d;
};
let run = 0;

$('#file').onchange = async () => {
  const f = $('#file').files[0]; if (!f) return;
  $('#scan').textContent = 'Finding the words. This takes up to a minute…'; $('#go').disabled = true;
  try { $('#text').value = (await ask('scan', f, true)).text; $('#scan').textContent = 'Check the text and correct it if needed.'; } catch (e) { $('#scan').textContent = e.message; }
  $('#go').disabled = false;
};

$('#go').onclick = async () => {
  const mine = ++run, text = $('#text').value.trim(); if (!text) { $('#state').textContent = 'Add a page or some text first.'; return; }
  $('#go').disabled = true; $('#all').hidden = true; $('#parts').replaceChildren(); $('#state').textContent = 'Looking at the text…';
  try {
    const plan = await ask('plan', { text, fix: $('#fix').checked }); let bad = 0;
    for (const [i, part] of plan.parts.entries()) {
      $('#state').textContent = `${cap(plan.lang)}. Reading part ${i + 1} of ${plan.parts.length}…`;
      const box = el('div', { className: 'item' }, p(part.want, 'want'), part.send !== part.want && p(`Sent as: ${part.send}`, 'note')); $('#parts').append(box);
      try {
        const c = await ask('say', { text: part.send, want: part.want, lang: plan.lang }); if (mine !== run) return;
        bad += c.flags.length > 0; box.append(p(c.flags.length ? 'Something may be wrong here:' : c.unread ? 'The computer could not judge this part.' : 'Nothing noticed.', 'ok'), clip(c));
      } catch (e) { box.append(p(e.message, 'bad')); }
    }
    $('#state').textContent = `Done. ${bad ? `${bad} of ${plan.parts.length} parts are marked. Listen to those first.` : 'No part was marked.'}`; $('#all').hidden = !document.querySelector('#parts audio');
  } catch (e) { $('#state').textContent = e.message; }
  $('#go').disabled = false;
};

$('#all').onclick = () => { const all = [...document.querySelectorAll('#parts audio')]; all.forEach((a, i) => { a.pause(); a.currentTime = 0; a.onended = () => all[i + 1]?.play(); }); all[0].play(); };
