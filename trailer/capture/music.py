"""The soundtrack: an original score made here from plain maths, plus Mithu's recorded lines, at the places in src/timeline.json."""
import json, wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).parents[1]; T = json.loads((HERE / "src/timeline.json").read_text()); V = json.loads((HERE / "public/voice/voices.json").read_text())
R = 48000; N = int(T["length"] / 30 * R); rng = np.random.default_rng(4); at = lambda f: int(f / 30 * R); hz = lambda m: 440 * 2 ** ((m - 69) / 12)
score, hits, voice = np.zeros((N, 2)), np.zeros((N, 2)), np.zeros((N, 2))

def put(bus, x, f, g=1.0, pan=0.0):
    i = at(f); x = x[: max(0, N - i)] * g
    bus[i : i + len(x), 0] += x * np.sqrt((1 - pan) / 2 + 1e-9) * 1.41; bus[i : i + len(x), 1] += x * np.sqrt((1 + pan) / 2) * 1.41
def t(s): return np.arange(int(s * R)) / R
def lowpass(x, fc):  # FFT, so no scipy
    X = np.fft.rfft(x, axis=0); k = np.fft.rfftfreq(len(x), 1 / R); h = 1 / np.sqrt(1 + (k / fc) ** 6); return np.fft.irfft(X * (h[:, None] if x.ndim > 1 else h), len(x), axis=0)
def highpass(x, fc): return x - lowpass(x, fc)
def pluck(m, s=1.6, bright=0.5, damp=0.996):  # a string: harmonics that die at their own speed, with a little sitar buzz
    f, x, y = hz(m), t(s), 0
    for k in range(1, 26):
        if f * k > 15000: break
        y = y + np.sin(2 * np.pi * f * k * (1 + 0.00012 * k * k) * x + k) * (abs(np.sin(np.pi * k * 0.17)) / k ** (1.35 - 0.6 * bright)) * np.exp(-x * (1.6 + (1 - bright) * 2.5 + 0.35 * k))
    return y * np.minimum(1, x / 0.002) * 0.5
def drum(f0=120, f1=48, s=0.9, snap=0.4): 
    x = t(s); ph = 2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-x * 22)) / R
    return np.tanh(1.6 * np.sin(ph) * np.exp(-x * 5.5)) + snap * lowpass(rng.normal(size=len(x)), 2600) * np.exp(-x * 45)
def tabla(m=74, s=0.32): x = t(s); return sum(np.sin(2 * np.pi * hz(m) * k * x) * a * np.exp(-x * d) for k, a, d in [(1, .7, 14), (2, .5, 18), (3, .35, 24), (4.02, .2, 30)]) + 0.35 * highpass(rng.normal(size=len(x)), 3000) * np.exp(-x * 130)
def shaker(s=0.09): x = t(s); return highpass(rng.normal(size=len(x)), 6500) * np.exp(-x * 50) * np.minimum(1, x / 0.006)
def riser(s): x = t(s); u = x / s; return (highpass(rng.normal(size=len(x)), 1800) * 0.35 + 0.35 * np.sin(2 * np.pi * np.cumsum(90 + 520 * u ** 3) / R)) * u ** 2.4 * np.minimum(1, (s - x) / 0.02)
def boom(s=3.0): x = t(s); return np.sin(2 * np.pi * np.cumsum(34 + 60 * np.exp(-x * 9)) / R) * np.exp(-x * 1.7) + 0.5 * lowpass(rng.normal(size=len(x)), 700) * np.exp(-x * 6)
def heart(f, g): put(hits, drum(70, 42, .4, .05), f, g); put(hits, drum(64, 40, .4, .05), f + 7, g * .7)

# Tanpura under everything, and crickets while it is quiet
def tanpura(a, b, g):
    for i, f in enumerate(range(a, b, 20)): put(score, pluck([45, 50, 50, 38][i % 4], 3.4, .75), f, g, [-.4, .3, -.2, 0][i % 4])
tanpura(0, 350, .16); tanpura(360, 930, .09); tanpura(945, 1390, .13); tanpura(1440, 1610, .17)
x = t(12); cr = np.sin(2 * np.pi * 4300 * x) * (np.sin(2 * np.pi * 27 * x) > 0) * (np.sin(2 * np.pi * 0.9 * x) > .25); put(score, lowpass(cr, 6000) * np.minimum(1, x / 1.5), 0, .012, .5); put(score, cr[: 3 * R], 1290, .012, -.4)

