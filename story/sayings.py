"""The sayings file, and one fair way to score a saying. The game and the Sayings test both use this."""
from difflib import SequenceMatcher
from functools import cache

import yaml

import config
from evaluator import text as T
from runner import suites

KEPT, LOST = 0.10, 0.45  # share of letters that differ. First guesses: tune them on clips people have checked


@cache
def load():
    data = yaml.safe_load((config.ROOT / "cases" / "sayings.yaml").read_text())
    for lang, x in data["languages"].items():
        if lang not in suites.CODES or set(x["sayings"]) != set(data["meanings"]):
            raise ValueError(f"sayings.yaml: {lang} needs one saying for each meaning")
    return data


@cache
def index():
    """{text: (language, meaning)}. The everyday sentence has the meaning "plain"."""
    out = {}
    for lang, x in load()["languages"].items():
        out[x["plain"]] = (lang, "plain")
        out |= {s["text"]: (lang, m) for m, s in x["sayings"].items()}
    return out


def voice(lang):
    return load()["languages"][lang]["voice"]


def letters(ref, heard):
    """Share of letters that differ. Spaces are ignored, because transcribers split words differently. Words are not
    counted: in a three-word saying, one changed vowel sign would already read as 33% wrong."""
    a, b = ("".join(T.words(suites.strip_tags(x))) for x in (ref, heard))
    return T.distance(a, b) / max(1, len(a))


def status(share):
    return None if share is None else "kept" if share <= KEPT else "lost" if share > LOST else "unsure"


def diff(ref, heard):
    a, b = T.words(suites.strip_tags(ref)), T.words(heard)
    return [dict(op=op, ref=" ".join(a[i:j]), hyp=" ".join(b[k:n])) for op, i, j, k, n in SequenceMatcher(None, a, b, autojunk=False).get_opcodes()]


def lab_input():
    """Every saying and every everyday sentence, in the lab's "language | text" form."""
    rows = [f"{lang} | {t}" for lang, x in load()["languages"].items() for t in (x["plain"], *(s["text"] for s in x["sayings"].values()))]
    return dict(name="All 11 languages", lang="hindi", speaker=voice("hindi"), text="\n".join(rows))
