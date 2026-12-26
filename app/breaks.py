"""What breaks the voice: the wide test, the 30 fresh takes, and the answers of the listening scenes on one page."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from app.chupke import PAGES, clip_path
from hear import trials
from probe import report, run

router = APIRouter()


class Ear(BaseModel):
    clip: str = Field(max_length=40)
    ear: Literal["right", "wrong", "unsure"]


@router.get("/breaks")
def page():
    return FileResponse(PAGES.parent / "breaks.html")


@router.get("/api/breaks")
def data():
    return report.build() | dict(hear=trials.results())


@router.get("/api/breaks/report.md")
def markdown():
    return PlainTextResponse(report.markdown(report.build()), headers={"Content-Disposition": 'attachment; filename="what-breaks.md"'})


@router.get("/api/breaks/clip/{cid}")
def clip(cid: str):
    con = run.db()
    row = con.execute("SELECT audio_path FROM probe_clips WHERE id=?", [cid]).fetchone()
    con.close()
    return FileResponse(clip_path(row and row["audio_path"]), media_type="audio/wav")


@router.post("/api/breaks/ear")
def ear(body: Ear):
    con = run.db()
    try:
        if not con.execute("UPDATE probe_clips SET ear=? WHERE id=?", [body.ear, body.clip]).rowcount:
            raise HTTPException(404, "No such clip")
        con.commit()
    finally:
        con.close()
    return dict(ok=True)
