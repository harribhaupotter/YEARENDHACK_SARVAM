"""Chupke: the listener, the blame rules, the scores, the report and the API. No key, credits or internet needed."""
import base64
import io
import json
import time
import zipfile

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

import config
from chupke import act, brain, demo, engine, levels, listen, practice, report, sounds, studies
from runner.clients import to_wav
from db import store

LINE = "one little guard is sleeping near the old wooden door"


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "")
    monkeypatch.setattr(practice, "available", lambda: False)  # the same sound on every computer


@pytest.fixture(scope="module")
def voice():
    x = practice.hum(LINE)
    return x, listen.baseline([(x, practice.RATE)])


def moments(*blocks):
    """moments(("whisper", 2), ("silence", .3)) with 50 ms steps."""
    out = []
    for state, seconds in blocks:
        for _ in range(round(seconds / listen.STEP_S)):
            out.append(dict(t=round(len(out) * listen.STEP_S, 2), state=state, level=0.5))
    return out


def play(level, script, ms, said=None, code=None, attempt=1):
    return levels.judge(levels.BY_ID[level], script, code, ms, len(ms) * listen.STEP_S, levels.plain(script) if said is None else said, None, attempt)


def main_state(x, base):
    states = [m["state"] for m in listen.listen(x, practice.RATE, base) if m["state"] != "silence"]
    return max(set(states), key=states.count)


def test_normal_speech_and_breath_are_told_apart(voice):
    x, base = voice
    assert main_state(x, base) == "normal"
    assert main_state(practice.whispered(x), base) == "whisper"


@pytest.mark.parametrize("gain", [0.1, 0.4, 2.5])
def test_volume_does_not_change_the_verdict(voice, gain):
    x, base = voice
    assert main_state(x * gain, base) == "normal"
    assert main_state(practice.whispered(x) * gain, base) == "whisper"


def test_the_moment_a_whisper_breaks_is_found(voice):
    x, base = voice
    soft = practice.whispered(x)
    out = listen.listen(np.r_[soft, np.zeros(5000), x], practice.RATE, base)
    t, state = levels.breaks(out, "whisper")
    assert state == "normal" and abs(t - (len(soft) + 5000) / practice.RATE) < 0.5


def test_silence_is_not_a_whisper(voice):
    assert {m["state"] for m in listen.listen(np.zeros(practice.RATE), practice.RATE, voice[1])} == {"silence"}


def test_shipped_weights_match_the_code():
    mean, scale, coef, bias = listen.weights()
    assert coef.shape == (3, len(listen.FEATURES)) and len(mean) == len(scale) == len(listen.FEATURES)


def test_tags_are_read_and_unknown_ones_reported():
    parts, unknown = levels.read("<whisper>चुप रहो। वह सो रहा है। <shout>भागो! </shout>Bye. <scared>Oh. [GASP] [LAUGH]")
    assert [p["state"] for p in parts] == ["whisper", "whisper", "shout", "normal", "normal"]
    assert unknown == ["<scared>", "[GASP]"]


def test_success():
    r = play("sleeping", "<whisper>Meera, take the left door.", moments(("whisper", 2)))
    assert (r["outcome"], r["fault"], r["you"]["total"], r["voice"]["total"]) == ("success", None, 100, 100)


def test_no_tag_is_the_players_mistake():
    r = play("sleeping", "Meera, take the left door.", moments(("normal", 2)))
    assert (r["outcome"], r["fault"]) == ("caught", "you") and r["events"][0]["state"] == "awake"
    assert r["voice"]["rows"][0]["got"] == 60  # the voice did what it was told


def test_a_lost_whisper_is_the_voices_mistake():
    r = play("sleeping", "<whisper>Meera, take the left door.", moments(("whisper", 1), ("normal", 1)))
    assert (r["outcome"], r["fault"], r["kind"]) == ("retry", "voice", "style")
    assert r["events"][0]["state"] == "stirring" and abs(r["events"][0]["t"] - 1) < 0.1
    assert r["you"]["total"] == 100 and r["voice"]["total"] < 100


def test_a_blip_is_ignored_and_doubt_blames_nobody():
    script = "<whisper>Meera, take the left door."
    assert play("sleeping", script, moments(("whisper", 1), ("normal", 0.15), ("whisper", 1)))["outcome"] == "success"
    r = play("sleeping", script, moments(("unclear", 2)))
    assert (r["outcome"], r["fault"]) == ("retry", "nobody")


