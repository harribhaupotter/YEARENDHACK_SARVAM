// Records the player and turns it into a small 16 kHz WAV. The browser's clean-up is off: it would remove whispers.
let live = null;

export const ready = () => !!navigator.mediaDevices?.getUserMedia && !!window.MediaRecorder;

// Starts recording. level(0..1) is called for every frame. Returns {stop, cancel}: stop gives the WAV as base64.
export async function record(level, limit, full) {
  cancel();
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
  const ctx = new AudioContext(), ear = ctx.createAnalyser(), rec = new MediaRecorder(stream), chunks = [];
  ear.fftSize = 1024; ctx.createMediaStreamSource(stream).connect(ear);
  const buf = new Float32Array(ear.fftSize);
  const me = live = { over: false };
  const ended = new Promise((ok) => { rec.onstop = ok; });
  rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
  rec.start();
  const timer = setTimeout(full, limit * 1000);
  (function look() {
    if (me.over) return;
    ear.getFloatTimeDomainData(buf);
    const rms = Math.sqrt(buf.reduce((a, x) => a + x * x, 0) / buf.length);
    level(Math.max(0, Math.min(1, (20 * Math.log10(rms + 1e-6) + 65) / 50))); // a whisper moves it too
    requestAnimationFrame(look);
  })();
  me.end = async () => {
    if (me.over) return; me.over = true; clearTimeout(timer);
    if (live === me) live = null;
    if (rec.state !== 'inactive') rec.stop(); else return;
    await ended; stream.getTracks().forEach((t) => t.stop());
  };
  me.stop = async () => {
    await me.end();
    try { return wav(await ctx.decodeAudioData(await new Blob(chunks, { type: rec.mimeType }).arrayBuffer())); }
    catch { throw new Error('That recording could not be read. Try again.'); }
    finally { ctx.close(); }
  };
  me.cancel = () => { me.end(); ctx.close().catch(() => {}); };
  return me;
}

export function cancel() { live?.cancel(); }

async function wav(clip) {
  const off = new OfflineAudioContext(1, Math.max(1, Math.ceil(clip.duration * 16000)), 16000), src = off.createBufferSource();
  src.buffer = clip; src.connect(off.destination); src.start();
  const x = (await off.startRendering()).getChannelData(0), out = new DataView(new ArrayBuffer(44 + x.length * 2));
  const word = (at, s) => [...s].forEach((c, i) => out.setUint8(at + i, c.charCodeAt(0)));
  word(0, 'RIFF'); out.setUint32(4, 36 + x.length * 2, true); word(8, 'WAVEfmt '); out.setUint32(16, 16, true);
  out.setUint16(20, 1, true); out.setUint16(22, 1, true); out.setUint32(24, 16000, true); out.setUint32(28, 32000, true);
  out.setUint16(32, 2, true); out.setUint16(34, 16, true); word(36, 'data'); out.setUint32(40, x.length * 2, true);
  x.forEach((v, i) => out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true));
  const url = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(new Blob([out])); });
  return url.slice(url.indexOf(',') + 1);
}
