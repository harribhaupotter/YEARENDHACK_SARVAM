"""Pages and API for Chupke, the stealth game."""
import base64
import binascii
import random
import wave
from collections import defaultdict
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field, FiniteFloat

import config
from chupke import brain, ending, engine, levels, pack, play, practice, report, sounds, studies
from db import store
from evaluator import audio
from runner.budget import BudgetExceeded
from runner.clients import to_wav

router = APIRouter()
PAGES = config.ROOT / "app" / "static" / "chupke"
Mode = Literal["sarvam", "practice"]
Lang = Literal["hindi", "english"]  # the fixed test and the microphone
Scene = Literal["sleeping", "corridor", "distraction", "code", "time", "signal", "party", "ghost"]


class Turn(BaseModel):
    mode: Mode
    level: Scene
    script: str = Field(min_length=1, max_length=config.CHAR_LIMIT)
    voice: str = Field(max_length=100)
    lang: Literal[tuple(levels.LINES)]
    pace: float = Field(1.0, ge=0.5, le=2.0)
    code: str | None = Field(None, pattern=r"^[0-9]{4}$")
    attempt: int = Field(1, ge=1, le=99)


class Send(BaseModel):
    """One tap in the game: the server knows the words, so the page only names the choice."""
    lang: str = Field(max_length=20)
    level: str = Field(max_length=20)
    choice: int = Field(ge=0, le=9)
    code: str | None = Field(None, pattern=r"^[0-9]{4}$")
    attempt: int = Field(1, ge=1, le=99)
    ways: str | None = Field(None, max_length=60)   # the last scene: a way for every sentence, chosen by the player
    voice: str | None = Field(None, max_length=100)  # so that Mithu keeps one voice for the whole story


class Felt(BaseModel):
    """What the player heard, before the game said anything about it."""
    turn: str = Field(max_length=20)
    kind: Literal["feel", "dial"]
    heard: str = Field(pattern=r"^([0-9]{4}|happy|sad|angry|none)$")


class Night(BaseModel):
    """The clips of one finished game, in the order they were played."""
    turns: list[str] = Field(max_length=200)


class Normal(BaseModel):
    """How the player sounds normally, as act.normal measured it. The browser keeps it and sends it back."""
    voicing: FiniteFloat
    pulse: FiniteFloat
    tilt: FiniteFloat
    chest: FiniteFloat
    pitch: float = Field(ge=40, le=1000)
    level: FiniteFloat


class Act(BaseModel):
    audio: str = Field(max_length=1_400_000)  # a 16-bit WAV in base64
    level: Scene
    lang: Lang
    lines: list[str] = Field(max_length=20)
    base: Normal | None = None  # none: this recording IS the normal voice


class Words(BaseModel):
    lang: Lang
    text: str = Field(min_length=1, max_length=450)


class Idea(BaseModel):
    level: Scene
    lang: Lang
    idea: str = Field(min_length=1, max_length=300)
    code: str | None = Field(None, pattern=r"^[0-9]{4}$")
    writer: Literal[tuple(brain.WRITERS)] = "sarvam-105b"


class Read(BaseModel):
    level: Scene
    to: Literal[tuple(brain.LANGS)]


class Reply(BaseModel):
    lang: Lang
    outcome: Literal["success", "retry", "caught"]


class Question(BaseModel):
    mode: Mode
    text: str = Field(min_length=2, max_length=300)


class Study(BaseModel):
    mode: Mode
    takes: int = Field(2, ge=1, le=10)
    credits: float


class Fixed(BaseModel):
    mode: Mode
    langs: list[Lang] = Field(min_length=1, max_length=2)
    takes: int = Field(2, ge=1, le=10)
    credits: float  # what the page showed. The run is refused if the price has changed


class Ear(BaseModel):
    turn: str
    part: int = Field(ge=-50, le=50)  # below 0: a laugh, cry, sigh or cough. -1 is the first one
    heard: Literal["whisper", "normal", "shout", "mixed", "laugh", "cry", "sigh", "cough"]


def pieces(result):
    """{number: sentence or sound} for the blind listening check."""
    return dict(enumerate(result["parts"])) | {-1 - i: s for i, s in enumerate(result.get("sounds", [])) if s["start"] is not None}