def test_the_guard_nearest_to_the_slip_wakes():
    script = "<whisper>Walk slowly. The guards sleep. The key is under the lamp. It is near the stairs."
    r = play("corridor", script, moments(("whisper", 8.6), ("normal", 1.4)))
    assert r["events"][0]["guard"] == 2


def test_distraction_needs_a_shout_first():
    script = "<shout>Hey, who is over there! <whisper>Meera, the gate is clear."
    good = moments(("shout", 1.5), ("silence", 0.4), ("whisper", 1.5))
    assert play("distraction", script, good)["outcome"] == "success"
    r = play("distraction", script.replace("<shout>", ""), moments(("normal", 1.5), ("silence", 0.4), ("whisper", 1.5)))
    assert (r["outcome"], r["fault"]) == ("caught", "you")


@pytest.mark.parametrize("said, outcome", [("Meera the code is 4 7 1 5", "success"), ("मीरा कोड है चार सात एक पाँच", "success"), ("Meera the code is 4716", "retry")])
def test_the_lock_gets_the_digits_that_were_heard(said, outcome):
    r = play("code", "<whisper>Meera, the code is 4 7 1 5.", moments(("whisper", 2.5)), said, "4715")
    assert r["outcome"] == outcome and r["digits"] == ("4715" if outcome == "success" else "4716")


def test_being_slow_is_the_players_mistake():
    r = play("time", "<whisper>Meera, hide behind the pillar.", moments(("whisper", 5)))
    assert (r["outcome"], r["kind"]) == ("caught", "slow")


def test_missing_facts_cost_nothing():
    tips, _ = levels.preflight(levels.BY_ID["corridor"], "<whisper>चाबी वहाँ है।", None)
    assert "lamp, stairs" in tips[0] and "4 sentences" in tips[1]
    for x in levels.LEVELS:
        for line in x["starters"].values():
            assert levels.preflight(x, line.replace("{code}", "4 7 1 5"), "4715")[0] == []
    for f in engine.FIXED:
        for lang in engine.NORMAL:
            assert levels.preflight(levels.BY_ID[f["level"]], f[lang], f.get("code"))[0] == []


def test_a_misheard_word_does_not_shrink_its_sentence():
    parts = levels.read("<whisper>मीरा, कोड है 4 7 1 5।")[0]
    heard = [dict(text="मेरा", start=0.1, end=0.5), dict(text="है", start=1.1, end=1.5), dict(text="4715.", start=1.6, end=3)]
    assert levels.spans(parts, heard, moments(("whisper", 3))) == [(0, 2.95)]


def test_survival_counts_unbroken_clips_for_as_long_as_they_lasted():
    rows = [(2.0, True), (3.0, False), (5.0, True), (6.0, False)]
    assert report.survival(rows, 1) == 1
    assert report.survival(rows, 2) == pytest.approx(0.75)
    assert report.survival(rows, 5) == pytest.approx(0.375)
    assert report.survival(rows, 8) is None
    low, high = report.wilson(4, 6)
    assert low == pytest.approx(0.30, abs=0.01) and high == pytest.approx(0.90, abs=0.01)


def client():
    from app.main import app
    return TestClient(app)


def body(**kw):
    return dict(mode="practice", level="sleeping", script="<whisper>Meera, take the left door.", voice="rishi_en", lang="english") | kw


def test_a_slip_is_saved_retested_and_reported(monkeypatch):
    monkeypatch.setattr(practice, "plan", lambda parts, seed, slip: [(p["text"], "normal") for p in parts])
    with client() as c:
        r = c.post("/api/chupke/turn", json=body()).json()
        assert (r["outcome"], r["fault"], r["retesting"]) == ("retry", "voice", 5)
        assert c.get(f"/api/chupke/turn/{r['id']}/audio").content[:4] == b"RIFF"
        end = time.time() + 40
        while len(c.get(f"/api/chupke/turn/{r['id']}/retests").json()["rows"]) < 5 and time.time() < end:
            time.sleep(0.2)
        bug = c.get("/api/chupke/report?mode=practice").json()["bugs"][0]
        assert (bug["repeats"], bug["retests"]) == (5, 5)
        assert c.get("/api/chupke/report?mode=sarvam").json()["bugs"] == []  # practice never leaks into Sarvam's report
        assert "not Sarvam" in c.get("/api/chupke/report.md?mode=practice").text
        q = c.get("/api/chupke/ear?mode=practice").json()
        assert set(q) == {"turn", "part", "done"}  # the answer is not given away
        assert c.get(f"/api/chupke/turn/{q['turn']}/part/{q['part']}").content[:4] == b"RIFF"
        assert c.post("/api/chupke/ear", json=dict(turn=q["turn"], part=q["part"], heard="normal")).json() == {"ok": True}
        assert c.get("/api/chupke/report?mode=practice").json()["ears"]["k"] == 1


