"""The practice voice: real speech from this Mac, reshaped into whispers and shouts. No key, no credits, no internet.

It exists so the game can be played and tested offline. It slips on purpose now and then, the way a real model does.
Nothing it says is ever counted as a finding about Sarvam.
"""
import asyncio
import atexit
import hashlib
import json
import random
import re
import shutil
import subprocess
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

import config
from evaluator import audio
from runner.clients import Synth, to_wav

RATE = 22050
VOICES = {"lekha_hi": ("Lekha", "hindi"), "rishi_en": ("Rishi", "english")}
SHOUT = 1.7   # how much a shout raises the pitch: these computer voices have no real shout to borrow
SLIP = 0.22   # chance that a tagged line does not come out as asked


def available():
    return shutil.which("say") is not None


class _Helper:
    """speaker.swift, built once and left running: starting a new "say" for every sentence can take ten seconds."""

    def __init__(self):
        self.lock, self.proc, self.broken = threading.Lock(), None, False

    def start(self):
        source, tool = Path(__file__).with_name("speaker.swift"), config.ROOT / "data" / "speaker"
        if not tool.exists() or tool.stat().st_mtime < source.stat().st_mtime:
            tool.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["swiftc", "-O", "-o", str(tool), str(source)], check=True, capture_output=True, timeout=120)
        self.proc = subprocess.Popen([str(tool)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        atexit.register(self.proc.kill)

    def speak(self, name, text, rate):
        with self.lock, tempfile.TemporaryDirectory() as d:
            if self.proc is None or self.proc.poll() is not None:
                self.start()
            out = Path(d) / "a.f32"
            self.proc.stdin.write(json.dumps(dict(voice=name, text=text, rate=rate, out=str(out)), ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
            r = json.loads(self.proc.stdout.readline())
            if not r["ok"]:
                raise RuntimeError("no sound came back")
            x = np.fromfile(out, "<f4").astype(float)
            n = int(len(x) * RATE / r["rate"])
            return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


_helper = _Helper()


@lru_cache(maxsize=256)
def _say(name, text, rate):
    if not _helper.broken:
        try:
            return _helper.speak(name, text, rate)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            _helper.broken = True  # no Swift on this Mac: use the slower command
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "a.wav"
        subprocess.run(["say", "-v", name, "-r", str(int(178 * rate)), "-o", str(out), f"--data-format=LEI16@{RATE}", "--", text],
                       check=True, capture_output=True, timeout=60)
        return audio.read_wav(out.read_bytes())[0]


def hum(text, seconds=None, pitch=130, seed=0):
    """Speech-like sound without words, for computers that have no "say" command and for tests."""
    rng = np.random.default_rng(seed)
    out = []
    for word in text.split():
        for _ in range(max(1, len(word) // 3)):
            n = int(RATE * 0.17)
            f0 = pitch * (1 + 0.12 * np.sin(np.arange(n) / n * 3 + rng.random()))
            pulse = np.diff(np.floor(np.cumsum(f0) / RATE), prepend=0)
            src = np.convolve(pulse, np.exp(-np.arange(200) / 30), "same")
            spec, hz = np.fft.rfft(src), np.fft.rfftfreq(n, 1 / RATE)
            for f, bw in ((rng.uniform(300, 800), 90), (rng.uniform(1000, 2200), 120), (2700, 200)):
                spec = spec * (0.15 + 1 / (1 + ((hz - f) / bw) ** 2))
            v = np.fft.irfft(spec, n) * np.hanning(n) ** 0.4
            out += [v / (np.abs(v).max() + 1e-9) * 0.3, rng.normal(0, 0.012, int(RATE * 0.03))]
        out.append(np.zeros(int(RATE * 0.05)))
    return np.concatenate(out)


def whispered(x, seed=0):
    """Keep the shape of the mouth, replace the vocal cords with breath."""
    size, hop = 660, 165
    x = np.pad(np.append(x[0], x[1:] - 0.94 * x[:-1]), (size, size))  # drops the low energy that vocal cords add
    win = np.hanning(size)
    cut = np.lib.stride_tricks.sliding_window_view(x, size)[::hop] * win
    ceps = np.fft.irfft(np.log(np.abs(np.fft.rfft(cut, 1024)) + 1e-6))
    ceps[:, 1:30] *= 2
    ceps[:, 30:] = 0
    shape = np.exp(np.fft.rfft(ceps).real)
    noise = np.random.default_rng(seed).normal(0, 1, cut.shape) * win
    y = np.fft.irfft(np.fft.rfft(noise, 1024) * shape)[:, :size] * win
    out = np.zeros(len(x))
    for i, row in enumerate(y):
        out[i * hop:i * hop + size] += row
    out = out[size:-size]
    return out / (np.abs(out).max() + 1e-9) * 0.35


def shouted(x):
    """Higher, brighter, harder. x was spoken slowly enough to land at normal speed."""
    n = int(len(x) / SHOUT)
    y = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    spec, hz = np.fft.rfft(y), np.fft.rfftfreq(n, 1 / RATE)
    y = np.fft.irfft(spec * (0.35 + 2.4 / (1 + np.exp(-(hz - 900) / 250))), n)
    return np.tanh(y / (np.sqrt((y ** 2).mean()) + 1e-9) * 0.9) * 0.85


def noise(kind, name, seed=0):
    """A rough laugh, cry, sigh or cough. Only good enough to follow the game with."""
    rng = np.random.default_rng(seed)
    if kind == "cough":
        burst = lambda s: rng.normal(0, 1, int(RATE * s)) * np.exp(-np.arange(int(RATE * s)) / (RATE * s / 4))
        x = np.r_[burst(0.22), np.zeros(int(RATE * 0.12)), burst(0.3)]
        return np.convolve(x, np.ones(9) / 9, "same") * 0.8
    text, rate = dict(laugh=("हा हा हा हा" if name == "Lekha" else "ha ha ha ha", 1.35), cry=("ऊँ हूँ हूँ" if name == "Lekha" else "oo hoo hoo", 0.7), sigh=("हाह" if name == "Lekha" else "haah", 0.6))[kind]
    x = _say(name, text, rate) if available() else hum(text, pitch=190)
    x = x / (np.abs(x).max() + 1e-9) * 0.4
    return whispered(x, seed) if kind == "sigh" else x


def plan(parts, seed, slip=SLIP):
    """What this take will really do: a list of (text, state). A slip loses the whisper partway, as real models do."""
    rng = random.Random(seed)
    out = [(p["text"], p["state"]) for p in parts]
    soft = [i for i, (_, s) in enumerate(out) if s == "whisper"]
    if soft and rng.random() < slip * (1 + 0.5 * (len(soft) > 2)):
        start = rng.choice(soft[1:] or soft)
        out = [(t, "normal" if i >= start and s == "whisper" else s) for i, (t, s) in enumerate(out)]
    return out


def render(voice, parts, seed, pace=1.0, slip=SLIP, sounds=()):
    """(samples, {words, sounds}). The marks say when each sentence and each sound really was."""
    name = VOICES.get(voice, ("Rishi", "english"))[0]
    clips, marks = [np.zeros(int(RATE * 0.12))], dict(words=[], sounds=[])
    lost = random.Random(seed + 1).randrange(len(sounds)) if sounds and random.Random(seed + 2).random() < slip else None

    def add(x, gap):
        start = sum(map(len, clips)) / RATE
        clips.extend([x, np.zeros(int(RATE * gap / pace))])
        return round(start, 2), round(start + len(x) / RATE, 2)

    def make(pos):
        for i, s in enumerate(sounds):
            if s["pos"] == pos and i != lost:
                a, b = add(noise(s["kind"], name, i), 0.3)
                marks["sounds"].append(dict(start=a, end=b, kind=s["kind"], p=None))
    for i, (text, state) in enumerate(plan(parts, seed, slip if not sounds else 0)):  # one slip at a time
        make(i)
        rate = round(pace / (SHOUT if state == "shout" else 1), 2)
        x = _say(name, text, rate) if available() else hum(text, seed=i)
        if not len(x) or np.abs(x).max() < 1e-3:
            continue
        x = x / np.abs(x).max() * 0.5
        x = whispered(x, seed=i) if state == "whisper" else shouted(x) if state == "shout" else x
        a, b = add(x, 0.22)
        marks["words"].append(dict(text=text, start=a, end=b))
    make(len(parts))
    return np.concatenate(clips), marks


class PracticeTTS:
    async def close(self):
        pass

    async def synthesize(self, payload, parts, take, slip=SLIP):
        from chupke import levels
        key = f"{payload['speaker']}|{payload['text']}|{take}"
        seed = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)
        loop = asyncio.get_running_loop()
        start = loop.time()
        try:
            x, marks = await asyncio.to_thread(render, payload["speaker"], parts, seed, payload.get("pace", 1.0), slip, levels.sounds(payload["text"]))
        except Exception as e:
            return Synth(500, error=f"Practice voice: {type(e).__name__}", request_id=None)
        spoken = re.sub(r"\s+", " ", " ".join(p["text"] for p in parts))
        r = Synth(200, to_wav(x, RATE), (loop.time() - start) * 1000, request_id=f"practice-{seed:08x}", mock_spoken=spoken)
        r.marks = marks
        return r
