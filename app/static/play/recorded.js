// The recorded website: answers the pages' requests from saved files instead of a server.
(() => {
  const real = window.fetch, files = {}, load = (name) => (files[name] ??= real(name).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${name} is missing`))))), book = (lang) => load(`story-${lang}.json`);
  const sent = {}, felt = {}, byId = new Map(), reply = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
  const LONG = { w: 'whisper', n: 'normal', s: 'shout', _: 'silence', u: 'unclear', l: 'laugh', c: 'cry', i: 'sigh', k: 'cough' };
  let end = 'mp3';
  const every = (list) => (list.includes(false) ? false : list.includes(null) ? null : true);
  window.chupkeRecorded = true;
  window.chupkeClip = (path) => { const id = path.match(/\/turn\/(\w+)\/audio$/)?.[1]; return id ? `clips/${id}.${end}` : path; };

  /** The clips of one scene that can be heard next, so that they are here before they are asked for. */
  window.chupkeTakes = async (lang, level) => { const { turns } = await book(lang); return Object.keys(turns).filter((k) => k.startsWith(level + '|')).map((k) => turns[k][((sent[`${lang}|${k}`] ?? -1) + 1) % turns[k].length]).filter((t) => t && !t.unsaid).map((t) => t.id); };

  // The same report the server makes (chupke/ending.py). The judging was done there; this only counts.
  function ending(d, ids) {
    const mine = [...new Set(ids)].map((id) => [id, byId.get(id)]).filter(([, t]) => t?.end).map(([id, t]) => {
      const heard = felt[id], uses = { ...t.end.uses }, slips = [...t.end.slips];
      if (heard) { if (!/^(none|\d+)$/.test(t.end.asked)) uses.feeling = t.end.asked === heard; if (t.end.asked !== heard) slips.push({ asked: t.end.asked, heard }); }
      return { id, ok: every(Object.values(uses)), uses, slips, heard: t.end.heard };
    });
    const rate = (got) => ({ k: got.filter((x) => x === true).length, n: got.filter((x) => x != null).length });
    const uses = d.uses.map((use) => {
      const now = rate(mine.map((m) => m.uses[use])), all = use === 'feeling' ? now : d.all[use];
      return { use, now, all, fits: all.n > 0 && all.k / all.n >= d.fits, early: all.n < d.few };
    }).filter((u) => u.all.n).sort((a, b) => b.all.k / b.all.n - a.all.k / a.all.n);
    return { turns: mine, voice: rate(mine.map((m) => m.ok)), uses };
  }

  async function answer(path, body) {
    if (path.startsWith('/report')) { const f = await load('findings.json'); end = f.end; return reply(f); }
    const d = await load('story.json'); end = d.end;
    const say = path.match(/^\/say\/(\w+)\/([^?]+)/), voice = path.match(/^\/voice\/(\w+)$/);
    if (say) { const id = (await book(say[1])).say[say[2]]; return id ? real(`clips/${id}.${end}`) : reply({}, 404); }
    if (voice) { book(voice[1]); return reply({ voice: d.voice[voice[1]] }); }
    if (path === '/felt') { felt[body.turn] ??= body.heard; return reply({ ok: true }); } // the first answer is the honest one
    if (path === '/ending') return reply(ending(d, body.turns));
    if (path !== '/play') return reply({ detail: 'This is not part of the recorded game.' }, 404);
    if (!body) return reply(d.play);
    const key = `${body.lang}|${body.level}|${body.choice}`, takes = (await book(body.lang)).turns[`${body.level}|${body.choice}`]; // sending him again plays the next take
    if (!takes) return reply({ detail: 'There is no recording of that choice.' }, 404);
    const n = body.peek ? 0 : (sent[key] = (sent[key] ?? -1) + 1), take = takes[n % takes.length], [states, loud] = take.moments; byId.set(take.id, take);
    await new Promise((ok) => setTimeout(ok, 500));
    return reply({ ...take, moments: [...states].map((s, i) => ({ t: i * 0.05, state: LONG[s], level: loud[i] / 9 })) });
  }
  window.fetch = (url, options) => {
    if (typeof url !== 'string' || !url.startsWith('/api/')) return real(url, options);
    return url.startsWith('/api/chupke') ? answer(url.slice(11), options?.body && JSON.parse(options.body)) : Promise.resolve(reply({}, 404));
  };
})();