def test_wishes_are_kept_and_sarvam_needs_a_key():
    with client() as c:
        r = c.post("/api/chupke/turn", json=body(script="<scared>Meera, take the left door.")).json()
        assert r["outcome"] == "edit" and "<scared>" in r["tips"][0]
        assert c.get("/api/chupke/report?mode=practice").json()["wishes"] == [{"tag": "<scared>", "n": 1}]
        assert c.post("/api/chupke/turn", json=body(mode="sarvam", voice="neha_en_latenight")).status_code == 409
        assert c.post("/api/chupke/turn", json=body(voice="someone")).status_code == 422
        assert c.get("/chupke").status_code == c.get("/chupke/findings").status_code == 200
    assert store.connect().execute("SELECT COUNT(*) FROM credit_ledger").fetchone()[0] == 0


def test_without_a_shout_request_the_question_is_whisper_or_full_voice():
    from chupke import levels
    m = lambda t, p, state: dict(t=t, state=state, p=p, level=0.5)
    moments = [m(0.1, [0.1, 0.45, 0.45], "unclear"), m(0.2, [0.02, 0.03, 0.95], "shout"), m(0.3, [0.5, 0.4, 0.1], "unclear"), m(0.4, [0.9, 0.1, 0.0], "whisper")]
    seen = lambda asked: [x["state"] for x in levels.as_heard([dict(asked=asked, end=1)], moments)]
    assert seen("whisper") == seen("normal") == ["normal", "normal", "unclear", "whisper"]
    assert seen("shout") == ["unclear", "shout", "unclear", "whisper"]
    assert moments[1]["state"] == "shout"  # the saved evidence is not changed


def test_pages_are_checked_for_updates():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        for path in ("/chupke", "/chupke/findings", "/static/chupke/game.js"):
            assert c.get(path).headers["cache-control"] == "no-cache"


# ---- laughs, cries, sighs and coughs ---------------------------------------------------------

SAY = "Brother, look at the moon. [COUGH] What a beautiful night it is."
TALK = [("normal", 2), ("unclear", 0.6), ("normal", 2)]


def hear(level, script, found, ms=TALK, words=None):
    parts = levels.read(script)[0]
    words = words or [dict(text=parts[0]["text"], start=0, end=2), dict(text=parts[1]["text"], start=2.6, end=4.6)]
    m = moments(*ms)
    return levels.judge(levels.BY_ID[level], script, None, m, len(m) * listen.STEP_S, levels.plain(script), words, 1, found)


def noise(kind, start=2.05, end=2.55, sure=True):
    return dict(start=start, end=end, kind=kind if sure else "unclear", p={k: 0.91 if k == kind and sure else 0.03 if sure else 0.25 for k in ("laugh", "cry", "sigh", "cough")})


def test_the_cough_signal_works_when_it_comes_after_the_moon():
    r = hear("signal", SAY, [noise("cough")])
    assert r["outcome"] == "success" and r["you"]["total"] == r["voice"]["total"] == 100
    assert [e["cue"] for e in r["events"]] == ["look", "go"]


@pytest.mark.parametrize("script,says", [
    ("Brother, look at the moon. What a beautiful night it is.", "never coughed"),
    ("[COUGH] Brother, look at the moon. What a beautiful night it is.", "before he looked"),
    ("Brother, look at the moon. What a beautiful night it is. [COUGH]", "nothing left to say"),
])
def test_a_missing_or_misplaced_cough_is_the_players_mistake(script, says):
    r = hear("signal", script, [])
    assert r["outcome"] == "caught" and r["fault"] == "you" and says in r["detail"]


