"""One long reading in every language. A request takes 500 characters, so a chapter is many requests, and none of them knows the one before.

Two kinds of sentence break are compared: breaks inside a request, and breaks where one request ends and the next begins.
If the voice carries on as a person would, both kinds should change pitch, volume and pace by about the same.
"""
import random
import re

import numpy as np
import yaml

import config
from chupke import engine
from db import store
from evaluator import audio
from lab.net import sound
from lab.tests import split_long
from runner.clients import to_wav
from runner.suites import CODES

SIZE = 480
SIDE_S = 1.5  # speech compared on each side of a break


def texts():
    return {x["lang"]: x["text"] for x in yaml.safe_load((config.ROOT / "cases" / "literature.yaml").read_text())}


def pauses(x, rate, shortest=0.25):
    """[(start, end)] in samples: silences long enough to be a sentence break."""
    step = rate // 100
    f = x[:len(x) // step * step].reshape(-1, step)
    quiet, out, start = np.sqrt((f ** 2).mean(axis=1)) < 10 ** (-42 / 20), [], None
    for i, q in enumerate([*quiet, False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) / 100 >= shortest and start > 0:
                out.append((start * step, i * step))
            start = None
    return out


def jump(before, after, rate):
    """How far the voice moves across a break: semitones and dB. None when a side has no clear pitch."""
    n = int(SIDE_S * rate)
    a, b = sound(before[-n:], rate), sound(after[:n], rate)
    if not all((a["pitch_hz"], b["pitch_hz"])) or None in (a["loud_db"], b["loud_db"]):
        return None
    return dict(pitch=round(abs(12 * np.log2(b["pitch_hz"] / a["pitch_hz"])), 2), loud=round(abs(b["loud_db"] - a["loud_db"]), 2))


def ends(text):
    """How many sentences end before the last one does."""
    return len(re.findall(r"[.!?।॥]+[\"'”’)]*\s+(?=\S)", text.strip()))


def compare(parts, rate, scripts):
    """{inside: [...], seam: [...]} for the parts of one chapter. A join always follows a whole sentence, so it is only compared with
    sentence ends. In a part with n sentence ends those are taken to be its n longest pauses: the voice also moves at commas, but less."""
    inside, seam = [], []
    for x, script in zip(parts, scripts):
        n = ends(script)
        for a, b in sorted(pauses(x, rate), key=lambda p: p[0] - p[1])[:n]:
            if a > SIDE_S * rate and len(x) - b > SIDE_S * rate and (j := jump(x[:a], x[b:], rate)):
                inside.append(j)
    for x, y in zip(parts, parts[1:]):
        if j := jump(trim(x, rate), trim(y, rate), rate):
            seam.append(j)
    return dict(inside=inside, seam=seam)


def trim(x, rate):
    i = audio.analyse(x, rate)
    return x if i["silent"] else x[int(i["lead_s"] * rate):len(x) - int(i["trail_s"] * rate)]


def verdict(groups, what, deals=5000):
    """Medians, and how often mixing the two kinds at random gives a difference this big. groups: one {inside, seam} per
    language. The mixing stays inside a language, because languages differ in pitch and in how many sentence ends they have."""
    pick = lambda kind: [np.array([j[what] for j in g[kind]]) for g in groups]
    seams, insides = pick("seam"), pick("inside")
    a, b = np.concatenate(seams), np.concatenate(insides)
    if len(a) < 3 or len(b) < 3:
        return None
    real, rng, hits = np.median(a) - np.median(b), np.random.default_rng(1), 0
    pools = [np.concatenate(p) for p in zip(seams, insides)]
    for _ in range(deals):
        mixed = [rng.permutation(p) for p in pools]
        hits += np.median(np.concatenate([m[:len(s)] for m, s in zip(mixed, seams)])) - np.median(np.concatenate([m[len(s):] for m, s in zip(mixed, seams)])) >= real
    return dict(seam=round(float(np.median(a)), 2), inside=round(float(np.median(b)), 2), n_seam=len(a), n_inside=len(b), luck=float((hits + 1) / (deals + 1)))


async def run(runner):
    """Makes what is missing: one chapter in each language, with its first voice."""
    con, studio = runner.con, runner.studio
    have = {r[0] for r in con.execute("SELECT prompt FROM probe_clips WHERE stage='chapter'")}
    for lang, text in random.Random(1).sample(sorted(texts().items()), 11):
        voice, parts = next(iter(engine.CAST["sarvam"][lang])), split_long(text, SIZE)
        for i, part in enumerate(parts, 1):
            pid = f"chapter/{lang}/{i:02d}"
            if pid in have:
                continue
            payload = dict(text=part, language_code=CODES[lang], model=config.MODEL, speaker=voice, pace=1.0)
            r = await studio.speak(con, "sarvam", payload, None, pid)
            if r.status != 200 or not r.audio:
                print(pid, engine.why(r), flush=True)
                continue
            x, rate = audio.read_wav(r.audio)
            cid = pid.replace("/", "-")
            path = config.DATA / "probe-clips" / f"{cid}.wav"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(to_wav(x, rate))
            store.insert(con, "probe_clips", dict(id=cid, stage="chapter", prompt=pid, cat="chapter", lang=lang, voice=voice, model=config.MODEL, script=part, want=part, status=200, request_id=r.request_id,
                         warnings_json=store.dumps(r.warnings), audio_path=str(path.relative_to(config.DATA)), duration_s=len(x) / rate, total_ms=r.total_ms, flags_json="[]"))
        print(lang, len(parts), "parts", flush=True)


def results(con):
    """Per language and all together. Reads the clips, so the page keeps the answer."""
    by = {}
    for r in con.execute("SELECT lang, voice, script, audio_path, duration_s FROM probe_clips WHERE stage='chapter' ORDER BY prompt"):
        by.setdefault(r["lang"], []).append(r)
    out, every = [], []
    for lang, rows in by.items():
        clips = [audio.read_wav((config.DATA / r["audio_path"]).read_bytes()) for r in rows]
        kinds = compare([c[0] for c in clips], clips[0][1], [r["script"] for r in rows])
        every.append(kinds)
        out.append(dict(lang=lang, voice=rows[0]["voice"], parts=len(rows), minutes=round(sum(r["duration_s"] for r in rows) / 60, 1), pitch=verdict([kinds], "pitch", 1000), loud=verdict([kinds], "loud", 1000)))
    return dict(langs=out, pitch=verdict(every, "pitch"), loud=verdict(every, "loud"))
