"""Repair a story: what is found, what is tried, and that a repair never makes things worse."""
import asyncio
import shutil

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from narrate import check, repair, script
from narrate.check import Take

LINE = "Meera walked slowly to the old wooden door and listened. The wind was cold that night. Nobody answered her."
espeak = pytest.mark.skipif(not shutil.which("espeak-ng"), reason="the mock voice needs espeak-ng")


def take(said, seconds=None, hz=150):
    words = said.split()
    n = seconds or len(words) * 0.3
    t = np.arange(int(n * 16000)) / 16000
    return Take(0.3 * np.sign(np.sin(2 * np.pi * hz * t)), 16000, [dict(text=w, start=i * n / len(words), end=(i + 1) * n / len(words)) for i, w in enumerate(words)])


def kinds(part, said, **kw):
    return [i["kind"] for i in check.check(part, take(said), **kw)]


def test_an_emotion_is_repeated_in_every_request():
    assert script.sentences("<whisper>Come here. Be quiet.</whisper> Good. Go!") == [("<whisper>Come here.", "whisper"), ("<whisper>Be quiet.</whisper> Good.", "whisper"), ("Go!", None)]
    long_ = script.parts("<sad>" + "He never came back home. " * 60)
    assert len(long_) > 2 and all(p.startswith("<sad>") and p.count("<sad>") == 1 and len(p) <= 500 for p in long_)
    assert script.parts("One.\n\nTwo.") == ["One.", "Two."] and script.parts("<happy> ... \n\n") == []


def test_formatting_goes_and_tags_stay():
    assert script.clean("**Come**&nbsp;here [LAUGH] <b>now</b> <whisper>please</whisper>") == "Come here [LAUGH] now <whisper>please </whisper>"


def test_what_is_found():
    words = LINE.split()
    assert kinds(LINE, LINE) == []
    assert kinds(LINE, " ".join(words[:4] + words[10:])) == ["skip"]
    assert kinds(LINE, " ".join(words[:-5])) == ["cut"]
    assert kinds(LINE, LINE + " answered her answered her answered her answered her") == ["loop"]
    assert kinds(LINE.replace("Meera", "Raghunathpuram"), LINE) == ["misread"]
    assert kinds("The &nbsp;door.", "The NBSP door.") == ["markup"]
    assert kinds(LINE, LINE.replace("night.", "nights")) == []  # one letter is as likely the transcriber's mistake
    assert [i["kind"] for i in check.check(LINE, Take(np.zeros(16000), 16000, []))] == ["silent"]


def test_silence_and_a_changed_voice():
    t = take(LINE)
    half = len(t.samples) // 2
    assert [i["kind"] for i in check.check(LINE, Take(np.concatenate([t.samples[:half], np.zeros(32000), t.samples[half:]]), 16000, t.words))] == ["gap"]
    normal = check.usual([take(LINE)] * 3)
    assert kinds(LINE, LINE, usual=normal) == [] and [i["kind"] for i in check.check(LINE, take(LINE, hz=200), normal)] == ["jump"]
    assert check.check("<happy>" + LINE, take(LINE, hz=200), normal) == []  # a tag asks for another voice
    assert check.usual([take(LINE)] * 2) is None


def test_joining_keeps_the_word_times():
    a, b = take("one two"), take("three four")
    a.samples = np.concatenate([np.zeros(8000), a.samples])
    a.words = [w | dict(start=w["start"] + 0.5, end=w["end"] + 0.5) for w in a.words]
    j = repair.join([a, b])
    assert j.words[0]["start"] == pytest.approx(0, abs=0.03) and j.words[2]["start"] == pytest.approx(0.6 + repair.PAUSE_S, abs=0.03)


class Voice:
    """Says what the test tells it to. says: {(part, try): words}, otherwise the script."""
    base = None

    def __init__(self, says):
        self.says, self.asked = says, []

    async def speak(self, text, n, attempt):
        self.asked.append((n, attempt, text))
        return take(self.says.get((n, attempt), script.strip_tags(text)))


def go(voice, text=LINE, **kw):
    return asyncio.run(repair.narrate(voice, text, **kw))


def test_only_the_bad_part_is_read_again():
    v = Voice({(1, 0): "Meera walked"})
    r = go(v, LINE + "\n\n" + LINE)
    assert [a[:2] for a in v.asked] == [(0, 0), (1, 0), (1, 1)] and r.parts[1].before and not r.parts[1].after and not r.parts[0].steps


def test_after_a_failed_retake_every_sentence_goes_alone():
    r = go(Voice({(0, 0): "Meera walked", (0, 1): "Meera walked"}))
    assert [s["what"] for s in r.parts[0].steps] == [repair.AGAIN, repair.SINGLE] and r.parts[0].steps[1]["requests"] == 3 and not r.parts[0].after


def test_a_repair_never_makes_it_worse():
    class Broken(Voice):
        async def speak(self, text, n, attempt):
            return take(LINE.replace("Meera", "Raghunathpuram")) if attempt == 0 else Take(np.zeros(16000), 16000, [])
    r = go(Broken({}))
    assert r.parts[0].best is r.parts[0].first and [i["kind"] for i in r.parts[0].after] == ["misread"]


def test_a_wrong_name_needs_the_author():
    name, bad = LINE.replace("Meera", "Raghunathpuram"), LINE.replace("Meera", "Ramanpur")
    r = go(Voice({(0, i): bad for i in range(4)}), name)
    assert len(r.parts[0].steps) == 1 and r.parts[0].after  # one retake, and then it stops spending
    r = go(Voice({(0, 0): bad}), name, say_as={"Raghunathpuram": "Raghu nath puram"})
    assert r.parts[0].steps[0]["what"] == repair.SPELL and not r.parts[0].after


@pytest.fixture
def api():
    with TestClient(main.app) as c:
        yield c


@espeak
@pytest.mark.parametrize("n", [0, 1])
def test_the_demo_story(api, n):
    s = api.get("/api/narrate/stories").json()["stories"][n]
    d = api.post("/api/narrate", json=dict(text=s["text"], lang=s["lang"])).json()
    assert d["mode"] == "mock" and d["planted"]["caught"] == d["planted"]["planted"] >= 6 and d["planted"]["false"] == 0
    assert {"fade", "markup"} <= {i["kind"] for p in d["parts"] for i in p["before"]}
    left = [i for p in d["parts"] for i in p["after"]]
    assert [i["kind"] for i in left] == ["misread"]
    for name in ("before", "after", "0-before"):
        assert api.get(f"/api/narrate/{d['id']}/{name}.wav").content[:4] == b"RIFF"
    quiet = api.post("/api/narrate", json=dict(text=s["text"].replace("&nbsp;", ""), lang=s["lang"], plant=False)).json()
    assert quiet["wrong_before"] == 0 and quiet["planted"] is None


def test_bad_requests(api):
    assert api.post("/api/narrate", json=dict(text="Hello.", lang="klingon")).status_code == 422
    assert api.post("/api/narrate", json=dict(text="...", lang="hindi")).status_code == 422
    assert api.get("/api/narrate/nothing/before.wav").status_code == 404
