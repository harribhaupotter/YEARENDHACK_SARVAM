// Films the real game. The page's clock is ours, so every frame is exact however long it takes to draw.
//   node capture/capture.mjs                all shots, as video, into public/shots
//   node capture/capture.mjs guard ghost    only these
//   node capture/capture.mjs --stills ...   a few frames of each, into out/stills.jpg, to check the framing
import { chromium } from 'playwright-core';
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, globSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, extname } from 'node:path';
import { SHOTS } from './shots.mjs';

const HERE = import.meta.dirname, GAME = join(HERE, '../../app/static'), OUT = join(HERE, '../public/shots'), FPS = 30, LANES = 4;
// Remotion's own ffmpeg: it has the H.264 encoder that some systems leave out.
const LIB = globSync(join(HERE, '../node_modules/@remotion/compositor-*'))[0];
const args = process.argv.slice(2), stills = args.includes('--stills'), names = args.filter((a) => a[0] !== '-'), todo = names.length ? names : Object.keys(SHOTS);
const voices = JSON.parse(readFileSync(join(HERE, '../public/voice/voices.json')));
const exe = process.env.CHROME || globSync(join(homedir(), '.cache/ms-playwright/chromium-*/chrome-linux64/chrome'))[0];
const TYPES = { '.js': 'text/javascript', '.jpg': 'image/jpeg', '.png': 'image/png', '.bin': 'application/octet-stream' };
mkdirSync(OUT, { recursive: true }); mkdirSync(join(HERE, '../out/stills'), { recursive: true });

const PAGE = `<!doctype html><style>body{margin:0}canvas{width:1920px;height:1080px;display:block}</style><canvas id="c"></canvas>
<script>
let vt = 1000, seed = 7, raf = null; const timers = []; const realSet = setTimeout.bind(window);
performance.now = () => vt; window.requestAnimationFrame = (f) => { raf = f; return 1; }; window.cancelAnimationFrame = () => {};
Math.random = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
window.fakeTimers = () => { window.setTimeout = (f, ms) => { timers.push([vt + ms, f]); return timers.length; }; };
window.step = (ms) => { vt += ms; for (const t of timers) if (t[1] && t[0] <= vt) { const f = t[1]; t[1] = null; f(); } const f = raf; raf = null; f?.(vt); };
</script>
<script type="importmap">{"imports":{"three":"/static/vendor/three/three.module.min.js","three/addons/":"/static/vendor/three/addons/"}}</script>
<script type="module">
import { World } from '/static/chupke/world.js';
window.ready = async (shot, voice) => {
  const canvas = document.getElementById('c'), w = window.w = new World(canvas);
  w.renderer.setPixelRatio(1);
  w.resize = function () { this.size = [1920, 1080]; this.renderer.setSize(1920, 1080, false); this.camera.aspect = 16 / 9; this.camera.clearViewOffset(); this.room = { w: 1920, h: 1080 }; this.tight = false; this.eye = null; };
  const mix = (a, b, t) => a + (b - a) * t, mix3 = (a, b, t) => a.map((x, i) => mix(x, b[i], t));
  w.aim = function () {
    const u = Math.min(1, Math.max(0, window.T / shot.s)), k = shot.linear ? u : u * u * (3 - 2 * u) * 0.5 + u * 0.5, [a, b] = shot.cam, p = mix3(a[0], b[0], k), t = mix3(a[1], b[1], k);
    p[0] += Math.sin(window.T * 1.1) * 0.012; p[1] += Math.sin(window.T * 1.7) * 0.01; // a hand holds the camera
    this.camera.fov = mix(a[2], b[2], k); this.camera.position.set(...p); this.camera.lookAt(...t); this.camera.updateProjectionMatrix();
    const d = this.camera.position.distanceTo({ x: t[0], y: t[1], z: t[2] }); this.scene.fog.near = d + 1.5; this.scene.fog.far = d + 34; this.reach = 99; this.eye = t[0];
    this.moon.target.position.set(t[0], 0, 0); this.moon.position.set(t[0] - 0.22 * 18, 0.66 * 18, -0.72 * 18);
  };
  window.T = -2; await new Promise((ok) => realSet(ok, 700)); // models and textures arrive
  w.resize(); w.setLevel(shot.level); if (shot.alone) for (const x of w.cast) { x.c.group.visible = false; x.c.group.scale.setScalar(0.001); } await new Promise((ok) => realSet(ok, 500));
  window.fakeTimers();
  for (let i = 0; i < 60; i++) { w.slow = 16; window.step(1000 / 30); }
  const events = voice ? voice.events.map((e) => ({ ...e })) : [], jobs = (shot.do || []).map((d) => [...d]); let begun = false, over = false;
  window.film = (T, quality) => {
    window.T = T; w.slow = 16; w.thrift = 0;
    for (const j of jobs) if (j && !j.done && T >= j[0]) { j.done = true; w[j[1]](...j.slice(2)); }
    if (shot.dash) { const u = Math.min(1, Math.max(0, (T - shot.dash[0]) / (shot.dash[1] - shot.dash[0]))); w.run(u, u > 0 && u < 1); }
    const t = T - (shot.lead || 0);
    if (voice && t >= 0 && !over) {
      if (!begun) { begun = true; w.startLine(voice.duration); }
      if (t <= voice.duration) { const m = voice.moments[Math.min(voice.moments.length - 1, Math.round(t / 0.05))]; w.update({ t, duration: voice.duration, state: m.state, level: m.level }); }
      while (events.length && events[0].t <= t) { const e = events.shift(); if (e.cue) w.cue(e.cue); else w.guard(e.guard, e.state); }
    }
    if (shot.end && !over && T >= shot.end[1]) { over = true; w.finish(shot.end[0]); }
    window.step(1000 / 30);
    return quality ? w.canvas.toDataURL('image/jpeg', quality).slice(23) : null;
  };
};
</script>`;

