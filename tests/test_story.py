"""Faryaad: the sayings file, the choices, one spoken turn, and the shared report."""
import pytest
from fastapi.testclient import TestClient

from app import main
from chupke.engine import studio
from lab import engine as lab
from lab import tests as lab_tests
from db import store
from runner import cases, suites
from runner.clients import Synth, to_wav
from story import engine, sayings, scenes

import config
import numpy as np


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr("app.story.need", lambda mode: None)
    with TestClient(main.app) as c:
        yield c


def speak_as(monkeypatch, heard, status=200):
    sent = []

    async def speak(con, mode, payload, parts, take, slip=0):
        sent.append(payload)
        return Synth(status=status, audio=to_wav(np.sin(np.arange(22050) / 20) * 0.3) if status == 200 else None, request_id="r1", error=None if status == 200 else "{}")

    async def transcribe(con, mode, wav, seconds, lang, spoken, marks=None):
        if isinstance(heard, Exception):
            raise heard
        return heard, None
    monkeypatch.setattr(studio, "speak", speak)
    monkeypatch.setattr(studio, "transcribe", transcribe)
    return sent


def test_every_language_has_every_saying():
    data = sayings.load()
    assert set(data["languages"]) == set(suites.CODES) - {"hinglish"}
    assert len(sayings.index()) == 11 * 6, "two sayings share the same text"
    for lang, x in data["languages"].items():
        assert x["voice"] in cases.voices()
        for s in x["sayings"].values():
            assert s["literal"] and len(s["text"]) < config.CHAR_LIMIT - 10 and "<" not in s["text"]


def test_scenes_offer_one_fitting_saying_and_use_each_meaning_once():
    assert sorted(s["meaning"] for s in scenes.SCENES) == sorted(sayings.load()["meanings"])
    for s in scenes.SCENES:
        assert len({s["meaning"], *s["others"]}) == 3 and set(s["others"]) < set(sayings.load()["meanings"]) and set(s["moods"]) < set(scenes.MOODS)


def test_letters_ignore_spacing_and_marks_but_not_lost_words():
    line = "नाच न जाने, आँगन टेढ़ा।"
    assert sayings.letters("<sad>" + line, "नाच न जाने आंगन टेढ़ा") == 0
    assert sayings.status(sayings.letters(line, "नाच")) == "lost"
    assert sayings.status(None) is None


def test_a_turn_is_spoken_checked_and_saved(api, monkeypatch):
    text = sayings.load()["languages"]["marathi"]["sayings"]["excuse"]["text"]
    sent = speak_as(monkeypatch, text)
    r = api.post("/api/story/say", json=dict(lang="marathi", scene="ledger", meaning="excuse", mood="angry")).json()
    assert r["fits"] and r["status"] == "kept" and sent[0]["text"] == "<angry>" + text and sent[0]["language_code"] == "mr-IN"
    assert api.get(f"/api/story/turn/{r['id']}/audio").status_code == 200
    assert api.post(f"/api/story/turn/{r['id']}/ear", json=dict(words="right", feeling="wrong")).json()["ok"]
    rep = api.get("/api/story/report").json()
    row = next(x for x in rep["rows"] if x["lang"] == "marathi")
    assert (row["cells"]["excuse"]["k"], row["cells"]["excuse"]["n"]) == (0, 1) and rep["agree"]["k"] == 1
    assert rep["clips"][0]["feeling"] == "wrong" and text in api.get("/api/story/report.md").text


def test_a_wrong_choice_is_still_a_test_and_a_failed_transcript_is_not_a_failure(api, monkeypatch):
    speak_as(monkeypatch, RuntimeError("Saaras answered HTTP 500"))
    r = api.post("/api/story/say", json=dict(lang="tamil", scene="field", meaning="reap", mood="plain")).json()
    assert not r["fits"] and r["status"] is None and "not checked" in r["note"]
    rep = engine.report()
    assert rep["total"] == 1 and rep["sayings"]["n"] == 0


def test_bad_choices_and_voice_errors(api, monkeypatch):
    speak_as(monkeypatch, "", status=429)
    ok = dict(lang="hindi", scene="field", meaning="might", mood="plain")
    for bad in (dict(lang="hinglish"), dict(scene="moon"), dict(meaning="guilty"), dict(mood="shout")):
        assert api.post("/api/story/say", json=ok | bad).status_code == 422
    assert api.post("/api/story/say", json=ok).status_code == 502
    assert api.get("/api/story/turn/none/audio").status_code == 404


def test_the_harness_feeds_the_same_report(monkeypatch):
    body = sayings.lab_input() | dict(params={}, limits={})
    jobs = lab_tests.plan("sayings", body, dict(takes=1, at_once=1, transport="stream"))[0]["jobs"]
    assert len(jobs) == 66 and sum(j["group"].endswith("everyday") for j in jobs) == 11 and {j["lang"] for j in jobs} == set(sayings.load()["languages"])
    assert all(j["speaker"] == sayings.voice(j["lang"]) for j in jobs)
    con = lab.connect()
    store.insert(con, "lab_runs", dict(id="r", test="sayings", created_at="1", model=config.MODEL, status="done", body_json="{}"))
    clips = []
    for n, j in enumerate(jobs):
        lost = j["group"] == "Tamil, sayings"
        c = dict(n=n, group=j["group"], text=j["text"], status=200, silent=False, clipped=0, heard="x" if lost else j["text"], heard_words=3, ref_words=3, duration_s=2, request_id="q", total_ms=5)
        c["broken"], c["check"] = lab_tests.judge("sayings", j, c, dict(letters=20, fail=5))
        clips.append(c)
        store.insert(con, "lab_clips", dict(run_id="r", clip_json=store.dumps(c)))
    s = lab_tests.summarise("sayings", dict(letters=20, fail=5), {}, clips)
    assert s["verdict"] == "broke" and s["headline"] == "5 of 55 sayings broke, against 0 of 11 everyday sentences. Worst: Tamil, sayings."
    rep = engine.report()
    assert rep["sayings"]["k"] == 5 and rep["plain"]["k"] == 0 and rep["total"] == 66
