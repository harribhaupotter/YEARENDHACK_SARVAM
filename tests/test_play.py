"""The story game: 16 scenes, played in seven ways, in 11 languages."""
import pytest
from fastapi.testclient import TestClient

import config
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
    return [(lang, level, i) for lang in levels.LINES for level in play.CHOICES for i in range(len(play.CHOICES[level]))]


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
        if play.KIND[level] == "ways" or i == 0:  # a wrong feeling is for the player to hear, not for the judge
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
    assert x["code"] == "od-IN" and [s["id"] for s in x["scenes"]] == list(play.ORDER) and len(x["scenes"]) == 16 and all(len(s["choices"]) == 3 for s in x["scenes"] if s["kind"] in ("ways", "feel"))
    assert [s["way"] for s in x["scenes"][8]["choices"][0]["steps"]] == ["normal", "cough", "normal"]


def test_sayings_and_the_old_story_are_gone(api):
    assert api.get("/story").status_code == 404 and api.get("/api/story").status_code == 404


def test_the_story_is_whole_in_every_language():
    want = levels.STORY["english"]
    assert set(levels.STORY) == set(levels.LINES) and list(want["beats"]) == [x["id"] for x in levels.LEVELS] and set(want["uses"]) | set(ending.SOUNDS) == set(ending.USES)
    for lang, x in levels.STORY.items():
        assert x["intro"] and len(x["ending"]) == 3 and all(x["ending"]), lang
        for k in ("beats", "uses", "report"):
            assert x[k].keys() == want[k].keys() and all(x[k].values()), (lang, k)


def test_the_new_story_has_the_same_shape_in_every_language():
    want = levels.TALE["english"]
    assert set(want["scenes"]) == set(play.KIND) and len(want["acts"]) == len(play.ACTS)
    for lang, x in levels.TALE.items():
        assert len(x["acts"]) == 4 and x["cast"].keys() == want["cast"].keys() and x["ui"].keys() == want["ui"].keys() and x["intro"], lang
        for level, scene in want["scenes"].items():
            mine = x["scenes"][level]
            assert mine.keys() == scene.keys() and all(mine.values()), (lang, level)
            for part in ("talk", "wrong", "after"):
                assert [s.split(":")[0] for s in mine.get(part, [])] == [s.split(":")[0] for s in scene.get(part, [])], (lang, level, part)
                assert all(play.spoken(s)[0] in {*play.VOICES, "mithu"} and play.spoken(s)[1] in {None, "whisper", "shout", *play.FEELINGS} for s in mine.get(part, []))
    for level, kind in play.KIND.items():  # every wrong try has an answer in the story
        n = len(want["scenes"][level].get("wrong", []))
        assert n == dict(ways=2, feel=2, words=len(want["scenes"][level].get("others", [])), order=1).get(kind, 0), level


def test_every_voice_of_the_story_exists_and_every_line_is_short_enough():
    for lang in levels.TALE:
        for level in play.ORDER:
            for part in ("talk", "wrong", "after"):
                for n in range(len(levels.TALE[lang]["scenes"][level].get(part, []))):
                    text, model, voice, _ = play.say(lang, level, part, n, "mithu")
                    assert len(text) <= 500 and (model == config.MODEL or "<" not in text)
                    assert model != config.MODEL or voice in {"mithu", *cases.voices()}, voice


def test_the_player_can_direct_the_last_scene_and_only_that(api, monkeypatch):
    sent = []

    async def turn(*a):
        sent.append(a)
        return dict(outcome="success")
    monkeypatch.setattr(engine.studio, "turn", turn)
    body = dict(lang="english", level="sunrise", choice=0, ways="laugh happy whisper normal", voice="neha_en_latenight")
    assert api.post("/api/chupke/play", json=body).status_code == 200
    assert sent[0][2] == "[LAUGH] <happy>Wake up, everyone! <whisper>Every family has its land again. </whisper>Tonight nobody will go to sleep hungry." and sent[0][4] == "neha_en_latenight"
    for bad in (dict(ways="happy"), dict(ways="lust happy happy"), dict(ways="laugh cry happy happy happy"), dict(level="gate"), dict(ways="")):
        assert api.post("/api/chupke/play", json=body | bad).status_code == 422, bad
    assert api.post("/api/chupke/play", json=body | dict(voice="somebody")).status_code == 200 and sent[1][4] in engine.CAST["sarvam"]["english"]


