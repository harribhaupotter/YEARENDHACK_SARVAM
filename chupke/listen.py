"""How was it said? Decides whisper, normal or shout for every moment of a clip.

A whisper is not just a quiet voice, and Sarvam's whispers are not pure breath either: most keep some vocal-cord
sound. So no single number decides. Five measurements are taken, each relative to the SAME voice speaking normally,
because some voices are breathy all the time:

  voicing  share of speech frames with a regular vocal-cord pulse
  pulse    how clean that pulse is once the shape of the mouth is removed
  tilt     low against high energy. Relaxed vocal cords lose the low energy
  chest    energy below 400 Hz against 400 to 1000 Hz. It drops when someone shouts
  pitch    pitch of the pulse, in semitones. Shouting raises it

Volume is left out on purpose. Speech models even it out, so a whisper can be as loud as a shout, and leaving it out
of the test on unheard voices changed nothing. It only sets the height of the meter on screen.

How much each one counts was learned from real Sarvam clips, not chosen by hand: see train.py and weights.json.
When the evidence is mixed the answer is "unclear", and the game never blames anyone for an unclear moment.
"""
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np

RATE, HOP_S, FRAME_S = 16000, 0.01, 0.04
WINDOW_S = 0.6          # long enough to hold several vowels: single consonants are voiceless in normal speech too
STEP_S = 0.05
VOICED = 0.5            # periodicity of a voiced frame
SWITCH = 0.01           # chance of a change of state in one step: about one every 5 seconds
FRESH_S = 0.2           # speech that counts as one independent piece of evidence
SURE = 0.70             # below this the answer is "unclear"
STATES = ("whisper", "normal", "shout")
FEATURES = ("voicing", "pulse", "tilt", "chest", "pitch")
WEIGHTS = Path(__file__).with_name("weights.json")


@dataclass
class Baseline:
    """One voice speaking normally."""
    voicing: float
    pulse: float
    tilt: float
    chest: float
    pitch: float
    level: float


def resample(x, rate):
    if rate == RATE or not len(x):
        return x
    n = int(round(len(x) * RATE / rate))
    spec = np.fft.rfft(x)
    keep = n // 2 + 1
    out = np.zeros(keep, complex)
    out[:min(keep, len(spec))] = spec[:keep]
    return np.fft.irfft(out, n) * n / len(x)


