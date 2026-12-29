// A contact sheet of the edit: node capture/check.mjs 55 130 ...
import { bundle } from '@remotion/bundler';
import { renderStill, selectComposition } from '@remotion/renderer';
import { execFileSync } from 'node:child_process';
import { globSync } from 'node:fs';
import { homedir } from 'node:os';
const frames = process.argv.slice(2).map(Number), browserExecutable = globSync(homedir() + '/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell')[0];
const serveUrl = await bundle({ entryPoint: 'src/index.ts' }), composition = await selectComposition({ serveUrl, id: 'Trailer', browserExecutable });
const queue = [...frames], file = (f) => `out/stills/edit-${f}.jpg`;
await Promise.all(Array.from({ length: 5 }, async () => { while (queue.length) { const f = queue.shift(); await renderStill({ serveUrl, composition, frame: f, output: file(f), imageFormat: 'jpeg', scale: 0.4, browserExecutable }); } }));
execFileSync('ffmpeg', ['-v', 'error', '-y', ...frames.flatMap((f) => ['-i', file(f)]), '-filter_complex', frames.map((_, i) => `[${i}]`).join('') + `xstack=inputs=${frames.length}:fill=black:layout=${frames.map((_, i) => `${(i % 3) * 768}_${(i / 3 | 0) * 432}`).join('|')}`, 'out/edit.jpg']);
