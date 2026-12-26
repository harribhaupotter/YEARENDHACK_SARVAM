"""The one-tap game: three ways to say each line, in 11 languages."""
import pytest
from fastapi.testclient import TestClient

from app import main
from chupke import ending, engine, levels, play, sweep
from db import store
from evaluator import text as T
from runner import cases, suites


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr("app.chupke.need", lambda mode: None)
    with TestClient(main.app) as c:
        yield c


def every():
    return [(lang, level, i) for lang in levels.LINES for level in play.CHOICES for i in range(3)]


def test_every_language_has_every_word_of_the_game():
    assert set(levels.LINES) == set(suites.CODES) - {"hinglish"} and set(play.CHOICES) == set(levels.BY_ID)
    want = levels.LINES["hindi"]
    for lang, x in levels.LINES.items():
        assert x["ui"].keys() == want["ui"].keys() and x["ways"].keys() == want["ways"].keys() and x["scenes"].keys() == want["scenes"].keys(), lang
        assert all(x["ui"].values()) and len(set(x["ways"].values())) == len(x["ways"]), lang
        assert set(engine.CAST["sarvam"][lang]) <= set(cases.voices()) and engine.NORMAL[lang]


def test_every_choice_can_be_sent_and_only_the_first_fits():
    for lang, level, i in every():
        code = "4715" if level == "code" else None
        script, pace = play.script(lang, level, i, code)
        L, parts = levels.BY_ID[level], levels.read(script)[0]
        assert levels.preflight(L, script, code) == ([], []), (lang, level)
        wrong = any(p["state"] != n for p, n in zip(parts, levels.needs(L, parts))) or any(w for _, _, w in levels.direct_sounds(L, parts, levels.sounds(script))[0])
        assert (wrong or pace < 1) == (i > 0), (lang, level, i)


def test_hindi_and_english_say_what_chupke_always_said():
    for x in levels.LEVELS:
        for lang in engine.TESTED:
            assert levels.LINES[lang]["scenes"][x["id"]]["line"] == x["starters"][lang]


def test_codes_are_read_in_every_language():
    for spoken in ("நான்கு ஏழு ஒன்று ஐந்து", "ଚାରି ସାତ ଏକ ପାଞ୍ଚ", "నాలుగు ఏడు ఒకటి ఐదు", "ચાર સાત એક પાંચ", "നാല് ഏഴ് ഒന്ന് അഞ്ച്", "ਚਾਰ ਸੱਤ ਇੱਕ ਪੰਜ", "চার সাত এক পাঁচ", "ನಾಲ್ಕು ಏಳು ಒಂದು ಐದು", "चार सात एक पाच"):
        assert levels.has(T.words(spoken), ["4715"]), spoken


def test_a_tap_sends_the_right_request(api, monkeypatch):
    sent = []

    async def turn(*a):
        sent.append(a)
        return dict(outcome="success")
    monkeypatch.setattr(engine.studio, "turn", turn)
    assert api.post("/api/chupke/play", json=dict(lang="tamil", level="time", choice=0, attempt=2)).json() == dict(outcome="success")
    mode, level, script, code, voice, lang, pace, attempt = sent[0]
    assert (mode, level, code, voice, lang, pace, attempt) == ("sarvam", "time", None, "gokul_ta_narration", "tamil", 1.2, 2) and script.startswith("<whisper>மீரா")
    ok = dict(lang="hindi", level="code", choice=0, code="1234")
    assert api.post("/api/chupke/play", json=ok).status_code == 200 and "1 2 3 4" in sent[1][2]
    for bad in (dict(lang="hinglish"), dict(level="moon"), dict(choice=3), dict(code=None), dict(code="12"), dict(level="sleeping")):
        assert api.post("/api/chupke/play", json=ok | bad).status_code == 422, bad


def test_the_page_gets_everything_in_one_request(api):
    x = api.get("/api/chupke/play").json()["languages"]["odia"]
    assert x["code"] == "od-IN" and len(x["scenes"]) == 8 and all(len(s["choices"]) == 3 for s in x["scenes"])
    assert [s["way"] for s in x["scenes"][5]["choices"][0]["steps"]] == ["normal", "cough", "normal"]


def test_sayings_and_the_old_story_are_gone(api):
    assert api.get("/story").status_code == 404 and api.get("/api/story").status_code == 404