def live():
    try:
        return bool(config.api_key())
    except SystemExit:
        return False


def need(mode):
    if mode == "sarvam" and not live():
        raise HTTPException(409, "Add SARVAM_API_KEY and TTS_MODEL to .env and restart, or use the practice voice.")


def price(cost, *args):
    try:
        return cost(*args)
    except engine.Problem as e:
        raise HTTPException(409, str(e))


@router.get("/chupke")
def game():
    return FileResponse(PAGES.parent / "play" / "index.html")


@router.get("/chupke/free")
def free():
    """The same scenes with your own words, the microphone and every setting."""
    return FileResponse(PAGES / "index.html")


@router.get("/chupke/findings")
def findings():
    return FileResponse(PAGES / "findings.html")


@router.get("/api/chupke")
def setup():
    con = engine.db()
    try:
        used = {(r[0], r[1]): r[2] for r in con.execute("SELECT mode, voice, COUNT(*) FROM chupke_turns WHERE source='game' GROUP BY 1,2")}
        spent = con.execute("SELECT COALESCE(SUM(credits),0) FROM credit_ledger WHERE run_id='chupke'").fetchone()[0]
    finally:
        con.close()
    # Mithu borrows the voice that has been tested least, so the findings cover all of them.
    turn = {m: {x: sorted(cast, key=lambda v: used.get((m, v), 0)) for x, cast in langs.items()} for m, langs in engine.CAST.items()}
    return dict(live=live(), real_words=practice.available(), cast=engine.CAST, order=turn, normal=engine.NORMAL, spent=round(spent, 2), cap=config.CHUPKE_CREDITS,
                levels=levels.shown(), writers={k: w["name"] for k, w in brain.WRITERS.items()}, reads=brain.OWN)


@router.get("/api/chupke/play")
def play_setup():
    return dict(live=live(), languages=play.shown())


@router.post("/api/chupke/play")
async def play_turn(body: Send):
    if body.lang not in levels.LINES or body.level not in play.CHOICES or body.choice >= len(play.CHOICES[body.level]):
        raise HTTPException(422, "That choice is not part of this scene.")
    if (body.level == "code") != bool(body.code):
        raise HTTPException(422, "The code is missing.")
    if body.ways is not None and not play.fits(body.lang, body.level, body.ways):
        raise HTTPException(422, "Choose one way of speaking for every sentence.")
    text, pace = play.script(body.lang, body.level, body.choice, body.code, body.ways)
    voice = body.voice if body.voice in engine.CAST["sarvam"][body.lang] else play.voice(body.lang)
    return await fly("sarvam", body.level, text, body.code, voice, body.lang, pace, body.attempt)


@router.get("/api/chupke/voice/{lang}")
def play_voice(lang: str):
    """Mithu's voice for one whole story."""
    if lang not in levels.LINES:
        raise HTTPException(404, "No such language")
    return dict(voice=play.voice(lang))


@router.get("/api/chupke/say/{lang}/{scene}/{part}/{n}")
async def say(lang: str, scene: str, part: Literal["talk", "others", "wrong", "after"], n: int, mithu: str = ""):
    """The spoken story. Only its own lines can be asked for, and each is made once and kept."""
    if lang not in levels.TALE or scene not in play.KIND or not 0 <= n < len(levels.TALE[lang]["scenes"][scene].get(part, [])):
        raise HTTPException(404, "No such line")
    voice = mithu if mithu in engine.CAST["sarvam"][lang] else next(iter(engine.CAST["sarvam"][lang]))
    text, model, speaker, price = play.say(lang, scene, part, n, voice)
    return FileResponse(await think(lambda b, con: engine.studio.cast.speech(con, text, engine.CODES[lang], model, speaker, price)), media_type="audio/wav")


