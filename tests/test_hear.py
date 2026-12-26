"""The listening scenes: honest questions, hidden answers, and sums that add up."""
import random

import pytest
from fastapi.testclient import TestClient

from app import main
from chupke import engine, levels
from db import store
from hear import bank, trials

ME, YOU = "a" * 24, "b" * 24


@pytest.fixture
def api():
    with TestClient(main.app) as c:
        yield c


def put(cid, kind="sound", arm="laugh", truth="laugh", control=0, machine="laugh", lang="hindi", **kw):
    con = bank.db()
    store.insert(con, "hear_clips", dict(id=cid, kind=kind, lang=lang, voice="v", arm=arm, item="0", model="m", control=control, truth=truth, machine=machine, said="secret words", detail_json='{"spans": [[0,1],[1,2],[2,3],[3,4]]}',
                 audio_path="hear/x.wav", audio_b=None, duration_s=1) | kw)
    con.close()


def say(api, clip, answer, player=ME):
    return api.post("/api/hear/answer", json=dict(clip=clip, player=player, answer=answer, native=True, ms=900, replays=0, origin="listen"))


def test_the_words_of_the_scenes_are_whole_in_every_language():
    want = trials.WORDS["english"]
    assert set(trials.WORDS) == set(levels.LINES)
    for lang, x in trials.WORDS.items():
        assert x.keys() == want.keys() and x["feelings"].keys() == want["feelings"].keys() and all(isinstance(v, (str, dict)) and v for v in x.values()), lang
    assert set(want["feelings"]) == set(trials.OPTIONS["emotion"])


def test_the_plan_is_fixed_and_fair():
    plan = bank.plan()
    assert plan == bank.plan() and len({bank.key(c) for c in plan}) == len(plan)
    for lang in levels.LINES:
        mine = [c for c in plan if c["lang"] == lang]
        assert {c["kind"] for c in mine} == set(trials.KINDS)
        for kind in ("code", "fade", "sound", "join"):
            assert any(c["control"] for c in mine if c["kind"] == kind), (lang, kind)
        assert len({c["code"] for c in mine if c["kind"] == "code"}) > 5
        assert all(len(c["parts"]) == 4 for c in mine if c["kind"] == "fade") and len({c["parts"][-1] for c in mine if c["kind"] == "fade"}) > 1  # the last place is not always the same sentence
        assert all(len(c["parts"]) >= 2 for c in mine if c["kind"] == "join")
    for lines in bank.PLAIN.values():
        assert len(set(lines)) == 7
    assert set(bank.SECOND) == set(bank.DEEP)


def test_the_page_is_not_told_the_answer_until_it_has_answered(api):
    put("c1")
    clip = api.get(f"/api/hear/next?lang=hindi&player={ME}").json()["clip"]
    assert set(clip) == {"id", "kind", "options", "spans", "sides", "place"} and clip["spans"] is None and "secret" not in str(clip)
    assert say(api, "c1", "cry").json() == dict(said="secret words")  # not whether it was right
    assert api.get(f"/api/hear/next?lang=hindi&player={ME}").json()["clip"] is None  # nobody gets a clip twice
    assert say(api, "c1", "cry").status_code == 409
    assert api.get(f"/api/hear/next?lang=hindi&player={YOU}").json()["clip"]["id"] == "c1"  # but others do
    assert api.get(f"/api/hear/next?lang=tamil&player={YOU}").json()["clip"] is None


def test_answers_must_fit_the_question(api):
    put("s")
    put("k", kind="code", arm="whisper", truth="4715", machine="4715")
    for clip, answer in (("s", "4715"), ("s", "happy"), ("k", "471"), ("k", "laugh")):
        assert say(api, clip, answer).status_code == 422, (clip, answer)
    assert say(api, "gone", "laugh").status_code == 404 and say(api, "s", "laugh", player="me").status_code == 422
    assert say(api, "k", "4716").status_code == 200


def test_the_least_heard_clip_comes_first(api):
    put("old")
    put("new")
    say(api, "old", "laugh", YOU)
    assert {trials.pick("hindi", ME, rng=random.Random(i))["id"] for i in range(20)} == {"new"}


def test_controls_come_up_now_and_then():
    for i in range(3):
        put(f"t{i}")
        put(f"c{i}", control=1, arm="none", truth="none")
    got = [trials.pick("hindi", ME, rng=random.Random(i))["id"][0] for i in range(600)]
    assert 0.1 < got.count("c") / 600 < 0.24


def test_careless_listeners_and_controls_are_not_counted(api):
    for i in range(4):
        put(f"c{i}", control=1, arm="none", truth="none")
        say(api, f"c{i}", "none", ME)
        say(api, f"c{i}", "none" if i < 2 else "cry", YOU)  # half right: left out
    put("t")
    put("u", truth="cry", arm="cry", machine=None)
    say(api, "t", "laugh", ME)
    say(api, "u", "sigh", ME)
    say(api, "t", "cough", YOU)
    r = api.get("/api/hear/results").json()
    s = r["kinds"]["sound"]
    assert (r["people"], r["left_out"], s["answers"], s["right"]["k"], s["right"]["n"]) == (2, 1, 2, 1, 2)
    assert (s["machine"]["k"], s["machine"]["n"]) == (1, 1) and s["table"] == dict(cry=dict(sigh=1), laugh=dict(laugh=1))


def test_agreement_counts_pairs():
    rows = [dict(clip="a", answer=x) for x in ("1", "1", "2")] + [dict(clip="b", answer="1")]
    assert trials.agreement(rows) == dict(k=1, n=3)


def test_where_the_whisper_stopped():
    parts = lambda *h: [dict(heard=x) for x in h]
    assert bank.fade_answer(parts(*["whisper"] * 4)) == "never" and bank.fade_answer(parts("whisper", "whisper", "normal", "whisper")) == "3"
    assert bank.fade_answer(parts("whisper", "unclear", "normal", "whisper")) is None


def test_joined_clips_keep_their_pause():
    import numpy as np
    rate, tone = 1000, lambda s: 0.3 * np.sin(np.arange(int(1000 * s)) / 3)
    x = np.concatenate([tone(1), np.zeros(400), tone(1)])
    a, b = bank.pause_near(x, rate, 0.5)
    assert abs((b - a) - 0.4) < 0.03 and len(bank.join([tone(1), tone(1)], rate, [b - a])) == pytest.approx(len(x), abs=30)
    assert bank.pause_near(tone(2), rate, 0.5) is None and abs(len(bank.trim(np.concatenate([np.zeros(900), tone(1), np.zeros(700)]), rate)) - 1060) < 50