@pytest.mark.parametrize("found,outcome,fault,status", [
    ([], "retry", "voice", "missing"),
    ([noise("laugh")], "retry", "voice", "other"),
    ([noise("cough", 4.7, 5.1)], "retry", "voice", "moved"),
    ([noise("cough", sure=False)], "retry", "nobody", "unclear"),
    (None, "retry", "nobody", "unclear"),
])
def test_the_voice_answers_for_the_cough_it_made(found, outcome, fault, status):
    r = hear("signal", SAY, found)
    assert (r["outcome"], r["fault"], r["sounds"][0]["status"]) == (outcome, fault, status)
    assert r["you"]["total"] == 100


def test_a_weak_guess_never_blames_the_voice():
    weak = dict(start=2.05, end=2.55, kind="sigh", p=dict(laugh=0.05, cry=0.1, sigh=0.79, cough=0.06))  # a real cough once scored this
    assert hear("signal", SAY, [weak])["fault"] == "nobody"


def test_the_ghost_may_speak_as_it_likes_but_a_whisper_tag_still_counts():
    words = [dict(text="Leave this place.", start=1, end=2), dict(text="This house is mine.", start=2.6, end=4)]
    found = [noise("cry", 0.1, 0.9), noise("sigh", 2.1, 2.5)]
    ms = lambda s: [("unclear", 0.9), ("silence", 0.1), (s, 1), ("unclear", 0.6), (s, 1.4)]
    assert hear("ghost", "[CRY] Leave this place. [SIGH] This house is mine.", found, ms("whisper"), words)["voice"]["total"] == 100
    r = hear("ghost", "[CRY] <whisper>Leave this place. [SIGH] This house is mine.", found, ms("normal"), words)
    assert r["fault"] == "voice" and r["kind"] == "style"


def test_sounds_can_be_checked_by_ear():
    from app.main import app
    from chupke.engine import db
    with TestClient(app) as c:
        tid = next(t["id"] for i in range(20) if (t := c.post("/api/chupke/turn", json=dict(mode="practice", level="party", script=engine.FIXED[6]["english"], voice="rishi_en", lang="english")).json())["sounds"][0]["start"] is not None)
        assert c.get(f"/api/chupke/turn/{tid}/part/-1").status_code == 200
        assert c.post("/api/chupke/ear", json=dict(turn=tid, part=-1, heard="whisper")).status_code == 422
        assert c.post("/api/chupke/ear", json=dict(turn=tid, part=-1, heard="laugh")).status_code == 200
        assert report.build("practice")["sound_ears"]["k"] >= 1


def test_a_cough_beside_a_sleeping_guard_gives_you_away():
    r = play("sleeping", "<whisper>[COUGH] Meera, take the left door.", moments(("whisper", 2)))
    assert r["fault"] == "you" and "give you away" in r["detail"]


def test_the_ghost_needs_a_cry_a_whisper_and_a_sigh():
    script = "[CRY] <whisper>Leave this place. [SIGH] This house is mine."
    words = [dict(text="Leave this place.", start=1, end=2), dict(text="This house is mine.", start=2.6, end=4)]
    ms = [("unclear", 0.9), ("silence", 0.1), ("whisper", 1), ("unclear", 0.6), ("whisper", 1.4)]
    r = hear("ghost", script, [noise("cry", 0.1, 0.9), noise("sigh", 2.1, 2.5)], ms, words)
    assert r["outcome"] == "success" and [e["cue"] for e in r["events"]] == ["shiver", "shiver"]
    long_sigh = noise("sigh", 0.1, 0.9)
    r = hear("ghost", script, [long_sigh, noise("sigh", 2.1, 2.5)], ms, words)  # mournful enough for the game, but reported strictly
    assert r["outcome"] == "success" and r["sounds"][0]["status"] == "other" and r["sounds"][0]["game"] == "ok"
    assert hear("ghost", script.replace("[CRY] ", ""), [noise("sigh", 2.1, 2.5)], ms, words)["detail"].startswith("There was no cry")


def test_a_sound_is_the_part_of_the_clip_that_is_not_a_word():
    from chupke import sounds
    rng, x = np.random.default_rng(0), np.zeros(3 * 16000)
    for a, b in ((0.2, 1.0), (1.3, 1.8), (2.2, 2.9)):
        x[int(a * 16000):int(b * 16000)] = rng.normal(0, 0.1, int(b * 16000) - int(a * 16000))
    got = sounds.stretches(x, [dict(start=0.2, end=1.0), dict(start=2.2, end=2.9)])
    assert len(got) == 1 and abs(got[0][0] - 1.3) < 0.05 and abs(got[0][1] - 1.8) < 0.05