def frames(samples, rate):
    """Per-frame measurements, 100 a second."""
    x = resample(np.asarray(samples, float), rate)
    size, hop = int(RATE * FRAME_S), int(RATE * HOP_S)
    x = np.pad(x, (size // 2, size))
    n = max(1, (len(x) - size) // hop)
    cut = np.lib.stride_tricks.sliding_window_view(x, size)[::hop][:n]
    cut = cut - cut.mean(axis=1, keepdims=True)
    db = 10 * np.log10((cut ** 2).mean(axis=1) + 1e-10)
    win = np.hanning(size)
    power = np.abs(np.fft.rfft(cut * win, 2048)) ** 2
    hz = np.fft.rfftfreq(2048, 1 / RATE)
    # Periodicity: autocorrelation of the band that holds the vocal-cord pulse, corrected for the window's own shape.
    low = power * ((hz > 60) & (hz < 1500))
    ac = np.fft.irfft(low)[:, :size]
    shape = np.fft.irfft(np.abs(np.fft.rfft(win, 2048)) ** 2)[:size]
    ac = ac / (ac[:, :1] + 1e-12) / (shape / shape[0] + 1e-3)
    lo, hi = RATE // 500, RATE // 70
    lag = ac[:, lo:hi].argmax(axis=1) + lo
    pick = np.arange(len(ac)), lag
    # The same test after dividing out the vocal tract's resonances, which can look periodic in a breathy voice.
    ceps = np.fft.irfft(np.log(power + 1e-10))
    ceps[:, 1:24] *= 2
    ceps[:, 24:] = 0
    flat = (power / np.exp(np.fft.rfft(ceps).real)) * ((hz > 80) & (hz < 3500))
    clean = np.fft.irfft(flat)[:, :size]
    clean = clean / (clean[:, :1] + 1e-12) / (shape / shape[0] + 1e-2)
    band = lambda a, b: 10 * np.log10(power[:, (hz >= a) & (hz < b)].sum(1) + 1e-9)
    active = db > max(-58.0, np.percentile(db, 95) - 40)
    return dict(voice=np.clip(ac[pick], 0, 1), pulse=clean[:, lo:hi].max(1), pitch=RATE / lag, db=db, active=active,
                tilt=band(80, 1000) - band(2000, 7000), chest=band(60, 400) - band(400, 1000))


def summary(f, on):
    """One value per measurement over the chosen frames, or None when there is too little speech."""
    voiced = on & (f["voice"] > VOICED)
    if on.sum() < 12:
        return None
    core = on & (f["db"] >= np.median(f["db"][on]))  # the louder half is mostly vowels, so "sh" and "s" cannot pass for breath
    return dict(voicing=float(voiced.sum() / on.sum()), pulse=float(np.mean(f["pulse"][core])),
                tilt=float(np.mean(f["tilt"][core])), chest=float(np.mean(f["chest"][core])),
                pitch=float(np.median(f["pitch"][voiced])) if voiced.sum() >= 6 else None, level=float(np.median(f["db"][on])))


def baseline(clips):
    """clips: [(samples, rate)] of one voice speaking normally."""
    parts = [frames(*c) for c in clips]
    f = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    s = summary(f, f["active"])
    if f["active"].sum() < 100 or not s or s["pitch"] is None:
        raise ValueError("The normal recording of this voice has too little clear speech to compare with")
    return Baseline(**s)


def relative(s, base):
    """Distance from this voice's normal speech, one number per measurement."""
    # No pulse means no pitch to compare, which says nothing either way.
    pitch = 0.0 if s["pitch"] is None else float(np.clip(12 * np.log2(s["pitch"] / base.pitch), -12, 12))
    return np.array([s["voicing"] - base.voicing, s["pulse"] - base.pulse, s["tilt"] - base.tilt,
                     s["chest"] - base.chest, pitch])


def windows(f):
    """(centre time, summary) for each step. Windows in a pause have no summary."""
    half, step = int(WINDOW_S / HOP_S / 2), int(STEP_S / HOP_S)
    n = len(f["db"])
    near = np.convolve(f["active"], np.ones(9), "same") > 0  # a pause is at least 0.1 s with no speech
    for c in range(0, n, step):
        part = {k: v[max(0, c - half):c + half + 1] for k, v in f.items()}
        yield c * HOP_S, summary(part, part["active"]) if near[c] else None


@cache
def weights():
    w = json.loads(WEIGHTS.read_text())
    return np.array(w["mean"]), np.array(w["scale"]), np.array(w["coef"]), np.array(w["bias"])


def probabilities(x, w=None):
    mean, scale, coef, bias = w or weights()
    z = (np.clip((np.atleast_2d(x) - mean) / scale, -4, 4)) @ coef.T + bias
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def smooth(p, prior=1 / 3):
    """Hidden Markov model: a voice rarely changes state, so neighbouring moments support each other.
    Windows overlap, so each one counts only for the new speech it brings."""
    if not len(p):
        return p
    emit = (np.clip(p, 1e-4, 1) / prior) ** (STEP_S / FRESH_S)
    n, move = len(p), np.full((3, 3), SWITCH / 2) + np.eye(3) * (1 - SWITCH * 1.5)
    fwd, bwd = np.zeros((n, 3)), np.ones((n, 3))
    fwd[0] = emit[0] / emit[0].sum()
    for i in range(1, n):
        fwd[i] = (fwd[i - 1] @ move) * emit[i]
        fwd[i] /= fwd[i].sum()
    for i in range(n - 2, -1, -1):
        bwd[i] = move @ (bwd[i + 1] * emit[i + 1])
        bwd[i] /= bwd[i].sum()
    out = fwd * bwd
    return out / out.sum(1, keepdims=True)


def listen(samples, rate, base):
    """The clip as a list of moments: {t, state, p, level, why}."""
    marks = list(windows(frames(samples, rate)))
    rel = [relative(s, base) for _, s in marks if s]
    p = iter(smooth(probabilities(np.array(rel)))) if rel else iter(())
    rel, out = iter(rel), []
    for t, s in marks:
        if s is None:
            out.append(dict(t=round(t, 2), state="silence", p=None, level=0.0))
            continue
        q, r = next(p), next(rel)
        best = int(q.argmax())
        out.append(dict(t=round(t, 2), state=STATES[best] if q[best] >= SURE else "unclear", p=[round(float(v), 3) for v in q],
                        level=round(float(np.clip((s["level"] - base.level + 25) / 35, 0, 1)), 2), rel=[round(float(v), 2) for v in r]))
    return out
