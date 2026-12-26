"""Read a page: a photo or PDF of a book page becomes a checked recording."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import config
from app.chupke import PAGES, live
from book import page
from chupke import engine
from runner.budget import BudgetExceeded

router = APIRouter()
BIG = 8_000_000
desk = None


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=page.MOST)
    fix: bool = True


class Piece(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    want: str = Field(min_length=1, max_length=500)
    lang: str


async def do(work):
    """Runs one step and turns what can go wrong into a sentence."""
    global desk
    if not live():
        raise HTTPException(409, "Add SARVAM_API_KEY and TTS_MODEL to .env and restart.")
    desk = desk or page.Desk()
    try:
        return await work(desk)
    except page.Trouble as e:
        raise HTTPException(422, str(e))
    except BudgetExceeded:
        raise HTTPException(402, f"This page has used its {page.CAP} credits. Raise CAP in book/page.py to go on.")
    except (engine.Problem, RuntimeError) as e:
        raise HTTPException(502, str(e))


@router.get("/read")
def show():
    return FileResponse(PAGES.parent / "read.html")


@router.post("/api/read/scan")
async def scan(request: Request):
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > BIG:
            raise HTTPException(413, "The file is too big. Use one page, at most 8 MB.")
    return dict(text=await do(lambda d: d.scan(data)))


@router.post("/api/read/plan")
async def plan(body: Text):
    """Which language it is, and what will be sent for each part."""
    text = page.tidy(body.text)
    if not text:
        raise HTTPException(422, "There are no words to read.")
    lang = await do(lambda d: d.language(text))
    parts = []
    for want in page.pieces(text):
        send = await do(lambda d: d.native(want, lang)) if body.fix else want
        parts.append(dict(want=want, send=send if len(send) <= config.CHAR_LIMIT else want))
    return dict(lang=lang, parts=parts)


@router.post("/api/read/say")
async def say(body: Piece):
    if body.lang not in engine.CAST["sarvam"]:
        raise HTTPException(422, "Unknown language")
    return await do(lambda d: d.say(body.text, body.lang, body.want))
