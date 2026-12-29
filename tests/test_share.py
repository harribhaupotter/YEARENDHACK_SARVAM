"""The recorded website: it must know everything the page can ask for, and give nothing away."""
import json
import re

import numpy as np
import pytest

import config
from chupke import brain, engine, levels, play, share
from db import store
from runner.clients import to_wav

LANG = "english"


def wav():
    return to_wav(np.sin(np.arange(8000) / 20) * 0.2, 16000)


@pytest.fixture
def recorded(tmp_path):
    """One language, complete, with a slip in the first take of one whisper."""
    con = engine.db()
    clips = config.DATA / "chupke" / "clips"
    clips.mkdir(parents=True)
    n = 0
    for level, i, script, pace in share.turns(LANG):
        slip = (level, i) == ("sleeping", 0)
        for take in range(2 if slip else 1):
            n += 1
            bad = slip and not take
            parts = [dict(text=p["text"], asked=p["state"], heard="normal" if bad else p["state"], ok=not bad, start=0.0, end=0.5) for p in levels.read(script)[0]]
            (clips / f"t{n:03}.wav").write_bytes(wav())
            result = dict(outcome="retry" if bad else "success", fault="voice" if bad else None, kind=None, headline="", detail="", events=[], parts=parts, sounds=[], facts=[], words=["secret"])
            store.insert(con, "chupke_turns", dict(id=f"t{n:03}", mode="sarvam", source="demo", model=config.MODEL, level=level, lang=LANG, voice=share.voice(LANG), code=None, attempt=take + 1,
                                                   payload_json=json.dumps(dict(text=script, pace=pace)), request_id="private-request", audio_path=f"chupke/clips/t{n:03}.wav", duration_s=0.5, transcript="x",
                                                   moments_json=json.dumps([dict(t=i * 0.05, state="normal", level=0.5) for i in range(10)]), result_json=json.dumps(result), outcome=result["outcome"], fault=result["fault"]))
    for x in share.lines(LANG):
        path = share.said(LANG, *x)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(wav())
    yield con
    con.close()


def test_every_line_can_be_sent():
    for lang in levels.TALE:
        for level, _, script, _ in share.turns(lang):
            assert len(script) <= config.CHAR_LIMIT
            assert not levels.preflight(levels.BY_ID[level], script, share.CODE if level == "code" else None)[0], (lang, level, script)
        assert all(play.fits(lang, "sunrise", w) for w in share.DIRECTIONS)


def test_the_website_answers_every_request_the_page_makes(recorded, tmp_path):
    out = tmp_path / "site"
    share.build(out)
    d = json.loads((out / "story.json").read_text())
    book = json.loads((out / f"story-{LANG}.json").read_text())
    assert set(d["play"]["languages"]) == set(levels.TALE) and d["play"]["languages"][LANG]["voiced"] == "all"
    have = {p.stem for p in (out / "clips").iterdir()}
    for s in d["play"]["languages"][LANG]["scenes"]:
        for c in s["choices"]:
            takes = book["turns"][f"{s['id']}|{c['id']}"]
            assert takes and all(t["id"] in have for t in takes)
        for part in play.PARTS:
            assert all(book["say"][f"{s['id']}/{part}/{n}"] in have for n in range(len(s[part])))
    assert book["turns"]["code|0"][0]["end"]["asked"] == share.CODE  # what the player sets the lock to is compared with this
    slip = book["turns"]["sleeping|0"]
    assert [t["fault"] for t in slip] == ["voice", None]  # the slip is what a player hears first
    assert slip[0]["end"]["uses"]["whisper"] is False and slip[0]["end"]["slips"]


def test_the_website_works_from_any_folder_and_keeps_secrets(recorded, tmp_path, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "sk_very_secret")
    out = tmp_path / "site"
    share.build(out)
    for p in out.rglob("*"):
        if p.suffix not in (".html", ".js", ".json", ".css") or "vendor" in p.parts:
            continue
        text = p.read_text()
        assert not re.search(r"""(src|href)="/|import\(['"]/|from ['"]/static""", text), p
        for private in ("sk_very_secret", "private-request", config.MODEL):
            assert private not in text, (p, private)


def test_a_missing_recording_is_shown_as_text_and_never_counted(recorded, tmp_path):
    share.said(LANG, *share.lines(LANG)[0]).unlink()
    share.build(tmp_path / "site")
    d = json.loads((tmp_path / "site" / "story.json").read_text())
    assert d["play"]["languages"][LANG]["voiced"] == "most" and d["play"]["languages"]["odia"]["voiced"] == "some"
    for take in (t[0] for t in json.loads((tmp_path / "site" / "story-odia.json").read_text())["turns"].values()):
        assert take["unsaid"] and "end" not in take  # "end" is what the last page counts


def test_a_choice_without_a_recording_ends_as_the_story_says():
    for lang in levels.TALE:
        for level, i, script, pace in share.turns(lang):
            wrong = i > 0 and play.KIND[level] in ("ways", "dial", "words") and level != "sunrise"
            r = share.unsaid(lang, level, script, pace)
            assert (r["outcome"], r["fault"]) == (("caught", "you") if wrong else ("success", None)), (lang, level, i)


def test_it_never_deletes_a_folder_it_did_not_make(tmp_path):
    mine = tmp_path / "mine"
    mine.mkdir()
    (mine / "thesis.txt").write_text("keep")
    with pytest.raises(SystemExit):
        share.build(mine)
    assert (mine / "thesis.txt").exists()


def test_a_spoken_line_is_found_where_it_is_kept():
    text, model, speaker, _ = play.say(LANG, "banyan", "talk", 0, share.voice(LANG))
    assert share.said(LANG, "banyan", "talk", 0) == brain.said_path(text, "en-IN", model, speaker)


def test_the_second_opinion_tells_a_voice_from_a_whisper():
    from chupke import pulse
    t, rng = np.arange(16000) / 16000, np.random.default_rng(0)
    voice = sum(np.sin(2 * np.pi * 150 * k * t) / k for k in range(1, 8))
    assert pulse.share(voice, 16000) > 0.9
    assert pulse.share(rng.normal(size=16000), 16000) < 0.2
    assert pulse.share(np.zeros(16000), 16000) is None
