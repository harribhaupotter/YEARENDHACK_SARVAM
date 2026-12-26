"""Did the voice really laugh, cry, sigh or cough, and where?

1. Where. Saaras gives the time of every word. Any other stretch of sound is something that is not a word.
2. What. Two open sound recognisers, both taught by people labelling YouTube clips and never by Sarvam, score that
   stretch: YAMNet (Google) and CED-small (Xiaomi). A small calibration, learned from Sarvam clips, combines them.

Nothing here decides alone: when the two are not sure, the answer is "unclear" and nobody is blamed.
Files: about 38 MB, fetched once into data/models and checked against the fingerprints below.
"""
import hashlib
import json
import sys
import threading
import urllib.request
from functools import cache
from pathlib import Path

import numpy as np

import config
from chupke.listen import RATE, resample

KINDS = ("laugh", "cry", "sigh", "cough")
SURE = 0.60      # below this the kind is "unclear"
ACCUSE = 0.85    # saying "that was a sigh, not a cough" blames the voice, so it needs more: some real coughs score 0.8 as a sigh
SHORT_S = 0.15   # a shorter stretch is the tail of a word, not a sound
JOIN_S = 0.35    # "ha ha ha" is one laugh
WEIGHTS = Path(__file__).with_name("sound_weights.json")
FILES = {
    "ced": ("https://huggingface.co/k2-fsa/sherpa-onnx-ced-small-audio-tagging-2024-04-19/resolve/afbf166bdf847d68f2adfe0c358be20d704c2289/model.int8.onnx",
            "ccb9f661014c047e5878a140eda1d816b5579a9ac32a196f062240872e32f489"),
    "yamnet": ("https://huggingface.co/zeropointnine/yamnet-onnx/resolve/ac2ca3bd45d12ec1f19f1144205ea529b4e9dedf/yamnet.onnx",
               "1510041dce24a2e9e84ec546807ac408ae496da6d1ed41bc3ccba649623f8e19"),
}
# Places of each kind in the two label lists: laughter, crying and whimpering, sighing and breathing, coughing.
CED = {"laugh": (16, 17, 18, 19, 20, 21), "cry": (22, 24, 25, 23), "sigh": (26, 44, 41, 45), "cough": (47, 48)}
YAM = {"laugh": (13, 14, 15, 16, 17, 18), "cry": (19, 21, 22, 20), "sigh": (23, 39, 36, 40), "cough": (42, 43)}
WHISPERING = 15  # the same place in CED's list
BREATH = 0.05     # above this, CED heard whispering. On human actors it was above for 30 of 30 whispers and for 0 of 150 other clips
YAM_N = 15600
_lock = threading.Lock()


@cache
def _load():
    import onnxruntime as ort
    opts, out = ort.SessionOptions(), {}
    opts.intra_op_num_threads = 2
    for name, (url, sha) in FILES.items():
        path = config.DATA / "models" / f"{name}.onnx"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != sha:
                raise RuntimeError(f"The downloaded {name} model is not the expected file")
            part = path.with_suffix(".part")
            part.write_bytes(data)
            part.replace(path)
        out[name] = ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])
    return out


def models():
    with _lock:
        return _load()


@cache
def _mel():
    mel, back = lambda f: 2595 * np.log10(1 + f / 700), lambda m: 700 * (10 ** (m / 2595) - 1)
    p, hz = back(np.linspace(0, mel(8000), 66)), np.linspace(0, 8000, 257)
    return np.array([np.maximum(0, np.minimum((hz - a) / (b - a), (c - hz) / (c - b))) for a, b, c in zip(p, p[1:], p[2:])]).T


def _ced(x):
    x = np.pad(x, (0, max(0, RATE - len(x))))[:int(9.9 * RATE)]
    x = np.pad(x, 256, mode="reflect")
    cut = np.lib.stride_tricks.sliding_window_view(x, 512)[::160] * np.hanning(513)[:-1]
    db = 10 * np.log10(np.maximum(1e-10, np.abs(np.fft.rfft(cut)) ** 2 @ _mel()))
    return models()["ced"].run(None, {"feats": np.maximum(db, db.max() - 120).T[None].astype("float32")})[0][0]


def _yamnet(x):
    x = np.pad(x, (0, max(0, YAM_N - len(x)))).astype("float32")
    runs = [models()["yamnet"].run(["output_0"], {"waveform": x[i:i + YAM_N]})[0].reshape(-1, 521).max(0) for i in range(0, len(x) - YAM_N + 1, 4800)]
    return np.max(runs, 0)


def scores(x):
    """Eight numbers for one stretch of sound: how much each recogniser hears each kind."""
    x = x / (np.abs(x).max() + 1e-9) * 0.5
    c, y = _ced(x), _yamnet(x)
    return np.log(np.array([c[list(CED[k])].max() for k in KINDS] + [y[list(YAM[k])].max() for k in KINDS]) + 0.003)