def test_every_new_scene_plays_in_practice_mode():
    from app.main import app
    with TestClient(app) as c:
        for f in engine.FIXED[5:]:
            body = dict(mode="practice", level=f["level"], script=f["english"], voice="rishi_en", lang="english")
            r = c.post("/api/chupke/turn", json=body).json()
            assert r["outcome"] in ("success", "retry"), r
            assert {m["state"] for m in r["moments"]} & {"laugh", "cry", "sigh", "cough"} or r["fault"] == "voice"


def test_a_slip_needs_two_judges():
    parts = [dict(text="Take the left door.", state="whisper")]
    ms = moments(("normal", 2))
    look = lambda breath: levels.check_parts(parts, [(0, 2)], ms, breath)[0]["heard"]
    assert look(None) == "normal"
    assert look(lambda a, b: 0.0) == "normal"   # both heard a full voice
    assert look(lambda a, b: 0.4) == "unclear"  # the second one heard a whisper: nobody is blamed


def test_the_second_judge_settles_unsure_normal_speech():
    look = lambda style, breath: levels.check_parts([dict(text="Hello.", state=style)], [(0, 2)], moments(("unclear", 2)), lambda a, b: breath)[0]["heard"]
    assert (look("normal", 0.0), look("normal", 0.4), look("whisper", 0.0)) == ("normal", "unclear", "unclear")


def test_when_the_judges_disagree_the_player_wins_and_the_report_stays_silent():
    judge = lambda breath: levels.judge(levels.BY_ID["sleeping"], "<whisper>Meera, take the left door.", None, moments(("normal", 2)), 2, "Meera, take the left door.", None, breath=lambda a, b: breath)
    assert (judge(0.4)["outcome"], judge(0.4)["parts"][0]["ok"]) == ("success", None)
    assert (judge(0.0)["outcome"], judge(0.0)["fault"]) == ("retry", "voice")


def test_a_scene_without_facts_can_be_judged():
    r = levels.judge(studies.LEVEL, "<whisper>Leave this place.", None, moments(("whisper", 2)), 2, "leave this place", None)
    assert [p["ok"] for p in r["parts"]] == [True] and "key facts" not in r["voice"]["rows"][1]["note"]


def clips(arm, voices, ok):
    return [dict(arm=arm, voice=f"v{i}", id=f"{arm}{i}", result=dict(parts=[dict(ok=ok(i))], sounds=[])) for i in range(voices)]


def test_a_study_answers_only_what_it_can_prove():
    assert studies.chance([(0, 1)] * 10) == pytest.approx(2 / 1024)
    assert studies.chance([(1, 1)] * 10) == 1
    found = {a["id"]: a for a in studies.answers(clips("cry", 10, lambda i: False) + clips("plain", 10, lambda i: True) + clips("laugh", 10, lambda i: i > 2), report.rate)}
    assert (found["cry"]["verdict"], found["cry"]["worse_in"], found["cry"]["listen"][0]["bad"]) == ("clear", 10, "cry0")
    assert found["laugh"]["verdict"] == "no" and found["laugh"]["tip"] is None  # 3 of 10 voices can be luck
    assert found["fade"]["verdict"] == "none"
    few = studies.answers(clips("cry", 4, lambda i: False) + clips("plain", 4, lambda i: True), report.rate)
    assert {a["verdict"] for a in few} == {"none"}


def test_every_arm_exists_in_both_languages():
    for q in studies.QUESTIONS:
        for side in "ab":
            assert set(studies.ARMS[q[side]]) == {"hindi", "english"}
    for arm in studies.ARMS.values():
        for script in arm.values():
            assert not levels.read(script)[1] and len(script) <= 500


def test_fixes_change_one_thing():
    row = lambda script, bad: dict(kind="style", payload=dict(text=script, pace=1.0), result=dict(parts=[dict(text=p["text"], asked=p["state"], ok=i != bad) for i, p in enumerate(levels.read(script)[0])]))
    out = engine.fixes(row("<whisper>One. Two. Three.", 2))
    assert out == dict(slow=("<whisper>One. Two. Three.", 0.8), alone=("<whisper>Three.", 1.0), each=("<whisper>One. <whisper>Two. <whisper>Three.", 1.0))
    assert set(engine.fixes(row("<whisper>One.", 0))) == {"slow"}


