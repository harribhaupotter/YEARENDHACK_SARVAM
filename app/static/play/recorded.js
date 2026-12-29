// The recorded website: answers the pages' requests from story.json and findings.json instead of a server.
(() => {
  const real = window.fetch, files = {}, load = (name) => (files[name] ??= real(name).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${name} is missing`)))));
  const sent = {}, felt = {}, byId = new Map(), reply = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
  let end = 'mp3';
  const every = (list) => (list.includes(false) ? false : list.includes(null) ? null : true);
  window.chupkeClip = (path) => { const id = path.match(/\/turn\/(\w+)\/audio$/)?.[1]; return id ? `clips/${id}.${end}` : path; };

  // The same report the server makes (chupke/ending.py). The judging was done there; this only counts.
  function ending(d, ids) {
    const mine = [...new Set(ids)].map((id) => [id, byId.get(id)]).filter(([, t]) => t).map(([id, t]) => {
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
    const say = path.match(/^\/say\/([^?]+)/), voice = path.match(/^\/voice\/(\w+)$/);
    if (say) return d.say[say[1]] ? real(`clips/${d.say[say[1]]}.${end}`) : reply({}, 404);
    if (voice) return reply({ voice: d.voice[voice[1]] });
    if (path === '/felt') { felt[body.turn] ??= body.heard; return reply({ ok: true }); } // the first answer is the honest one
    if (path === '/ending') return reply(ending(d, body.turns));
    if (path !== '/play') return reply({ detail: 'This is not part of the recorded game.' }, 404);
    if (!body) return reply(d.play);
    const key = `${body.lang}|${body.level}|${body.choice}`, takes = d.turns[key]; // sending him again plays the next take
    if (!takes) return reply({ detail: 'There is no recording of that choice.' }, 404);
    const take = takes[(sent[key] = (sent[key] ?? -1) + 1) % takes.length]; byId.set(take.id, take);
    await new Promise((ok) => setTimeout(ok, 500));
    return reply(take);
  }
  window.fetch = (url, options) => {
    if (typeof url !== 'string' || !url.startsWith('/api/')) return real(url, options);
    return url.startsWith('/api/chupke') ? answer(url.slice(11), options?.body && JSON.parse(options.body)) : Promise.resolve(reply({}, 404));
  };
})();
