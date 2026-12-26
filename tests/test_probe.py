"""The wide test: fair prompts, and flags that mean something."""
import json

import numpy as np
import pytest

import config
from chupke import levels
from evaluator import text as T
from probe import chapter, judge, prompts


@pytest.fixture
def public(tmp_path):
    f = config.DATA / "public" / "tts_robustness.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps([dict(text=f"{c} {lang} {i}", language=lang, category=c) for c in prompts.CATS for lang in prompts.SHORT for i in range(7)] + [dict(text="kal milenge", language="hi", category="Romanized")]))


def test_every_prompt_is_sendable_and_known(public):
    x = prompts.every()
    assert {p["cat"] for p in x} == set(prompts.NAMES) and not any("kal milenge" in p["script"] for p in x)  # the docs say not to send romanised text
    for p in x:
        assert p["voice"] and (len(p["script"]) <= config.CHAR_LIMIT or p["cat"] == "length"), p["id"]
        if p["count"]:
            word, n = p["count"]
            assert judge.repeats(p["count"], p["want"]) == (n, n), p["id"]


def test_messy_text_still_has_the_same_words():
    for lang, x in levels.LINES.items():
        line = x["scenes"]["corridor"]["line"]
        for name, s in prompts.messy(line).items():
            clean = s.replace("&nbsp;", " ").replace("।", "। ").replace(".", ". ")
            assert T.tokens(clean) == T.tokens(line), (lang, name)


P = dict(expect=200, count=None)
FINE = dict(silent=False, gap=0.4, gap_at=1.0, tail=0.2, pace=0.08, clipped=0)
kinds = lambda *a: [f["kind"] for f in judge.flags(*a)]


def test_flags():
    assert kinds(P, 200, FINE, [], 0.08) == []
    assert kinds(P, 200, FINE | dict(gap=10.0), [], None) == ["gap"] and kinds(P, 200, FINE | dict(tail=3), [], None) == ["tail"]
    assert kinds(P, 200, FINE | dict(pace=0.2), [], 0.08) == ["length"] and kinds(P, 200, FINE | dict(silent=True), None, None) == ["silent"]
    assert kinds(P, 200, FINE, [dict(kind="missing", script="a", heard="")], None) == ["words"]
    assert kinds(P, 400, None, None, None) == ["status"] and kinds(P | dict(expect=400), 400, None, None, None) == [] and kinds(P | dict(expect=400), 200, FINE, None, None) == ["status"]
    many = P | dict(count=["मीरा", 14])
    assert kinds(many, 200, FINE | dict(heard_times=24), None, None) == ["count"] and kinds(many, 200, FINE | dict(heard_times=13), None, None) == []  # one off can be the transcriber


def test_gaps_are_measured_between_words():
    x = 0.2 * np.sin(np.arange(16000 * 6) / 9)
    s = judge.signal(x, 16000, [dict(start=0.1, end=1.0), dict(start=4.0, end=4.5)])
    assert (s["gap"], s["gap_at"], s["tail"]) == (3.0, 1.0, 1.5) and judge.signal(x, 16000, [dict(start=3.0, end=5.9)])["gap"] == 3.0


def test_a_jump_at_the_seams_is_found():
    rng = np.random.default_rng(2)
    move = lambda size: [dict(pitch=abs(rng.normal(size, 0.5)), loud=1.0) for _ in range(40)]
    assert chapter.verdict([dict(seam=move(4), inside=move(1))], "pitch")["luck"] < 0.01 < chapter.verdict([dict(seam=move(1), inside=move(1))], "pitch")["luck"]
    assert chapter.verdict([dict(seam=[], inside=move(1))], "pitch") is None


def test_joins_are_compared_with_sentence_ends_not_commas():
    rate, tone = 16000, lambda f, s: 0.3 * np.sin(np.arange(int(16000 * s)) * 2 * np.pi * f / 16000)
    quiet = lambda s: np.zeros(int(16000 * s))
    assert chapter.ends("एक, दो। तीन? चार।") == 2 and chapter.ends("One, two.") == 0
    x = np.concatenate([tone(150, 2), quiet(0.3), tone(150, 2), quiet(0.7), tone(200, 2)])  # a comma, then a full stop
    got = chapter.compare([x, x], rate, ["One, two. Three."] * 2)
    assert len(got["inside"]) == 2 and len(got["seam"]) == 1 and all(abs(j["pitch"] - 4.98) < 0.3 for j in got["inside"] + got["seam"])
