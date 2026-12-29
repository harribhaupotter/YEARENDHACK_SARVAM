"""Finds what a listener of a long reading would notice, by comparing the script with the words that were heard, and the sound with
the rest of the reading. It does not judge acting, and a laugh or a sigh is not checked here.

The limits come from recordings of the real model (December 2026): 101 parts of 11 chapters, one voice per language, never moved more
than 1.65 semitones or 0.95 dB from their own chapter and never paused for more than 0.7 s. In 88 ordinary clips the
transcriber never lost more than one word in a row and never added one.
"""
from dataclasses import dataclass
from difflib import SequenceMatcher
from statistics import median

import numpy as np

from chupke import listen
from evaluator import audio, text as T
from lab.net import sound
from narrate import script
from probe.chapter import pauses, trim
from runner.suites import TAG, strip_tags

PITCH_ST, LOUD_DB, GAP_S, WORDS = 2.5, 3.0, 1.5, 3
WEIGHT = dict(silent=9, misread=1)  # every other problem counts 3
NAMES = dict(silent="No sound", skip="Skipped words", cut="Stopped early", loop="Repeated itself", markup="Read formatting aloud", added="Added words",
             misread="Said a word wrong", gap="Long silence", jump="Voice changed", fade="Whisper faded")


@dataclass
class Take:
    samples: np.ndarray
    rate: int
    words: list  # [{text, start, end}] as heard


def heard(take, say_as):
    """[(word, start, end)]. A word that was sent the way it sounds counts as the word in the script."""
    out = [(t, w["start"], w["end"]) for w in take.words for t in T.words(w["text"])]
    for word, sounds in say_as.items():
        a, b = T.words(sounds), T.words(word)
        i = 0
        while a and i <= len(out) - len(a):
            if [t for t, *_ in out[i:i + len(a)]] == a:
                out[i:i + len(a)] = [(t, out[i][1], out[i + len(a) - 1][2]) for t in b]
                i += len(b)
            else:
                i += 1
    return out


def usual(takes):
    """The pitch and volume of the reading as a whole. None when it is too short to say."""
    s = [sound(trim(t.samples, t.rate), t.rate) for t in takes]
    pitch, loud = [x["pitch_hz"] for x in s if x["pitch_hz"]], [x["loud_db"] for x in s if x["loud_db"] is not None]
    return dict(pitch=median(pitch), loud=median(loud)) if len(pitch) >= 3 else None


def check(part, take, usual=None, base=None, say_as=None):
    """[{kind, note}] for one part. part: as written. base: this voice speaking normally, needed to hear a whisper."""
    want, out = script.clean(part), []
    add = lambda kind, note, **kw: out.append(dict(kind=kind, name=NAMES[kind], note=note, **kw))
    if audio.analyse(take.samples, take.rate)["silent"]:
        add("silent", "Nothing can be heard")
        return out
    lines = script.sentences(want)
    ref = [(w, n) for n, (s, _) in enumerate(lines) for w in T.words(strip_tags(s))]
    a, hyp = [w for w, _ in ref], heard(take, say_as or {})
    b = [w for w, *_ in hyp]
    ops, extra, times = SequenceMatcher(None, a, b, autojunk=False).get_opcodes(), [], {}
    for op, i, j, k, l in ops:
        if op == "equal":
            for x, y in zip(range(i, j), range(k, l)):
                times.setdefault(ref[x][1], []).append(hyp[y][1:])
            continue
        if (j - i) - (l - k) >= WORDS:
            add("cut" if j == len(a) else "skip", " ".join(a[i:j]))
        elif j - i == l - k:
            for x, y in zip(a[i:j], b[k:l]):
                if T.distance(x, y) > max(1, len(x) // 3):
                    add("misread", f"{x} → {y}", word=x)
        elif l - k > j - i:
            extra.append((l - k - (j - i), " ".join(b[k:l])))
    if again := T.loops(a, b):
        add("loop", again)
    elif extra and want != " ".join(part.split()):
        add("markup", "; ".join(t for _, t in extra))
    elif any(n >= WORDS for n, _ in extra):
        add("added", max(extra)[1])
    if long_ := pauses(take.samples, take.rate, GAP_S):
        x, y = max(long_, key=lambda p: p[1] - p[0])
        if y < len(take.samples) - take.rate * 0.1:  # silence at the very end is cut off anyway
            add("gap", f"{(y - x) / take.rate:.1f} s of silence at {x / take.rate:.0f} s")
    if usual and not TAG.search(part):  # a tag asks for another voice, so only plain parts are compared
        s = sound(trim(take.samples, take.rate), take.rate)
        st = 12 * np.log2(s["pitch_hz"] / usual["pitch"]) if s["pitch_hz"] else 0
        db = s["loud_db"] - usual["loud"] if s["loud_db"] is not None else 0
        if abs(st) > PITCH_ST or abs(db) > LOUD_DB:
            add("jump", f"{st:+.1f} semitones and {db:+.1f} dB from the rest of the reading")
    soft = [n for n, (_, e) in enumerate(lines) if e == "whisper" and n in times]
    if base and soft:
        moments = [m for m in listen.listen(take.samples, take.rate, base) if m["state"] in listen.STATES]
        lost = []
        for n in soft:
            now = [m["state"] for m in moments if times[n][0][0] <= m["t"] <= times[n][-1][1]]
            if now and now.count("whisper") < len(now) / 2:
                lost.append(n)
        if lost:
            add("fade", f"{len(lost)} of {len(soft)} whispered sentences were not a whisper")
    return out


def score(issues):
    return sum(WEIGHT.get(i["kind"], 3) for i in issues)
