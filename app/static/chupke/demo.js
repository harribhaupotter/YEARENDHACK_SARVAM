// The recorded demo: answers the page's requests from demo.json instead of a server.
(() => {
  const file = fetch('demo.json').then((r) => r.json()), used = {}, real = window.fetch;
  window.chupkeClip = (path) => { const m = path.match(/\/(turn|retest)\/([^/]+)\/audio$/); return `clips/${m[1] === 'retest' ? 'r' : ''}${m[2]}.wav`; };
  const far = (a, b) => { // how many edits turn one line into the other
    let row = [...Array(b.length + 1).keys()];
    for (let i = 1; i <= a.length; i++) { const next = [i]; for (let j = 1; j <= b.length; j++) next.push(Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] !== b[j - 1]))); row = next; }
    return row[b.length];
  };
  async function answer(path, body) {
    const d = await file, tid = path.match(/^\/turn\/(\w+)\/retests/)?.[1];
    if (path === '') return d.setup;
    if (tid) return d.again[tid];
    if (path.startsWith('/report')) return d.report;
    if (path !== '/turn') return {};
    const known = d.turns[`${body.level}|${body.lang}`], hit = known[body.script];
    await new Promise((ok) => setTimeout(ok, 900));
    if (hit) { const k = body.level + body.lang + body.script; used[k] = (used[k] ?? -1) + 1; return hit.takes[used[k] % hit.takes.length]; }
    const near = Object.keys(known).sort((a, b) => far(a, body.script) - far(b, body.script))[0];
    return { outcome: 'edit', cards: known[near].cards, tips: ['This demo only has some recordings, and not that one. The cards now show the nearest one it has. Send Mithu to hear it.'] };
  }
  window.fetch = async (url, options) => {
    if (typeof url !== 'string' || !url.startsWith('/api/chupke')) return real(url, options);
    return new Response(JSON.stringify(await answer(url.slice(11), options?.body && JSON.parse(options.body))), { headers: { 'Content-Type': 'application/json' } });
  };
})();