def test_acting_becomes_cards(voice, monkeypatch):
    x, base = voice
    monkeypatch.setattr(sounds, "find", lambda *a: [dict(start=0.0, end=0.4, kind="unclear", p=dict(laugh=0.5, cry=0.2, sigh=0.2, cough=0.1))])
    words = [dict(text=w, start=0.5 + i * 0.3, end=0.75 + i * 0.3) for i, w in enumerate(LINE.split())]
    hear = lambda breath, wanted=("laugh",), lines=(LINE,): (monkeypatch.setattr(sounds, "breath", lambda *a: breath),
                                                             act.direction(x, practice.RATE, base.__dict__, list(lines), LINE, words, wanted))[1]
    assert hear(0.4) == [dict(sound="laugh"), dict(text=LINE, style="whisper")]
    assert hear(0.0, ()) == [dict(text=LINE, style="normal")]  # an unsure sound is dropped when the scene does not want it
    assert hear(0.0, (), ["Something else entirely."])[0]["text"] == LINE  # the player's own words win


def test_loud_enough_to_be_a_shout():
    ms, part = moments(("shout", 2)), dict(start=0, end=2)
    assert act.style(part, ms, 0.0, 12) == "shout"
    assert act.style(part, ms, 0.0, 3) == "normal"  # lively, not loud


def test_act_and_study_api(voice, monkeypatch):
    with client() as c:
        monkeypatch.setattr("app.chupke.live", lambda: True)
        wav = base64.b64encode(to_wav(voice[0], practice.RATE)).decode()
        send = lambda **kw: c.post("/api/chupke/act", json=dict(audio=wav, level="sleeping", lang="english", lines=[LINE]) | kw)
        assert set(send().json()["base"]) == {"voicing", "pulse", "tilt", "chest", "pitch", "level"}
        assert send(audio="bm90IGF1ZGlv").status_code == 422
        assert send(base=dict(voicing=1)).status_code == 422
        price = c.get("/api/chupke/study?mode=practice&takes=1").json()
        assert price == dict(clips=2 * len(studies.ARMS), credits=0)
        ask = lambda: c.post("/api/chupke/study", json=dict(mode="sarvam", takes=1, credits=0))
        assert ask().status_code == 409 and "TTS_CREDITS" in ask().json()["detail"]  # no prices in .env must not stop the server
        monkeypatch.setenv("TTS_CREDITS_PER_10K_CHARS", "10")
        monkeypatch.setenv("ASR_CREDITS_PER_HOUR", "10")
        assert "price has changed" in ask().json()["detail"]
        c.post("/api/chupke/study", json=dict(mode="practice", takes=1, credits=0))
        end = time.time() + 40
        while c.get("/api/chupke/report?mode=practice").json()["fixed"]["running"] and time.time() < end:
            time.sleep(0.2)
        assert c.get("/api/chupke/study?mode=practice&takes=1").json()["clips"] == 0  # a second run only fills gaps
        r = c.get("/api/chupke/report?mode=practice").json()
        assert r["totals"]["study"] == price["clips"] and r["totals"]["turns"] == 0 and r["bugs"] == []


def test_some_voices_hold_a_whisper_and_some_do_not():
    line = lambda voice, *ok: dict(voice=voice, lang="hindi", result=dict(parts=[dict(ok=x) for x in ok]))
    h = studies.hold([line("steady", True, True)] * 6 + [line("fades", True, False)] * 6, report.rate)
    assert [v["voice"] for v in h["voices"]] == ["steady", "fades"]
    assert [(e["k"], e["n"]) for e in h["voices"][1]["each"]] == [(6, 6), (0, 6)] and h["luck"] < 0.01
    assert studies.hold([line("a", True, True)] * 6 + [line("b", True, True)] * 6, report.rate)["luck"] == 1
    assert studies.hold([], report.rate) == dict(voices=[], luck=None)


def test_ears_count_only_the_sentence_a_question_is_about():
    q = next(q for q in studies.QUESTIONS if q["id"] == "between")
    ear = lambda arm, part, person: dict(arm=arm, part=part, parts=2, person=person)
    got = studies.by_ear(q, [ear("between", 0, "whisper"), ear("between", 1, "normal"), ear("plain", 1, "whisper"), ear("plain", 1, "mixed"), ear("wall", 0, "whisper")])
    assert got == dict(a=dict(k=0, n=1), b=dict(k=1, n=1))
    assert studies.counts("between", 1, 2) and not studies.counts("cry_first", 0, 2) and not studies.counts("long", 0, 5)


