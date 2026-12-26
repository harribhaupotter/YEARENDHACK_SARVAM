"""The player acts the line into the microphone. This turns the performance into a direction for the voice.

Nothing here is final: the page shows the result as cards that the player can change with one tap.
Recordings are never saved. In Sarvam mode they are sent to Saaras to find out when each word was said.
"""
import dataclasses
from difflib import SequenceMatcher

from chupke import levels, listen, sounds
from evaluator import text as T

LOUD_DB = 8  # both recordings come from the same microphone. Lively talk by three of four actors stayed below this


def normal(samples, rate):
    """How this person sounds when nothing is asked of them. Numbers only, kept by the browser."""
    return dataclasses.asdict(listen.baseline([(samples, rate)]))


def style(part, moments, breath, louder):
    ms = [m["state"] for m in moments if part["start"] <= m["t"] <= part["end"] and m["state"] not in ("silence", "unclear")]
    share = lambda s: sum(m == s for m in ms) / max(1, len(ms))
    # On recordings of people, the second judge never took a laugh or a sad voice for a whisper. Ours sometimes did.
    if breath > sounds.BREATH if breath is not None else share("whisper") >= 0.5:
        return "whisper"
    return "shout" if share("shout") >= 0.6 and louder >= LOUD_DB else "normal"


def direction(samples, rate, base, lines, transcript, words, wanted=()):
    """[{text, style} or {sound}] in the order they were performed."""
    moments = listen.listen(samples, rate, listen.Baseline(**base))
    found = [f for f in sounds.find(samples, rate, words) if f["end"] - f["start"] >= 0.2]
    keep = []
    for f in found:
        near = max(wanted, key=lambda k: f["p"][k], default=None) if f["p"] else None
        if f["kind"] != "unclear":
            keep.append(f)
        elif near and f["p"][near] >= 0.35:  # not sure, but it fits what this scene asks for: suggest it
            keep.append(f | dict(kind=near))
    said, card = T.words(transcript), T.words(" ".join(lines))
    if SequenceMatcher(None, said, card, autojunk=False).ratio() < 0.5:  # the player made up a new line
        lines = [p["text"] for p in levels.read(transcript)[0]]
    parts = [dict(text=t, state="normal") for t in lines]
    where = levels.spans(parts, words, levels.with_sounds(moments, keep))
    if where is None:
        raise ValueError("We could not hear any speech. Move closer to the microphone and try again.")
    x = listen.resample(samples, rate)

    def louder(a, b):
        f = listen.frames(x[int(a * listen.RATE):int(b * listen.RATE)], listen.RATE)
        s = listen.summary(f, f["active"])
        return s["level"] - base["level"] if s else 0
    out = [(b, dict(text=t, style=style(dict(start=a, end=b), moments, sounds.breath(x, a, b), louder(a, b)))) for t, (a, b) in zip(lines, where)]
    middle = [(a + b) / 2 for a, b in where]
    cards = [c for _, c in out]
    for f in sorted(keep, key=lambda f: -f["start"]):
        cards.insert(sum(m < (f["start"] + f["end"]) / 2 for m in middle), dict(sound=f["kind"]))
    return cards