const browser = await chromium.launch({ executablePath: exe, headless: true, args: ['--headless=new', '--use-angle=gl-egl', '--enable-gpu', '--ignore-gpu-blocklist', '--allow-file-access-from-files'] });
async function film(name) {
  const shot = SHOTS[name], page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on('pageerror', (e) => console.error(name, e.message)); page.on('console', (m) => { if (m.type() === 'error') console.error(name, m.text()); });
  await page.route('**/*', (r) => {
    const path = new URL(r.request().url()).pathname;
    if (path === '/') return r.fulfill({ contentType: 'text/html', body: PAGE });
    const file = join(GAME, path.replace(/^\/static\//, ''));
    return existsSync(file) ? r.fulfill({ contentType: TYPES[extname(file)] || 'text/plain', body: readFileSync(file) }) : r.fulfill({ status: 404, body: '' });
  });
  await page.goto('http://game.local/'); await page.waitForFunction(() => window.ready);
  await page.evaluate(([s, v]) => window.ready(s, v), [shot, shot.voice ? voices[shot.voice] : null]);
  const n = Math.round(shot.s * FPS);
  if (stills) {
    const want = new Set([0.05, 0.35, 0.65, 0.97].map((u) => Math.round(u * (n - 1)))); let k = 0;
    for (let i = 0; i < n; i++) { const b = await page.evaluate(([t, q]) => window.film(t, q), [i / FPS, want.has(i) ? 0.85 : 0]); if (b) execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', '-', '-vf', 'scale=640:-1', join(HERE, `../out/stills/${name}-${k++}.jpg`)], { input: Buffer.from(b, 'base64') }); }
  } else {
    const ff = spawn(join(LIB, 'ffmpeg'), ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-crf', '13', '-preset', 'fast', '-pix_fmt', 'yuv420p', '-g', '15', join(OUT, name + '.mp4')], { stdio: ['pipe', 'inherit', 'inherit'], env: { ...process.env, LD_LIBRARY_PATH: LIB } });
    for (let i = 0; i < n; i++) { const b = await page.evaluate((t) => window.film(t, 0.96), i / FPS); if (!ff.stdin.write(Buffer.from(b, 'base64'))) await new Promise((ok) => ff.stdin.once('drain', ok)); }
    ff.stdin.end(); await new Promise((ok) => ff.on('close', ok));
  }
  await page.close(); console.log(name, n);
}
const queue = [...todo]; await Promise.all(Array.from({ length: LANES }, async () => { while (queue.length) await film(queue.shift()); }));
await browser.close();
if (stills) for (let p = 0; p * 5 < todo.length; p++) {
  const files = todo.slice(p * 5, p * 5 + 5).flatMap((n) => [0, 1, 2, 3].map((k) => join(HERE, `../out/stills/${n}-${k}.jpg`))), rows = files.length / 4;
  execFileSync('ffmpeg', ['-v', 'error', '-y', ...files.flatMap((f) => ['-i', f]), '-filter_complex', files.map((_, i) => `[${i}]`).join('') + `xstack=inputs=${files.length}:layout=${files.map((_, i) => `${(i % 4) * 640}_${(i / 4 | 0) * 360}`).join('|')}`, join(HERE, `../out/sheet-${p}.jpg`)]);
}