def test_the_demo_knows_every_line_the_page_can_send():
    assert demo.script([dict(text="A.", style="whisper"), dict(sound="cry"), dict(text="B.", style="whisper"), dict(text="C.", style="normal")]) == "<whisper>A. [CRY] B. </whisper>C."
    for level, lang, way, voice, _ in demo.plan():
        line = demo.script(demo.cards(level, lang, way))
        assert voice in engine.CAST["sarvam"][lang] and len(levels.read(line)[0]) == sum(x in ("normal", "whisper", "shout") for x in way)
        assert not levels.preflight(levels.BY_ID[level], line, demo.CODE)[0]


def test_the_demo_never_deletes_a_folder_it_did_not_make(tmp_path):
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine" / "notes.txt").write_text("keep")
    with pytest.raises(SystemExit):
        demo.build(tmp_path / "mine")
    assert (tmp_path / "mine" / "notes.txt").read_text() == "keep"


def test_the_pack_holds_findings_and_requests(monkeypatch):
    monkeypatch.setattr(practice, "plan", lambda parts, seed, slip: [(p["text"], "normal") for p in parts])
    with client() as c:
        c.post("/api/chupke/turn", json=body())
        z = zipfile.ZipFile(io.BytesIO(c.get("/api/chupke/pack.zip?mode=practice").content))
        assert {"findings.md", "requests.jsonl", "clips/line1-rishi_en-first.wav"} <= set(z.namelist())
        assert json.loads(z.read("requests.jsonl").splitlines()[0])["sent"]["text"] == body()["script"]


class FakeSarvam:
    """Answers like Sarvam's text APIs, and keeps what was asked."""
    def __init__(self, **say):
        self.say, self.asked = say, []

    def __call__(self, request):
        path, sent = request.url.path, json.loads(request.content)
        self.asked.append((path, sent))
        if path == "/v2/chat/completions":
            line = self.say.get(sent["model"])
            return httpx.Response(200, json=dict(choices=[dict(message=dict(content=line and json.dumps(dict(line=line)) if "response_format" in sent else line))], usage=dict(prompt_tokens=100, completion_tokens=10)))
        if path == "/v2/systemone":
            return httpx.Response(200, json=dict(answers=dict(ok=dict(noul=self.say[sent["model"]])))) if sent["model"] in self.say else httpx.Response(400)
        if path == "/v2/embeddings":
            return httpx.Response(200, json=dict(data=[dict(index=i, embedding=[float("gate" in t or "door" in t), float("moon" in t)]) for i, t in enumerate(sent["input"])]))
        if path == "/text-to-speech":
            return httpx.Response(200, json=dict(audios=[base64.b64encode(b"RIFF").decode()]))
        return httpx.Response(200, json=dict(translated_text="\n".join([f"[{sent.get('target_language_code')}]"] * (sent.get("input", "").count("\n") + 1)), transliterated_text="मीरा, जाओ", **self.say.get("lid", {})))


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test")
    monkeypatch.setattr(config, "MODEL", "some-model")
    monkeypatch.setenv("TTS_CREDITS_PER_10K_CHARS", "10")
    monkeypatch.setenv("ASR_CREDITS_PER_HOUR", "10")

    def start(**say):
        f = FakeSarvam(**say)
        monkeypatch.setattr(engine.studio, "brain", b := brain.Brain(engine.studio.budget))
        b.http = httpx.AsyncClient(transport=httpx.MockTransport(f), base_url="http://sarvam.test")
        return f
    return start


@pytest.mark.parametrize("lid,lang,path,text", [
    (("hi-IN", "Latn"), "hindi", "/transliterate", "मीरा, जाओ"),
    (("ta-IN", "Taml"), "hindi", "/translate", "[hi-IN]"),
    (("hi-IN", "Deva"), "english", "/translate", "[en-IN]"),
    (("hi-IN", "Deva"), "hindi", "/text-lid", "x"),
    ((None, None), "hindi", "/text-lid", "x"),
])
def test_typed_words_become_the_language_of_the_scene(fake, lid, lang, path, text):
    f = fake(lid=dict(zip(("language_code", "script_code"), lid)))
    with client() as c:
        r = c.post("/api/chupke/words", json=dict(lang=lang, text="x")).json()
    assert f.asked[-1][0] == path and r["text"] == text and (r["did"] is None) == (path == "/text-lid")


