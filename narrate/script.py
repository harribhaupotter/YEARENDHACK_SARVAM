"""Turns a long script into requests the model can take. Sarvam's guide for the expressive model: at most 500 characters, and an
emotion does not carry over from one request to the next, so its tag has to be repeated."""
import re

from book.page import tidy
from evaluator import text as T
from lab.tests import split_long
from runner.suites import EMOTIONS, TAG, strip_tags

SIZE = 480  # leaves room for a repeated tag
SPLIT = re.compile(rf"({TAG.pattern})")
END = re.compile(r"(?<=[.!?।॥…])\s+|\n+")


def clean(text):
    """No HTML or Markdown marks, which the model reads aloud. Its own 12 tags stay."""
    out = "".join(f" {p}" if i % 2 else f" {tidy(p)}" for i, p in enumerate(SPLIT.split(text)))
    return re.sub(rf"(<(?:{'|'.join(EMOTIONS)})>) ", r"\1", re.sub(r"\s+", " ", out)).strip()


def carry(pieces):
    """[(piece with the emotion it starts in, that emotion or None)]"""
    out, state = [], None
    for p in pieces:
        tags = [t for t in TAG.findall(p) if t[0] == "<"]
        starts = next((t[1:-1] for t in tags if p.lstrip().startswith(t) and t[1] != "/"), None)
        now = starts or state
        out.append((p if starts or not state else f"<{state}>{p}", now))
        if tags:
            state = None if tags[-1][1] == "/" else tags[-1][1:-1]
    return out


def parts(text):
    """One request each. An empty line always starts a new one."""
    return [p for p, _ in carry(p for block in re.split(r"\n\s*\n", text) for p in split_long(block, SIZE)) if T.tokens(strip_tags(p))]


def sentences(text):
    """[(sentence that can be sent alone, its emotion or None)]"""
    return [(s, e) for s, e in carry(s for s in END.split(text) if s) if T.tokens(strip_tags(s))]


def respell(text, say_as):
    for word, sounds in say_as.items():
        text = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", lambda _: sounds, text)
    return text
