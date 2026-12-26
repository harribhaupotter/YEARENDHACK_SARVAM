"""Pages and API for the tests and the listening arena."""
import json
import random
import uuid
from typing import Literal

import yaml
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import config
from db import store
from lab import arena, engine, tests
from runner import cases, suites
from story import sayings

router = APIRouter()
PAGE = config.ROOT / "app" / "static" / "lab.html"


class Run(BaseModel):
    text: str = Field(min_length=1, max_length=60_000)
    lang: str
    speaker: str = Field(min_length=1, max_length=100)
    model: str = Field(default_factory=lambda: config.MODEL)
    params: dict = {}
    limits: dict = {}


class Input(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    lang: str
    speaker: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=60_000)


class Guess(BaseModel):
    guess: str = Field(max_length=30)


class Round(BaseModel):
    lang: str = "hindi"
    opponent: str
    text: str = Field("", max_length=500)
    speaker: str = Field("", max_length=100)


class Vote(BaseModel):
    choice: Literal["left", "right", "tie", "both_bad"]
    reasons: list[str] = Field([], max_length=10)
    voter: str = Field("", max_length=60)


def known(test_id):
    if test_id not in tests.BY_ID:
        raise HTTPException(404, "No such test")
    return tests.BY_ID[test_id]


def check_body(body):
    if body.lang not in suites.CODES:
        raise HTTPException(422, "Unknown language")
    if "<lust>" in body.text.lower() and "kids" in body.speaker:
        raise HTTPException(422, "The lust tag cannot be used with a kids' voice.")


def built_in(test_id):
    """Starter inputs. Languages without a voice of their own use the default one."""
    data = yaml.safe_load((config.ROOT / "cases" / "lab_inputs.yaml").read_text())
    items = list(data.get(test_id, []))
    if test_id == "sayings":
        items.append(sayings.lab_input())
    if test_id == "long":
        items += yaml.safe_load((config.ROOT / "cases" / "literature.yaml").read_text())
    return [dict(id=f"built-in-{i}", mine=False, speaker=cases.default_speakers()[x["lang"]]) | x for i, x in enumerate(items)]


def inputs(con, test_id):
    mine = [json.loads(r["input_json"]) | dict(id=r["id"], mine=True) for r in con.execute("SELECT * FROM lab_inputs WHERE test=? ORDER BY rowid", [test_id])]
    return built_in(test_id) + mine


def brief(row):
    return {k: row[k] for k in ("id", "test", "created_at", "model", "status", "note", "planned", "verdict", "headline")}


@router.get("/lab")
@router.get("/lab/{test_id}")
@router.get("/arena")
def page(test_id: str = ""):
    return FileResponse(PAGE)


@router.get("/api/lab")
def overview():
    con = engine.connect()
    latest, active = {}, []
    for r in con.execute("SELECT * FROM lab_runs ORDER BY created_at"):
        if r["status"] in ("queued", "running"):
            active.append(brief(r))
        elif r["verdict"] and r["verdict"] != "empty" and r["model"] == config.MODEL:
            latest[r["test"]] = brief(r)
    return dict(tests=tests.TESTS, latest=latest, active=active, model=config.MODEL, models=arena.models(), names={m: config.label(m) for m in (config.MODEL, *config.OTHER_TTS_RATES)}, langs=list(suites.CODES),
                speakers=cases.default_speakers(), voices=cases.voices(), emotions=suites.EMOTIONS, sounds=suites.SOUNDS, char_limit=config.CHAR_LIMIT)


@router.get("/api/lab/tests/{test_id}")
def test_page(test_id: str):
    known(test_id)
    con = engine.connect()
    return dict(inputs=inputs(con, test_id), runs=[brief(r) for r in con.execute("SELECT * FROM lab_runs WHERE test=? ORDER BY created_at DESC LIMIT 100", [test_id])])


@router.post("/api/lab/tests/{test_id}/run")
async def start(test_id: str, body: Run):
    known(test_id)
    check_body(body)
    if body.model not in (config.MODEL, *config.OTHER_TTS_RATES):
        raise HTTPException(422, "Unknown model")
    if test_id == "emotion" and "kids" in body.speaker and "lust" in str(body.params.get("emotions", suites.EMOTIONS)):
        raise HTTPException(422, "The lust tag cannot be used with a kids' voice. Remove it from the emotions.")
    try:
        return dict(id=engine.enqueue(test_id, body.model_dump()))
    except (ValueError, TypeError) as e:
        raise HTTPException(422, str(e))


@router.post("/api/lab/run-all")
async def run_all():
    """Every test with its first starter input and default settings, one after another."""
    ids = []
    for t in tests.TESTS:
        x = built_in(t["id"])[0]
        ids.append(engine.enqueue(t["id"], dict(text=x["text"], lang=x["lang"], speaker=x["speaker"], model=config.MODEL, params={}, limits={})))
    return dict(ids=ids)


@router.post("/api/lab/tests/{test_id}/inputs")
def add_input(test_id: str, body: Input):
    known(test_id)
    check_body(body)
    if not body.name.strip() or not body.text.strip():
        raise HTTPException(422, "Add a name and some text")
    input_id = "mine-" + uuid.uuid4().hex[:8]
    store.insert(engine.connect(), "lab_inputs", dict(id=input_id, test=test_id, input_json=store.dumps(body.model_dump())))
    return body.model_dump() | dict(id=input_id, mine=True)


