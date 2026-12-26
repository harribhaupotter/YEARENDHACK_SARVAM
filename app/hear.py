"""The listening scenes: the player hears a saved clip and their answer is the measurement."""
import sqlite3
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.chupke import PAGES, clip_path
from chupke import levels
from db import store
from hear import bank, trials

router = APIRouter()
Player = Field(pattern=r"^[0-9a-f]{16,32}$")  # made up by the browser


class Answer(BaseModel):
    clip: str = Field(max_length=40)
    player: str = Player
    answer: str = Field(max_length=10)
    native: bool | None = None
    ms: int = Field(ge=0, le=3_600_000)
    replays: int = Field(0, ge=0, le=99)
    origin: Literal["game", "listen"]


@router.get("/chupke/listen")
def listen_page():
    """Only the listening scenes, one after another."""
    return FileResponse(PAGES.parent / "play" / "index.html")


@router.get("/api/hear/words")
def words():
    con = bank.db()
    try:
        ready = {k: {} for k in trials.KINDS}
        for r in con.execute("SELECT kind, lang, COUNT(*) n FROM hear_clips GROUP BY 1,2"):
            ready.setdefault(r["kind"], {})[r["lang"]] = r["n"]
    finally:
        con.close()
    return dict(words=trials.WORDS, ready=ready)


@router.get("/api/hear/next")
def next_clip(lang: str, player: str, kind: str | None = None):
    if lang not in levels.LINES or kind and kind not in trials.KINDS or not player.isalnum() or len(player) > 32:
        raise HTTPException(422, "Unknown language or kind")
    return dict(clip=trials.pick(lang, player, (kind,) if kind else trials.KINDS))


@router.get("/api/hear/clip/{cid}/{side}")
def clip_audio(cid: str, side: Literal["1", "2"]):
    con = bank.db()
    row = con.execute("SELECT audio_path, audio_b FROM hear_clips WHERE id=?", [cid]).fetchone()
    con.close()
    # no-cache headers and one address for all kinds: nothing here gives the answer away
    return FileResponse(clip_path(row and row["audio_path" if side == "1" else "audio_b"]), media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/api/hear/answer")
def save(body: Answer):
    con = bank.db()
    try:
        row = con.execute("SELECT kind, said FROM hear_clips WHERE id=?", [body.clip]).fetchone()
        if not row:
            raise HTTPException(404, "No such clip")
        if not trials.fits(row["kind"], body.answer):
            raise HTTPException(422, "That answer does not fit this clip")
        place = con.execute("SELECT COUNT(*) FROM hear_answers WHERE player=?", [body.player]).fetchone()[0]
        try:
            store.insert(con, "hear_answers", dict(clip_id=body.clip, player=body.player, native=None if body.native is None else int(body.native), answer=body.answer, ms=body.ms, replays=body.replays,
                                                   place=place, origin=body.origin))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "You have already judged this clip")
    finally:
        con.close()
    return dict(said=row["said"])


@router.get("/api/hear/results")
def results():
    return trials.results()