def test_a_sound_is_welcome_where_the_player_directs():
    level, script = levels.BY_ID["sunrise"], "[LAUGH] Wake up, everyone! Every family has its land again. Tonight nobody will go to sleep hungry."
    ms = [dict(t=round(i * 0.05, 2), state="silence" if i < 16 else "normal", level=0.5) for i in range(120)]
    r = levels.judge(level, script, None, ms, 6, levels.plain(script), None, 1, [dict(kind="laugh", start=0.1, end=0.7, p=dict(laugh=1, cry=0, sigh=0, cough=0))])
    assert r["outcome"] == "success"


def test_only_lines_of_the_story_are_spoken(api, monkeypatch, tmp_path):
    asked, wav = [], tmp_path / "x.wav"
    wav.write_bytes(b"RIFF")

    async def speech(con, *a):
        asked.append(a)
        return wav
    monkeypatch.setattr(engine.studio.cast, "speech", speech)
    assert api.get("/api/chupke/say/hindi/banyan/talk/1").status_code == 200 and asked[0][0].startswith("<sad>") and asked[0][1:4] == ("hi-IN", config.MODEL, "roopa_hi_companion")
    assert api.get("/api/chupke/say/tamil/banyan/talk/3?mithu=gokul_ta_narration").status_code == 200 and asked[1][3] == "gokul_ta_narration"
    assert api.get("/api/chupke/say/tamil/banyan/talk/0?mithu=nobody").status_code == 200 and asked[2][2:4] == ("bulbul:v3", "ishita")
    for bad in ("klingon/banyan/talk/0", "hindi/moon/talk/0", "hindi/banyan/talk/99", "hindi/banyan/talk/-1", "hindi/banyan/line/0"):
        assert api.get(f"/api/chupke/say/{bad}").status_code in (404, 422), bad


def test_the_story_never_asks_the_judges_what_its_own_lines_mean():
    import asyncio
    from chupke import brain
    b = brain.Brain(None)  # any request would fail
    for lang in levels.LINES:
        for level in play.ORDER:
            assert asyncio.run(b.means(None, levels.BY_ID[level], levels.line(lang, level).replace("{code}", "4 7 1 5"), "4715"))


def test_what_the_player_heard_is_kept_and_counts(api):
    con = engine.db()
    for tid, level, code, text in (("f1", "banyan", None, "<happy>Do not cry."), ("f2", "kitchen", None, "<sad>Kaka."), ("f3", "code", "4715", "<whisper>4 7 1 5.")):
        t = clip(level, [("whisper", "whisper") if code else ("normal", "normal")], facts=[True])
        store.insert(con, "chupke_turns", dict(id=tid, mode="sarvam", source="game", model="m", level=level, code=code, lang="hindi", voice="v", attempt=1, payload_json=store.dumps(t["payload"] | dict(text=text)), result_json=store.dumps(t["result"])))
    con.close()
    post = lambda **b: api.post("/api/chupke/felt", json=b).status_code
    assert post(turn="f1", kind="feel", heard="happy") == post(turn="f2", kind="feel", heard="none") == post(turn="f3", kind="dial", heard="4716") == 200
    assert post(turn="f1", kind="dial", heard="4715") == post(turn="f1", kind="feel", heard="4715") == post(turn="nobody", kind="feel", heard="sad") == post(turn="f1", kind="feel", heard="bored") == 422
    assert post(turn="f1", kind="feel", heard="sad") == 200  # a second answer changes nothing
    r = api.post("/api/chupke/ending", json=dict(turns=["f1", "f2", "f3"])).json()
    u = {x["use"]: x["now"] for x in r["uses"]}
    assert (u["feeling"]["k"], u["feeling"]["n"]) == (1, 2) and u.get("plain", dict(n=0))["n"] == 0
    assert r["turns"][1]["slips"] == [dict(asked="sad", heard="none")] and r["turns"][2]["slips"] == [dict(asked="4715", heard="4716")]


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
