"""The one-tap game: three ways to say each line, in 11 languages."""
import pytest
from fastapi.testclient import TestClient

from app import main
from chupke import engine, levels, play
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