@router.delete("/api/lab/inputs/{input_id}")
def delete_input(input_id: str):
    con = engine.connect()
    con.execute("DELETE FROM lab_inputs WHERE id=?", [input_id])
    con.commit()
    return dict(ok=True)


def get_run(con, run_id):
    row = con.execute("SELECT * FROM lab_runs WHERE id=?", [run_id]).fetchone()
    if not row:
        raise HTTPException(404, "No such run")
    return row


@router.get("/api/lab/runs/{run_id}")
def run_detail(run_id: str):
    con = engine.connect()
    row = get_run(con, run_id)
    out = brief(row) | dict(body=json.loads(row["body_json"]), summary=engine.summary(con, run_id),
                            joined=[p.stem.split("-")[1] for p in sorted((config.AUDIO_DIR / run_id).glob("joined-*.wav"))])
    guessed = {r["clip_id"]: r["guess"] for r in con.execute("SELECT clip_id, guess FROM lab_guesses WHERE run_id=?", [run_id])}
    for c in out["summary"]["clips"]:
        c["guess"] = guessed.get(c["id"])
    return out


@router.post("/api/lab/runs/{run_id}/stop")
async def stop(run_id: str):
    get_run(engine.connect(), run_id)
    engine.stop(run_id)
    return dict(ok=True)


@router.get("/api/lab/runs/{run_id}/joined/{reading}")
def joined(run_id: str, reading: int):
    get_run(engine.connect(), run_id)
    path = config.AUDIO_DIR / run_id / f"joined-{reading}.wav"
    if not path.is_file():
        raise HTTPException(404, "No audio")
    return FileResponse(path, media_type="audio/wav")


def get_clip(con, clip_id):
    row = con.execute("SELECT run_id, clip_json FROM lab_clips WHERE id=?", [clip_id]).fetchone()
    if not row:
        raise HTTPException(404, "No such clip")
    return row["run_id"], json.loads(row["clip_json"])


@router.get("/api/lab/clips/{clip_id}/audio")
def clip_audio(clip_id: int):
    _, clip = get_clip(engine.connect(), clip_id)
    path = config.DATA / clip["audio"] if clip.get("audio") else None
    if not path or not path.is_file():
        raise HTTPException(404, "No audio")
    return FileResponse(path, media_type="audio/wav")


@router.post("/api/lab/clips/{clip_id}/guess")
def guess(clip_id: int, body: Guess):
    con = engine.connect()
    run_id, clip = get_clip(con, clip_id)
    if body.guess not in (*suites.EMOTIONS, "neutral"):
        raise HTTPException(422, "Unknown emotion")
    if con.execute("SELECT 1 FROM lab_guesses WHERE clip_id=?", [clip_id]).fetchone():
        raise HTTPException(409, "You already guessed this one")
    store.insert(con, "lab_guesses", dict(clip_id=clip_id, run_id=run_id, guess=body.guess))
    s = engine.summary(con, run_id)
    store.update(con, "lab_runs", run_id, dict(verdict=s["verdict"], headline=s["headline"]))
    return dict(answer=clip["group"])


# ---- arena ----

@router.get("/api/arena")
def arena_board():
    con = engine.connect()
    done = {r["test"] for r in con.execute("SELECT DISTINCT test FROM lab_runs WHERE status='done' AND model=?", [config.MODEL])}
    return dict(tests_done=len(done), tests_total=len(tests.TESTS), opponents=arena.opponents(), reasons=arena.REASONS, board=arena.board(con))


@router.post("/api/arena/rounds")
async def new_round(body: Round):
    if body.lang not in suites.CODES:
        raise HTTPException(422, "Unknown language")
    if body.opponent not in arena.opponents():
        raise HTTPException(422, "Unknown opponent")
    text = suites.strip_tags(body.text) or random.choice(arena.pool(body.lang, inputs, engine.connect()))
    try:
        return await arena.create(engine.connect(), body.lang, text, body.opponent, body.speaker.strip() or cases.default_speakers()[body.lang])
    except RuntimeError as e:
        raise HTTPException(502, str(e))


@router.get("/api/arena/rounds/{round_id}/{side}")
def arena_audio(round_id: str, side: Literal["left", "right"]):
    row = engine.connect().execute("SELECT round_json FROM arena_rounds WHERE id=?", [round_id]).fetchone()
    if not row:
        raise HTTPException(404, "No such round")
    return FileResponse(config.DATA / json.loads(row["round_json"])[side]["audio"], media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/api/arena/rounds/{round_id}/vote")
def vote(round_id: str, body: Vote):
    con = engine.connect()
    cur = con.execute("UPDATE arena_rounds SET choice=?, reasons_json=?, voter=? WHERE id=? AND choice IS NULL",
                      [body.choice, store.dumps([r for r in body.reasons if r in arena.REASONS]), body.voter.strip(), round_id])
    con.commit()
    if not cur.rowcount:
        raise HTTPException(409, "This round was already judged, or does not exist")
    r = json.loads(con.execute("SELECT round_json FROM arena_rounds WHERE id=?", [round_id]).fetchone()[0])
    return dict(left=r["left"]["model"], right=r["right"]["model"], board=arena.board(con))
