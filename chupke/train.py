"""Learn how much each measurement counts, and test on voices that were left out.

python -m chupke.train MANIFEST.json     # writes weights.json

MANIFEST is a list of {voice, group, label, normal: [wav...], clips: [wav...]}. "normal" is the same voice and the same
words with no tag. The shipped weights used 317 public clips of Sarvam's latest TTS model from TagCheck
(github.com/Alafedoyinsola/tagcheck, MIT licence). The label is the tag that was asked for, not a person's opinion.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from chupke import listen
from evaluator import audio


def read_group(g):
    read = lambda p: audio.read_wav(Path(p).read_bytes())
    base = listen.baseline([read(p) for p in g["normal"]])
    rows = []
    for label, paths in ((g["label"], g["clips"]), ("normal", g["normal"])):
        for p in paths:
            x = [listen.relative(s, base) for _, s in listen.windows(listen.frames(*read(p))) if s]
            if x:
                rows.append(dict(voice=g["voice"], label=listen.STATES.index(label), x=np.array(x), path=p, group=g["group"]))
    return rows


def load(manifest):
    with ProcessPoolExecutor(4) as pool:
        return [r for rows in pool.map(read_group, manifest) for r in rows]


def fit(rows, ridge=0.002):
    """Multinomial logistic regression by Newton's method."""
    x = np.concatenate([r["x"] for r in rows])
    y = np.concatenate([np.full(len(r["x"]), r["label"]) for r in rows])
    w = np.concatenate([np.full(len(r["x"]), 1 / len(r["x"])) for r in rows])  # every clip counts the same
    for k in range(3):                                                          # and so does every state
        if (y == k).any():
            w[y == k] /= w[y == k].sum()
    w /= w.sum()
    mean, scale = x.mean(0), x.std(0) + 1e-6
    z = np.c_[np.clip((x - mean) / scale, -4, 4), np.ones(len(x))]
    d, hot = z.shape[1], np.eye(3)[y]
    keep = ridge * np.diag(np.tile(np.r_[np.ones(d - 1), 1e-4], 3))
    b = np.zeros(3 * d)
    for _ in range(30):
        s = z @ b.reshape(3, d).T
        p = np.exp(s - s.max(1, keepdims=True))
        p /= p.sum(1, keepdims=True)
        grad = (((p - hot) * w[:, None]).T @ z).ravel() + keep @ b
        hess = keep.copy()
        for i in range(3):
            for j in range(3):
                hess[i * d:(i + 1) * d, j * d:(j + 1) * d] += (z * (w * p[:, i] * ((i == j) - p[:, j]))[:, None]).T @ z
        step = np.linalg.solve(hess, grad)
        b -= step
        if np.abs(step).max() < 1e-6:
            break
    b = b.reshape(3, d)
    return mean, scale, b[:, :-1], b[:, -1]


def judge(row, w):
    """The state most of the clip is in, ignoring unclear moments."""
    p = listen.smooth(listen.probabilities(row["x"], w))
    sure = p.max(1) >= listen.SURE
    if sure.mean() < 0.5:
        return None, p
    return int(np.bincount(p[sure].argmax(1), minlength=3).argmax()), p


def held_out(rows):
    """Confusion counts per clip and per moment. Each voice is judged by weights that never heard it."""
    clip, moment = np.zeros((3, 4), int), np.zeros((3, 4), int)
    wrong = []
    for v in sorted({r["voice"] for r in rows}):
        w = fit([r for r in rows if r["voice"] != v])
        for r in (r for r in rows if r["voice"] == v):
            got, p = judge(r, w)
            clip[r["label"], 3 if got is None else got] += 1
            if got != r["label"]:
                wrong.append((r["path"], listen.STATES[r["label"]], "unclear" if got is None else listen.STATES[got]))
            for q in p:
                moment[r["label"], int(q.argmax()) if q.max() >= listen.SURE else 3] += 1
    return clip, moment, wrong


def main(path):
    rows = load(json.loads(Path(path).read_text()))
    clip, moment, wrong = held_out(rows)
    mean, scale, coef, bias = fit(rows)
    listen.WEIGHTS.write_text(json.dumps(dict(
        features=listen.FEATURES, states=listen.STATES, mean=mean.round(5).tolist(), scale=scale.round(5).tolist(),
        coef=coef.round(5).tolist(), bias=bias.round(5).tolist(),
        test=dict(method="Each voice judged by weights that never heard it", voices=len({r["voice"] for r in rows}), clips=len(rows),
                  columns=[*listen.STATES, "unclear"], clip=clip.tolist(), moment=moment.tolist())), indent=1))
    print("rows = asked for, columns =", *listen.STATES, "unclear")
    print("clips\n", clip, "\nmoments, %\n", (100 * moment / moment.sum(1, keepdims=True)).round(1))
    print("weights", listen.FEATURES, "\n", coef.round(2))
    print(len(wrong), "clips not matched:", *(f"{Path(p).stem.rsplit('_', 1)[0]}: {a} heard as {b}" for p, a, b in wrong if b != "unclear"), sep="\n  ")


if __name__ == "__main__":
    main(sys.argv[1])