def test_the_story_is_whole_in_every_language():
    want = levels.STORY["english"]
    assert set(levels.STORY) == set(levels.LINES) and list(want["beats"]) == [x["id"] for x in levels.LEVELS] and set(want["uses"]) | set(ending.SOUNDS) == set(ending.USES)
    for lang, x in levels.STORY.items():
        assert x["intro"] and len(x["ending"]) == 3 and all(x["ending"]), lang
        for k in ("beats", "uses", "report"):
            assert x[k].keys() == want[k].keys() and all(x[k].values()), (lang, k)


def clip(level, parts, sounds=(), facts=(), pace=1.0):
    return dict(level=level, payload=dict(pace=pace), result=dict(parts=[dict(asked=a, heard=h, ok=None if h == "unclear" else a == h) for a, h in parts],
                sounds=[dict(kind=k, status=s, heard=h) for k, s, h in sounds], facts=[dict(name="x", heard=f) for f in facts]))


def test_a_clip_counts_for_what_was_asked_not_for_what_the_scene_needed():
    assert ending.uses(clip("sleeping", [("shout", "shout")], facts=[True])) == dict(shout=True)
    assert ending.uses(clip("corridor", [("whisper", "whisper")] * 3 + [("whisper", "normal")], facts=[True])) == dict(long=False)
    assert ending.uses(clip("distraction", [("shout", "shout"), ("whisper", "unclear")], facts=[True])) == dict(shout=True, whisper=None, switch=None)
    assert ending.uses(clip("code", [("whisper", "whisper")], facts=[False])) == dict(whisper=False, numbers=False)
    assert ending.uses(clip("time", [("whisper", "whisper")], facts=[True], pace=1.2)) == dict(whisper=True, fast=True)
    t = clip("party", [("normal", "normal")] * 2, [("laugh", "other", "cry"), ("cough", "missing", None)], [True])
    assert ending.uses(t) == dict(laugh=False, cough=False) and ending.slips(t) == [dict(asked="laugh", heard="cry"), dict(asked="cough", heard=None)]


def test_the_report_adds_up(api):
    con = engine.db()
    before = {u["use"]: u["all"]["n"] for u in ending.build([])["uses"]}

    def save(tid, source, t):
        store.insert(con, "chupke_turns", dict(id=tid, mode="sarvam", source=source, model="m", level=t["level"], lang="hindi", voice="v", attempt=1, payload_json=store.dumps(t["payload"]), result_json=store.dumps(t["result"]), transcript="कुछ और"))
    save("good", "game", clip("sleeping", [("whisper", "whisper")], facts=[True]))
    save("bad", "game", clip("sleeping", [("whisper", "normal")], facts=[False]))
    save("unsure", "game", clip("sleeping", [("whisper", "unclear")], facts=[True]))
    save("older", "fixed", clip("sleeping", [("whisper", "whisper")], facts=[True]))
    save("taught", "calibration", clip("sleeping", [("whisper", "normal")], facts=[True]))
    con.close()
    r = api.post("/api/chupke/ending", json=dict(turns=["good", "bad", "unsure", "nobody"])).json()
    assert [t["ok"] for t in r["turns"]] == [True, False, None] and r["turns"][1]["heard"] == "कुछ और" and (r["voice"]["k"], r["voice"]["n"]) == (1, 2)
    w = next(u for u in r["uses"] if u["use"] == "whisper")
    assert (w["now"]["k"], w["now"]["n"]) == (1, 2) and w["all"]["n"] - before.get("whisper", 0) == 3 and w["early"]


def test_the_sweep_only_fills_gaps_and_uses_every_voice():
    todo = sweep.jobs(2)
    assert len(todo) == 11 * 8 * 2 and {v for lang, _, v in todo if lang == "telugu"} == set(engine.CAST["sarvam"]["telugu"])
    con = engine.db()
    store.insert(con, "chupke_turns", dict(id="s1", mode="sarvam", source="sweep", model="m", level="code", lang="odia", voice="v", attempt=1, payload_json="{}"))
    con.close()
    assert len(sweep.jobs(2)) == len(todo) - 1


def test_a_lost_word_only_counts_against_its_own_sentence():
    t = clip("distraction", [("shout", "shout"), ("whisper", "whisper")])
    t["payload"]["text"] = "<shout>Hey, who is over there! <whisper>Meera, the gate is clear."
    t["result"]["facts"] = [dict(name="gate", heard=False)]
    assert ending.uses(t) == dict(shout=True, whisper=False, switch=True)


def test_an_extra_digit_is_not_the_code():
    assert levels.has(T.words("4 7 1 5"), ["4715"]) and levels.has(T.words("4715"), ["4715"])
    assert not levels.has(T.words("4 7 1 5 6"), ["4715"]) and not levels.has(T.words("47156"), ["4715"])