def test_urdu_is_known_by_its_letters(fake):
    fake()
    with client() as c:
        assert c.post("/api/chupke/words", json=dict(lang="hindi", text="چابی کہاں ہے")).json() == dict(text="[hi-IN]", did="You wrote Urdu. Sarvam Translate translated it.")


def test_a_scene_is_translated_in_one_piece_and_kept(fake):
    f = fake()
    with client() as c:
        for to in ("ta-IN", "ur-IN", "ur-IN", "en-IN"):
            assert set(c.post("/api/chupke/scene", json=dict(level="time", to=to)).json()) == {"goal", "brief", "rule", "watch", "by", "aloud"}
        assert [x["model"] for _, x in f.asked] == ["sarvam-translate:v1"] * 2  # the second Urdu request was already kept
        assert c.post("/api/chupke/scene/audio", json=dict(level="time", to="ur-IN")).status_code == 422
        assert c.post("/api/chupke/scene/audio", json=dict(level="time", to="ta-IN")).content == b"RIFF"
        assert c.post("/api/chupke/reply", json=dict(lang="hindi", outcome="success")).content == b"RIFF"
        assert [x["model"] for p, x in f.asked if p == "/text-to-speech"] == ["bulbul:v3", "bulbul:v4-flash"]


def test_a_written_line_must_fit_the_scene_and_the_backup_steps_in(fake):
    good = "Slip out by the left door, Meera."
    ask = lambda c: c.post("/api/chupke/write", json=dict(level="sleeping", lang="english", idea="sly"))
    with client() as c:
        f = fake(**{"sarvam-105b": "Hello world.", "gemma4": good, "sarvam-prism": 0.9, "clef": 0.9})
        assert ask(c).json() == dict(text=good, did="Written by Gemma 4. Change it if you like.")
        assert [x["model"] for p, x in f.asked if "chat" in p] == ["sarvam-105b", "sarvam-105b", "gemma4"]
        assert store.connect().execute("SELECT credits FROM credit_ledger WHERE kind='chat' ORDER BY id LIMIT 1").fetchone()[0] == pytest.approx((100 * 10 + 10 * 25) / 1e6)
        fake(**{"sarvam-105b": levels.BY_ID["sleeping"]["starters"]["english"], "gemma4": None})  # the plain line back, and no answer
        assert ask(c).status_code == 502


@pytest.mark.parametrize("prism,clef,stopped", [(0.1, 0.1, True), (0.1, 0.9, False), (0.9, 0.1, False), (0.1, None, False)])
def test_a_line_is_stopped_only_when_both_judges_doubt_it(fake, prism, clef, stopped, monkeypatch):
    fake(**{"sarvam-prism": prism} | ({} if clef is None else {"clef": clef}))

    async def spoke(*a, **k):
        raise engine.Problem("spoke")
    monkeypatch.setattr(engine.studio, "keep", spoke)
    with client() as c:
        r = c.post("/api/chupke/turn", json=body(mode="sarvam", voice="neha_en_latenight", script="<whisper>Meera, do not take the left door."))
    assert (r.json().get("outcome") == "edit" and "wrong message" in r.json()["tips"][0]) if stopped else r.json()["detail"] == "spoke"


def test_search_and_questions_about_the_insights(fake):
    f = fake(**{"glm5.3-flash": "Two of three."})
    with client() as c:
        c.post("/api/chupke/turn", json=body(retest=False))
        r = c.post("/api/chupke/search", json=dict(mode="practice", text="gate")).json()["found"]
        assert "Meera, take the left door." in [x["text"] for x in r] and r[0]["tried"][0]["script"]
        n = len(f.asked)
        c.post("/api/chupke/search", json=dict(mode="practice", text="moon"))
        assert len(f.asked) == n + 1  # the lines are embedded once
        assert c.post("/api/chupke/ask", json=dict(mode="practice", text="Which voice?")).json() == dict(answer="Two of three.", by="GLM 5.3 Flash")
        assert "PRACTICE VOICE" in f.asked[-1][1]["messages"][0]["content"]


def test_text_models_need_a_key():
    with client() as c:
        for path, sent in dict(words=dict(lang="hindi", text="x"), write=dict(level="time", lang="hindi", idea="x"), scene=dict(level="time", to="ta-IN"), ask=dict(mode="sarvam", text="why")).items():
            assert c.post(f"/api/chupke/{path}", json=sent).status_code == 409