# Tiptoe: a plucked bass in Bhairavi on D, first alone, then with the drums
RIFF = [38, None, 45, 46, 45, None, 41, 39]
for f in range(90, 345, 15):
    n = RIFF[((f - 90) // 15) % 8]
    if n: put(score, pluck(n + 12, .5, .35) * 1.0, f, .38)
    put(score, shaker(), f + 7.5, .05, .3)
for f, n in [(90, 74), (105, 75), (112, 74), (120, 69), (165, 77), (180, 75), (187, 74), (195, 72), (240, 74), (255, 70), (262, 72), (270, 69)]: put(score, pluck(n, 1.8, .8), f, .2, .25)
for f in (90, 165, 240): put(hits, boom(2), f, .3)
put(hits, riser(1.9), 300, .4)
for f in (314, 329): put(hits, tabla(86, .12), f, .25)          # the hand moves over the choices
put(hits, tabla(62, .3), 344, .5)                                 # and presses one

# The heist
def groove(a, b, g=1.0):
    for f in range(a, b, 15):
        k = (f - a) // 15
        if k % 4 in (0,): put(hits, drum(), f, .75 * g)
        if k % 4 == 2: put(hits, drum(170, 70, .5, .7), f, .5 * g)
        if k % 4 == 1: put(hits, drum(110, 50, .5, .2), f + 7.5, .42 * g)
        for j, (off, m, v) in enumerate([(0, 74, .26), (3.75, 69, .1), (7.5, 74, .2), (11.25, 81, .13)]): put(hits, tabla(m if k % 4 != 3 else m + [0, 2, -5, 5][j]), f + off, v * g, .35)
        for off in (0, 7.5): put(hits, shaker(), f + off, .08 * g, -.4)
        n = RIFF[k % 8]
        for off, v in ((0, .5), (7.5, .34)):
            if n: put(score, pluck(n, .55, .6) + .6 * pluck(n + 12, .55, .4), f + off, v * g)
LEAD = [(0, 74), (7.5, 75), (15, 77), (30, 75), (37.5, 74), (45, 72), (52.5, 70), (60, 69), (82.5, 70), (90, 72), (97.5, 70), (105, 69), (112.5, 67)]
groove(360, 930)
for a in range(360, 900, 120):
    for off, n in LEAD: put(score, pluck(n, 1.3, .9) + .5 * pluck(n - 12, 1.3, .7), a + off, .15, .2) if a + off < 925 else None
for f in (360, 480, 570, 750, 840): put(hits, boom(2.2), f, .55)
put(hits, highpass(rng.normal(size=2 * R), 5000) * np.exp(-t(2) * 2.4), 360, .13)
for i in range(4): put(hits, tabla(86 + i, .1), 777 + i * 5, .3)   # the wheels of the lock
put(hits, drum(260, 120, .25, 1.2), 806, .5)

# The break: two lines of text, one hit each
put(hits, boom(3), 930, .8); put(hits, boom(3), 995, .8)
for i, n in enumerate([62, 65, 69, 74]): put(score, pluck(n, 2.6, .8), 995 + i * 3, .22, i * .2 - .3)
put(hits, riser(1.0), 1050, .3)

# Eleven whispers, one on every beat, building
for i in range(11):
    f = 1080 + i * 15; put(hits, drum(120, 48, .6, .3), f, .4 + i * .025)
    put(score, pluck([38, 38, 41, 39, 38, 38, 45, 46, 45, 41, 39][i], .7, .6), f, .45); put(hits, shaker(), f + 7.5, .08, .4)
    if i > 5: put(hits, tabla(74 + i - 5), f + 7.5, .18, -.3); put(hits, tabla(74 + i - 5), f + 11.25, .14, .3)
put(hits, boom(2.5), 1245, .8)

# One wrong sound
for f in (1290, 1318, 1343): heart(f, .7)
x = t(1.6); put(score, sum(np.sin(2 * np.pi * hz(m) * x * (1 + .002 * np.sin(2 * np.pi * 6 * x))) for m in (74, 75, 81)) * (x / 1.6) ** 2, 1302, .07)
put(hits, boom(2.5), 1350, .95); put(hits, drum(300, 90, .8, 1.5), 1350, .7)
for i in range(6): put(hits, drum(150, 60, .4, .5), 1360 + i * 5, .3 + i * .07)

# Title
put(hits, boom(4), 1440, .95); put(hits, highpass(rng.normal(size=3 * R), 5000) * np.exp(-t(3) * 1.8), 1440, .1)
for off, n in [(0, 62), (0, 69), (0, 74), (15, 75), (22, 74), (30, 81), (60, 77), (67, 75), (75, 74)]: put(score, pluck(n, 3.2, .85), 1440 + off, .25, .15)
put(score, pluck(38, 4, .7), 1440, .5); put(score, pluck(38, 4, .7) + pluck(50, 4, .7), 1605, .4); put(hits, drum(), 1605, .5)

# A room around it: a short, dark reverb
n = int(1.9 * R); x = t(1.9); tail = np.stack([lowpass(rng.normal(size=n), 3800) * np.exp(-x * 3.4) for _ in range(2)], 1); tail /= np.sqrt((tail ** 2).sum(0))
def reverb(b): m = 2 ** int(np.ceil(np.log2(N + n))); return np.fft.irfft(np.fft.rfft(b, m, axis=0) * np.fft.rfft(tail, m, axis=0), m, axis=0)[:N]

# Mithu
def say(clip, f, a=0.0, b=None, db=-16):
    with wave.open(str(HERE / f"public/voice/{clip}.wav")) as w: r, c = w.getframerate(), w.getnchannels(); y = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, c).mean(1) / 32768
    y = y[int(a * r) : int(b * r) if b else None]; y = np.interp(np.arange(int(len(y) * R / r)) / R, np.arange(len(y)) / r, y)
    e = np.sqrt(np.convolve(y * y, np.ones(2400) / 2400, "same")); y = y * 10 ** (db / 20) / np.sqrt((y[e > e.max() * .15] ** 2).mean()); y = np.tanh(y * 1.1) / 1.1
    k = min(len(y) // 2, 1200); y[:240] *= np.linspace(0, 1, 240); y[-k:] *= np.linspace(1, 0, k); put(voice, y, f, 1 / 1.0)
for v in T["voices"]: say(v["clip"], v["at"], 0, v.get("to"), v["gain"])
r = T["roll"]
for i, (lang, *_) in enumerate(r["langs"]): w = V[f"sleeping-{lang}"]["words"][0]; say(f"sleeping-{lang}", r["at"] + i * r["each"], max(0, w["start"] - .03), w["end"] + .02, r["gain"])

# The music steps back while he talks
env = np.sqrt(np.convolve((voice ** 2).mean(1), np.ones(9600) / 9600, "same")); duck = 1 - .42 * np.clip(env / .06, 0, 1); duck = np.convolve(duck, np.ones(4800) / 4800, "same")[:, None]
music = score * .8 + hits * .62; music = music + .22 * reverb(score * .8 + hits * .2)
music[at(930) - 1200 : at(930)] *= np.linspace(1, 0, 1200)[:, None]                              # hard stops before the two silences
music[at(1396) : at(1440)] *= np.concatenate([np.linspace(1, 0, 2400), np.zeros(at(1440) - at(1396) - 2400)])[:, None]
mix = music * .85 * duck + voice + .10 * reverb(voice); mix = highpass(mix, 28)
mix[-at(20):] *= np.linspace(1, 0, at(20))[:, None]; mix = np.tanh(mix * 1.5) ; mix *= .89 / abs(mix).max()
with wave.open(str(HERE / "public/music.wav"), "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(R); w.writeframes((mix * 32767).astype("<i2").tobytes())
for a in range(0, T["length"], 90): s = slice(at(a), at(a + 90)); print(a, "mix", round(20 * np.log10(np.sqrt((mix[s] ** 2).mean()) + 1e-9), 1), "voice", round(20 * np.log10(np.sqrt((voice[s] ** 2).mean()) + 1e-9), 1), "music", round(20 * np.log10(np.sqrt(((music * .85 * duck)[s] ** 2).mean()) + 1e-9), 1))