def stretches(x, words):
    """[(start, end)] of sound that is not a word. x is at 16 kHz."""
    level = np.sqrt(np.convolve(x ** 2, np.ones(400) / 400, "same"))[::160]
    if not len(level):
        return []
    free = level > max(0.004, level.max() * 0.03)
    t = np.arange(len(free)) * 0.01
    word = np.zeros(len(free), bool)
    for w in words:
        word |= (t >= w["start"] - 0.02) & (t <= w["end"] + 0.05)
    at, out = np.flatnonzero(free & ~word), []
    for i in at:
        if out and i - out[-1][1] <= JOIN_S * 100 and not word[out[-1][1]:i].any():
            out[-1][1] = i
        else:
            out.append([i, i])
    return [(round(a * 0.01, 2), round(b * 0.01 + 0.01, 2)) for a, b in out if (b - a + 1) * 0.01 >= SHORT_S]


def breath(x, a, b):
    """A second opinion on whispering, from a recogniser that knows nothing about Sarvam or about listen.py. x is at 16 kHz."""
    part = x[max(0, int(a * RATE)):int(b * RATE)]
    if len(part) < RATE // 2 or not np.abs(part).max() > 1e-4:
        return None
    try:
        return float(_ced(part / np.abs(part).max() * 0.5)[WHISPERING])
    except (ImportError, OSError, RuntimeError):
        return None


@cache
def _weights():
    w = json.loads(WEIGHTS.read_text())
    return np.array(w["mean"]), np.array(w["scale"]), np.array(w["coef"])


def classify(s, w=None):
    mean, scale, coef = w or _weights()
    z = np.r_[(s - mean) / scale, 1] @ coef
    p = np.exp(z - z.max())
    return p / p.sum()


def cut(x, a, b):
    return x[max(0, int((a - 0.05) * RATE)):int((b + 0.05) * RATE)]


def find(samples, rate, words):
    """[{start, end, kind, p}]. kind is "unclear" when the recognisers are not sure, or could not be loaded."""
    x, out = resample(np.asarray(samples, float), rate), []
    for a, b in stretches(x, words):
        try:
            p = classify(scores(cut(x, a, b)))
        except (ImportError, OSError, RuntimeError):  # no internet on the first run: we still know that and where a sound was made
            out.append(dict(start=a, end=b, kind="unclear", p=None))
            continue
        out.append(dict(start=a, end=b, kind=KINDS[p.argmax()] if p.max() >= SURE else "unclear", p={k: round(float(v), 3) for k, v in zip(KINDS, p)}))
    return out


def _fit(X, y, ridge=0.02):
    mean, scale = X.mean(0), X.std(0) + 0.1
    Z, W, Y = np.c_[(X - mean) / scale, np.ones(len(X))], np.zeros((X.shape[1] + 1, 4)), np.eye(4)[y]
    for _ in range(2000):
        P = np.exp(Z @ W)
        P /= P.sum(1, keepdims=True)
        W -= 0.5 * (Z.T @ (P - Y) / len(y) + ridge * np.r_[W[:-1], 0 * W[-1:]])
    return mean, scale, W


def train(manifest):
    """manifest: [{file, voice, event, words, at}], event one of KINDS or "none", at the stretch to use if known. Each voice is tested by weights that never heard it."""
    from evaluator import audio
    folder, X, y, V, plain, silent = Path(manifest).parent, [], [], [], [], 0
    for m in json.loads(Path(manifest).read_text()):
        x = resample(*audio.read_wav((folder / m["file"]).read_bytes()))
        parts = stretches(x, m["words"] or [])
        if m["event"] == "none":
            plain.append(len(parts))
        elif not parts:
            silent += 1
        else:
            X.append(scores(cut(x, *(m.get("at") or max(parts, key=lambda p: p[1] - p[0])))))
            y.append(KINDS.index(m["event"].lower()))
            V.append(m["voice"].split("_")[0])
    X, y, V = np.array(X), np.array(y), np.array(V)
    table, blamed = np.zeros((4, 5), int), 0
    for v in sorted(set(V)):
        w = _fit(X[V != v], y[V != v])
        for s, k in zip(X[V == v], y[V == v]):
            p = classify(s, w)
            table[k, p.argmax() if p.max() >= SURE else 4] += 1
            blamed += bool(p.max() >= ACCUSE and p[k] < 0.1)
    mean, scale, coef = _fit(X, y)
    test = dict(voices=len(set(V)), clips=len(y), silent=silent, wrongly_blamed=blamed, plain=len(plain), plain_with_sound=sum(n > 0 for n in plain), columns=[*KINDS, "unclear"], clip=table.tolist())
    WEIGHTS.write_text(json.dumps(dict(kinds=KINDS, mean=mean.round(5).tolist(), scale=scale.round(5).tolist(), coef=coef.round(5).tolist(), test=test), indent=1) + "\n")
    return test


if __name__ == "__main__":
    print(json.dumps(train(sys.argv[1]), indent=1))