@router.post("/api/chupke/felt")
def save_felt(body: Felt):
    con = engine.db()
    try:
        row = con.execute("SELECT level, code, payload_json FROM chupke_turns WHERE id=?", [body.turn]).fetchone()
        kind = play.KIND.get(row["level"]) if row else None
        if kind != body.kind or (body.kind == "dial") != body.heard.isdigit():
            raise HTTPException(422, "That answer does not fit this clip.")
        asked = row["code"] if kind == "dial" else ending.feeling(store.decode(row)["payload"]["text"]) or "none"
        store.insert(con, "chupke_felt", dict(turn_id=body.turn, kind=kind, asked=asked, heard=body.heard))
    finally:
        con.close()
    return dict(ok=True)


@router.post("/api/chupke/ending")
def get_ending(body: Night):
    return ending.build(body.turns)


@router.post("/api/chupke/turn")
async def turn(body: Turn):
    need(body.mode)
    if body.voice not in engine.CAST[body.mode].get(body.lang, {}):
        raise HTTPException(422, "That voice does not speak this language here.")
    if body.level == "code" and not body.code:
        raise HTTPException(422, "The code is missing.")
    return await fly(body.mode, body.level, body.script, body.code, body.voice, body.lang, body.pace, body.attempt)


async def fly(mode, *line):
    need(mode)
    try:
        return await engine.studio.turn(mode, *line)
    except BudgetExceeded as e:
        raise HTTPException(402, f"The game's credit limit is reached ({e}). Raise CHUPKE_MAX_CREDITS in .env, or use the practice voice.")
    except (engine.Problem, ValueError) as e:
        raise HTTPException(502, str(e))


@router.post("/api/chupke/act")
async def act(body: Act):
    """The player acted the line into the microphone. Nothing is saved."""
    need("sarvam")
    try:
        wav = base64.b64decode(body.audio, validate=True)
        samples, rate = audio.read_wav(wav)
    except (binascii.Error, ValueError, EOFError, wave.Error):
        raise HTTPException(422, "That recording could not be read.")
    if not 0.8 <= len(samples) / rate <= 28:
        raise HTTPException(422, "Record between 1 and 25 seconds.")
    wanted = [s["kind"] for s in levels.BY_ID[body.level].get("sounds", [])]
    try:
        return await engine.studio.perform(wav, body.base and body.base.model_dump(), body.lang, body.lines, wanted)
    except BudgetExceeded as e:
        raise HTTPException(402, f"The game's credit limit is reached ({e}). You can still tap the cards.")
    except ValueError as e:
        raise HTTPException(422, "We could not hear enough clear speech. Move closer to the microphone and try again." if body.base is None else str(e))
    except engine.Problem as e:
        raise HTTPException(502, str(e))


async def think(work):
    """Runs work(brain, con). Text costs very little, but it counts towards the same credit limit."""
    need("sarvam")
    con = engine.db()
    try:
        return await work(engine.studio.brain, con)
    except BudgetExceeded as e:
        raise HTTPException(402, f"The game's credit limit is reached ({e}). Raise CHUPKE_MAX_CREDITS in .env.")
    except (brain.Failed, engine.Problem) as e:
        raise HTTPException(502, str(e))
    finally:
        con.close()


@router.post("/api/chupke/words")
async def words(body: Words):
    """Words typed in any Indian language or in English letters, in the language of the scene."""
    return await think(lambda b, con: b.understand(con, body.text, body.lang))


@router.post("/api/chupke/write")
async def write(body: Idea):
    if body.level == "code" and not body.code:
        raise HTTPException(422, "The code is missing.")
    return await think(lambda b, con: b.write(con, levels.BY_ID[body.level], body.lang, body.idea, body.code, body.writer))


@router.post("/api/chupke/scene")
async def scene(body: Read):
    return await think(lambda b, con: b.scene(con, levels.BY_ID[body.level], body.to))


@router.post("/api/chupke/scene/audio")
async def scene_audio(body: Read):
    if body.to not in brain.SPOKEN:
        raise HTTPException(422, "Sarvam's voices do not speak this language yet.")
    return FileResponse(await think(lambda b, con: b.aloud(con, levels.BY_ID[body.level], body.to)), media_type="audio/wav")


@router.post("/api/chupke/reply")
async def reply(body: Reply):
    """Meera's answer. Never judged and never part of the insights."""
    return FileResponse(await think(lambda b, con: b.meera(con, body.lang, body.outcome)), media_type="audio/wav")


