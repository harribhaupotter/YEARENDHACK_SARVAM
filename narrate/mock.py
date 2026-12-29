"""An offline voice (espeak-ng) that really speaks all 11 languages and makes mistakes on purpose. It costs nothing.

The words "heard" are the words it was told to say, not a transcription. So the mock shows that the checks and repairs work
together. It says nothing about how often the real model fails, or how well a real transcriber would catch it.
"""
import asyncio
import re
import shutil
import subprocess
from functools import lru_cache

import numpy as np

from chupke import listen
from chupke.engine import NORMAL
from evaluator import audio, text as T
from narrate import script
from narrate.check import Take
from probe.chapter import trim
from runner.suites import CODES, strip_tags

KINDS = ("skip", "jump", "loop", "misread", "cut", "gap")
MARKS = {"&nbsp;": " and n b s p ", "**": " asterisk asterisk ", "#": " hash "}


class Missing(Exception):
    pass


@lru_cache(maxsize=512)
def _say(text, code, whisper, pitch):
    if not shutil.which("espeak-ng"):
        raise Missing("The mock voice needs espeak-ng. Install it with your package manager (dnf, apt or brew install espeak-ng).")
    voice = {"od": "or"}.get(code[:2], code[:2]) + ("+whisper" if whisper else "")
    r = subprocess.run(["espeak-ng", "-v", voice, "-p", str(pitch), "--stdin", "--stdout"], input=text.encode(), capture_output=True, timeout=60, check=True)
    x, rate = audio.read_wav(r.stdout)
    x = trim(x, rate)
    return x, rate


def longest(part):
    words = sorted({w.strip(".,;:!?।॥—–-\"'“”‘’()") for w in strip_tags(script.clean(part)).split()}, key=lambda w: (-len(w), w))
    return [w for w in words if len(T.tokens(w)) == 1]


def plant(parts):
    """{part number: mistake}. Every third part stays clean, so false alarms show up too."""
    out, queue = {}, list(KINDS)
    free = [n for n, p in enumerate(parts) if n and p == script.clean(p) and "<" not in p and len(longest(p)) > 1]
    if free:  # the longest word of the story, usually a name, is the one said wrong
        out[max(free, key=lambda n: len(longest(parts[n])[0]))] = "misread"
        queue.remove("misread")
    for n, p in enumerate(parts):
        if n in out:
            continue
        lines = script.sentences(script.clean(p))
        if sum(e == "whisper" for _, e in lines) > 1:
            out[n] = "fade"
        elif n % 3 and p == script.clean(p):
            fits = lambda k: k == "jump" and "<" not in p and len(parts) > 3 or k == "skip" and len(lines) > 2 or k in ("loop", "gap", "cut") and len(p.split()) > 8
            if kind := next((k for k in queue if fits(k)), None):
                out[n] = kind
                queue.remove(kind)
                queue = queue or [k for k in KINDS if k != "misread"]
    return out


class MockVoice:
    def __init__(self, lang, parts=(), faults=None):
        self.code, self.faults = CODES[lang], faults or {}
        self.wrong = {}
        for n, kind in self.faults.items():
            if kind == "misread":
                word, other = longest(parts[n])[:2]
                self.wrong[n] = (word, other)
        self.base = listen.baseline([_say(NORMAL[lang], self.code, False, 50)])

    async def speak(self, text, n, attempt):
        return await asyncio.to_thread(self._speak, text, n, attempt)

    def _speak(self, text, n, attempt):
        fault, fresh = self.faults.get(n), attempt == 0  # skip, fade and misread come back until the request changes
        for mark, said in MARKS.items():
            text = text.replace(mark, said)
        lines = [(strip_tags(s), e == "whisper") for s, e in script.sentences(text)]
        if n in self.wrong:
            word, other = self.wrong[n]
            lines = [(re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", lambda _: other, s), w) for s, w in lines]
        if fault == "fade":
            lines = [(s, w and i == 0) for i, (s, w) in enumerate(lines)]
        if fault == "skip" and len(lines) > 2:
            del lines[max(range(1, len(lines) - 1), key=lambda i: len(lines[i][0]))]
        if fresh and fault == "cut":
            words = sum(len(s.split()) for s, _ in lines)
            keep, out = min(int(words * 0.6), words - 5), []
            for s, w in lines:
                if keep > 0:
                    out.append((" ".join(s.split()[:keep]), w))
                keep -= len(s.split())
            lines = out
        if fresh and fault == "loop":
            s, w = lines[-1]
            lines[-1] = (s + " " + " ".join(s.split()[-3:] * 4), w)
        chunks, words, at, rate = [], [], 0.0, 22050
        for i, (s, whisper) in enumerate(lines):
            x, rate = _say(s, self.code, whisper, 85 if fresh and fault == "jump" else 50)
            toks, size = s.split(), max(1, len(s))
            pos = 0
            for t in toks:  # espeak does not say when each word starts, so time is shared out by length
                words.append(dict(text=t, start=at + pos / size * len(x) / rate, end=at + (pos + len(t)) / size * len(x) / rate))
                pos += len(t) + 1
            quiet = 2.5 if fresh and fault == "gap" and i == (len(lines) - 1) // 2 else 0.3
            if fault == "gap" and fresh and len(lines) == 1:
                half = len(x) // 2
                x, quiet = np.concatenate([x[:half], np.zeros(int(2.5 * rate)), x[half:]]), 0.3
            chunks += [x, np.zeros(int(quiet * rate))]
            at += len(x) / rate + quiet
        return Take(np.concatenate(chunks), rate, words)
