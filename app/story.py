"""Home, goal and testing pages, and the API of Faryaad, the story game."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

import config
from app.chupke import live, need
from chupke.engine import Problem
from db import store
from runner.budget import BudgetExceeded
from story import engine, sayings, scenes

router = APIRouter()
STATIC = config.ROOT / "app" / "static"
PAGES = {"/": "home.html", "/goal": "goal.html", "/tests": "tests.html", "/story": "story/index.html", "/story/findings": "story/findings.html"}


def page(name):
    return lambda: FileResponse(STATIC / name)


for _path, _name in PAGES.items():
    router.add_api_route(_path, page(_name), methods=["GET"], include_in_schema=False)


class Say(BaseModel):
    lang: str = Field(max_length=20)
    scene: str = Field(max_length=20)
    meaning: str = Field(max_length=20)
    mood: str = Field(max_length=20)


class Ear(BaseModel):
    words: Literal["right", "wrong"]
    feeling: Literal["right", "wrong"]


@router.get("/api/story")
def setup():
    data = sayings.load()
    return dict(live=live(), meanings=data["meanings"], moods={k: m["label"] for k, m in scenes.MOODS.items()}, intro=scenes.INTRO, scenes=scenes.SCENES,
                languages={k: dict(name=x["name"], sayings=x["sayings"]) for k, x in data["languages"].items()})


@router.post("/api/story/say")
async def say(body: Say):
    scene = scenes.BY_ID.get(body.scene)
    if not scene or body.lang not in sayings.load()["languages"] or body.mood not in scene["moods"] or body.meaning not in (scene["meaning"], *scene["others"]):
        raise HTTPException(422, "That choice is not part of this scene.")
    need("sarvam")
    try:
        return await engine.say(body.lang, body.scene, body.meaning, body.mood)
    except BudgetExceeded as e:
        raise HTTPException(402, f"The games' credit limit is reached ({e}). Raise CHUPKE_MAX_CREDITS in .env.")
    except (Problem, ValueError) as e:
        raise HTTPException(502, str(e))


def turn(con, tid):
    row = con.execute("SELECT * FROM story_turns WHERE id=?", [tid]).fetchone()
    if not row:
        raise HTTPException(404, "No such clip")
    return row


@router.get("/api/story/turn/{tid}/audio")
def clip(tid: str):
    con = engine.db()
    try:
        path = config.DATA / turn(con, tid)["audio_path"]
    finally:
        con.close()
    if not path.is_file():
        raise HTTPException(404, "No audio")
    return FileResponse(path, media_type="audio/wav")


@router.post("/api/story/turn/{tid}/ear")
def ear(tid: str, body: Ear):
    con = engine.db()
    try:
        turn(con, tid)
        store.update(con, "story_turns", tid, dict(ear_words=body.words, ear_feeling=body.feeling))
    finally:
        con.close()
    return dict(ok=True)


@router.get("/api/story/report")
def get_report():
    return engine.report()


@router.get("/api/story/report.md")
def get_markdown():
    return PlainTextResponse(engine.markdown(engine.report()), media_type="text/markdown", headers={"Content-Disposition": 'attachment; filename="sayings-findings.md"'})