@router.post("/api/chupke/search")
async def search(body: Question):
    """Tested lines by meaning. The same words with other tags are listed under each other."""
    con = engine.db()
    lines = defaultdict(lambda: defaultdict(list))
    for r in con.execute("SELECT id, payload_json, result_json FROM chupke_turns WHERE mode=? AND source NOT IN ('calibration','demo')", [body.mode]):
        t = store.decode(r)
        lines[levels.plain(t["payload"]["text"])][t["payload"]["text"]].append((t["id"], came_out(t["result"])))
    con.close()
    if not lines:
        return dict(found=[])
    near = await think(lambda b, con: b.search(con, list(lines), body.text))
    return dict(found=[dict(text=text, tried=[dict(script=s, right=sum(ok is True for _, ok in x), n=sum(ok is not None for _, ok in x), unsure=sum(ok is None for _, ok in x),
                                                  bad=next((i for i, ok in x if ok is False), None), good=next((i for i, ok in x if ok), None)) for s, x in lines[text].items()]) for text, _ in near])


def came_out(result):
    """Did every sentence and sound come out as asked? None when that is too close to call."""
    ok = [p["ok"] for p in result["parts"]] + [dict(ok=True, unclear=None).get(s["status"], False) for s in result.get("sounds", [])]
    return False if False in ok or not ok else None if None in ok else True


@router.post("/api/chupke/ask")
async def ask(body: Question):
    return await think(lambda b, con: b.ask(con, report.markdown(report.build(body.mode)), body.text))


def clip_path(path):
    full = config.DATA / path if path else None
    if not full or not full.is_file():
        raise HTTPException(404, "No audio")
    return full


@router.get("/api/chupke/turn/{tid}/audio")
def turn_audio(tid: str):
    con = engine.db()
    row = con.execute("SELECT audio_path FROM chupke_turns WHERE id=?", [tid]).fetchone()
    con.close()
    return FileResponse(clip_path(row and row["audio_path"]), media_type="audio/wav")


