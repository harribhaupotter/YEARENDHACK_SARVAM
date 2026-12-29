"""Reads a long script, checks every part, and repairs only the parts that went wrong.

What it tries depends on what went wrong:
  formatting read aloud       send the clean text
  a word said wrong           send the spelling the author gave. Without one it asks the author: guessing costs credits and rarely helps
  a whisper that fades        one sentence per request. Sarvam's guide says that repeating the tag does not help
  everything else             the same text again, then one sentence per request
The best take wins, so a repair can never make a part worse. What is still wrong at the end is said openly.
"""
import asyncio
from collections import Counter
from types import SimpleNamespace

import numpy as np

from narrate import script
from narrate.check import Take, check, score, usual
from probe.chapter import trim

TRIES = 3
PAUSE_S = 0.35
AGAIN, CLEAN, SPELL, SINGLE = "Read it again", "Removed the formatting", "Used your spelling", "One sentence per request"


def join(takes, pause=PAUSE_S):
    """One recording, with the silence at the ends of each piece replaced by an even pause."""
    out, words, at, rate = [], [], 0.0, takes[0].rate
    for n, t in enumerate(takes):
        if t.rate != rate:
            raise ValueError("The pieces have different sample rates")
        x = trim(t.samples, rate)
        lead = _lead(t)
        words += [w | dict(start=w["start"] - lead + at, end=w["end"] - lead + at) for w in t.words]
        out += [x] + ([np.zeros(int(pause * rate))] if n < len(takes) - 1 else [])
        at += len(x) / rate + pause
    return Take(np.concatenate(out), rate, words)


def _lead(t):
    from evaluator import audio
    i = audio.analyse(t.samples, t.rate)
    return 0.0 if i["silent"] else i["lead_s"]


def step(part, issues, tried, say_as):
    """(what to do, the requests to send), or None when more tries are not worth the credits."""
    kinds, text = {i["kind"] for i in issues}, script.clean(part)
    send = script.respell(text, say_as)
    if "markup" in kinds and CLEAN not in tried:
        return CLEAN, [send]
    if "misread" in kinds and send != text and SPELL not in tried:
        return SPELL, [send]
    if kinds == {"misread"} and tried:
        return None
    single = [s for s, _ in script.sentences(send)]
    if len(single) > 1 and ("fade" in kinds or AGAIN in tried):
        return SINGLE, single
    return AGAIN, [send]


async def narrate(voice, text, say_as=None, limit=4):
    """voice: has base (listen.Baseline or None) and speak(text, part number, try number) -> Take."""
    say_as, parts, gate = say_as or {}, script.parts(text), asyncio.Semaphore(limit)
    if not parts:
        raise ValueError("There are no words to read")
    sent = Counter()

    async def say(texts, n, attempt):
        async def one(t):
            async with gate:
                sent["first" if attempt == 0 else "repair"] += len(t)
                return await voice.speak(t, n, attempt)
        got = await asyncio.gather(*map(one, texts))
        return got[0] if len(got) == 1 else join(got)

    first = await asyncio.gather(*(say([p], n, 0) for n, p in enumerate(parts)))
    normal = usual(first)

    async def mend(n, part):
        look = lambda take: check(part, take, normal, voice.base, say_as)
        best, now, tried, steps = first[n], look(first[n]), [], []
        before = now
        while now and len(tried) < TRIES and (todo := step(part, now, tried, say_as)):
            what, texts = todo
            take = await say(texts, n, len(tried) + 1)
            found = look(take)
            tried.append(what)
            steps.append(dict(what=what, requests=len(texts), issues=found))
            if score(found) < score(now):
                best, now = take, found
        return SimpleNamespace(part=part, first=first[n], best=best, before=before, after=now, steps=steps)

    done = await asyncio.gather(*(mend(n, p) for n, p in enumerate(parts)))
    return SimpleNamespace(parts=done, before=join([d.first for d in done]), after=join([d.best for d in done]), sent=dict(first=sent["first"], repair=sent["repair"]))