@router.get("/api/chupke/turn/{tid}/part/{n}")
def part_audio(tid: str, n: int):
    """One sentence, for the blind listening check."""
    con = engine.db()
    row = con.execute("SELECT audio_path, result_json FROM chupke_turns WHERE id=?", [tid]).fetchone()
    con.close()
    path = clip_path(row and row["audio_path"])
    parts = pieces(store.decode(row)["result"])
    if n not in parts:
        raise HTTPException(404, "No such sentence")
    samples, rate = audio.read_wav(path.read_bytes())
    a, b = max(0, parts[n]["start"] - 0.05), parts[n]["end"] + 0.1
    return Response(to_wav(samples[int(a * rate):int(b * rate)], rate), media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.get("/api/chupke/retest/{rid}/audio")
def retest_audio(rid: int):
    con = engine.db()
    row = con.execute("SELECT audio_path FROM chupke_retests WHERE id=?", [rid]).fetchone()
    con.close()
    return FileResponse(clip_path(row and row["audio_path"]), media_type="audio/wav")


@router.get("/api/chupke/turn/{tid}/retests")
def retests(tid: str):
    con = engine.db()
    rows = [dict(r) for r in con.execute("SELECT id, kind, failed FROM chupke_retests WHERE turn_id=? ORDER BY id", [tid])]
    con.close()
    return dict(rows=rows, running=tid in engine.studio.checking, names=engine.FIXES)


@router.get("/api/chupke/report")
def get_report(mode: Mode = "sarvam"):
    return report.build(mode)


@router.get("/api/chupke/report.md")
def get_markdown(mode: Mode = "sarvam"):
    return PlainTextResponse(report.markdown(report.build(mode)), media_type="text/markdown",
                             headers={"Content-Disposition": f'attachment; filename="chupke-findings-{mode}.md"'})


@router.get("/api/chupke/pack.zip")
def get_pack(mode: Mode = "sarvam"):
    return Response(pack.build(mode), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="chupke-for-sarvam-{mode}.zip"'})


@router.get("/api/chupke/fixed")
def fixed_price(mode: Mode, takes: int = 2, langs: str = "hindi,english"):
    names = [x for x in langs.split(",") if x in engine.TESTED]
    if not names or not 1 <= takes <= 10:
        raise HTTPException(422, "Pick a language and 1 to 10 takes")
    clips = sum(len(engine.CAST[mode][x]) for x in names) * len(engine.FIXED) * takes
    return dict(credits=price(engine.studio.fixed_cost, mode, names, takes), clips=clips)


@router.post("/api/chupke/fixed")
async def fixed(body: Fixed):
    need(body.mode)
    s = engine.studio
    if s.fixed["running"]:
        raise HTTPException(409, "Another test is already running.")
    langs = sorted(set(body.langs))
    if price(s.fixed_cost, body.mode, langs, body.takes) > body.credits + 0.01:
        raise HTTPException(409, "The price has changed. Reload the page.")
    s.fixed = dict(running=True, done=0, total=0, error=None)
    s.background(s.run_fixed(body.mode, langs, body.takes))
    return s.fixed


@router.get("/api/chupke/study")
def study_price(mode: Mode, takes: int = 2):
    if not 1 <= takes <= 10:
        raise HTTPException(422, "Pick 1 to 10 takes")
    clips, credits = price(engine.studio.study_cost, mode, takes)
    return dict(clips=clips, credits=credits)


@router.post("/api/chupke/study")
async def study(body: Study):
    need(body.mode)
    s = engine.studio
    if s.fixed["running"]:
        raise HTTPException(409, "Another test is already running.")
    if price(s.study_cost, body.mode, body.takes)[1] > body.credits + 0.01:
        raise HTTPException(409, "The price has changed. Reload the page.")
    s.fixed = dict(running=True, done=0, total=0, error=None)
    s.background(s.run_studies(body.mode, body.takes))
    return s.fixed


@router.get("/api/chupke/ear")
def next_ear(mode: Mode = "sarvam"):
    """A random sentence nobody has labelled. The computer's answer is not sent, so it cannot influence anyone."""
    con = engine.db()
    done = {(r["turn_id"], r["part"]) for r in con.execute("SELECT turn_id, part FROM chupke_ears")}
    rows = [store.decode(r) for r in con.execute("SELECT id, source, level, result_json FROM chupke_turns WHERE mode=? AND source NOT IN ('calibration','demo') AND audio_path IS NOT NULL", [mode])]
    con.close()
    open_ = [(r["id"], i, p["heard"], r["source"] == "study" and studies.counts(r["level"], i, len(r["result"]["parts"]))) for r in rows for i, p in pieces(r["result"]).items()
             if p["heard"] != "unclear" and p["end"] - p["start"] > (0.4 if i >= 0 else 0) and (r["id"], i) not in done]
    # The sentences behind the big findings come first, so the first answers are worth the most.
    first = [x[:3] for x in open_ if x[3]]
    todo = by_state(first or [x[:3] for x in open_])
    if not todo:
        return dict(turn=None, done=len(done))
    tid, part, _ = random.choice(random.choice(list(todo.values())))  # a similar number of each kind
    return dict(turn=tid, part=part, done=len(done))


def by_state(items):
    out = {}
    for x in items:
        out.setdefault(x[2], []).append(x)
    return out


@router.post("/api/chupke/ear")
def save_ear(body: Ear):
    con = engine.db()
    try:
        row = con.execute("SELECT result_json FROM chupke_turns WHERE id=?", [body.turn]).fetchone()
        parts = pieces(store.decode(row)["result"]) if row else {}
        if body.part not in parts:
            raise HTTPException(404, "No such sentence")
        if body.heard != "mixed" and (body.part < 0) != (body.heard in sounds.KINDS):
            raise HTTPException(422, "That answer does not fit this clip")
        part = parts[body.part]
        # Where no shout was asked for, the computer only answers "whisper or full voice", so the person's answer is read the same way.
        person = "normal" if body.heard == "shout" and part.get("asked") != "shout" else body.heard
        store.insert(con, "chupke_ears", dict(turn_id=body.turn, part=body.part, person=person, machine=part["heard"]))
    finally:
        con.close()
    return dict(ok=True)
