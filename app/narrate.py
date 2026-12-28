"""Repair a story: a long script is read, checked and repaired. Only the mock voice for now, so it never spends credits."""
import asyncio
import json
import re
import shutil
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import config
from app.pages import STATIC
from narrate import repair, script
from narrate.__main__ import stories, tally
from narrate.mock import Missing, MockVoice, plant
from runner.clients import to_wav
from runner.suites import CODES

router = APIRouter()
KEEP = 5  # readings on disk. A chapter is about 25 MB
one = asyncio.Lock()  # a second reading waits for the first


class Script(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    lang: str
    say_as: dict[str, str] = Field(default_factory=dict, max_length=50)
    plant: bool = True


def folder():
    return config.DATA / "narrate"


def write(run, result, extra):
    at = folder() / run
    at.mkdir(parents=True)
    save = lambda name, t: (at / f"{name}.wav").write_bytes(to_wav(t.samples, t.rate))
    save("before", result.before)
    save("after", result.after)
    parts = []
    for n, d in enumerate(result.parts):
        save(f"{n}-before", d.first)
        if changed := d.best is not d.first:
            save(f"{n}-after", d.best)
        parts.append(dict(script=d.part, before=d.before, after=d.after, steps=d.steps, changed=changed))
    seconds = lambda t: round(len(t.samples) / t.rate, 1)
    report = dict(id=run, parts=parts, wrong_before=sum(bool(p["before"]) for p in parts), wrong_after=sum(bool(p["after"]) for p in parts),
                  seconds=dict(before=seconds(result.before), after=seconds(result.after)), sent=result.sent) | extra
    (at / "report.json").write_text(json.dumps(report, ensure_ascii=False))
    old = sorted((p for p in folder().iterdir() if re.fullmatch(r"[0-9a-f]{32}", p.name)), key=lambda p: p.stat().st_mtime)
    for p in old[:-KEEP]:
        shutil.rmtree(p)
    return report


@router.get("/narrate")
def show():
    return FileResponse(STATIC / "narrate.html")


@router.get("/api/narrate/stories")
def samples():
    return dict(langs=[x for x in CODES if x != "hinglish"], stories=[dict(name=s["name"], lang=s["lang"], text=s["text"].strip(), credit=s.get("credit")) for s in stories()])


@router.post("/api/narrate")
async def read(body: Script):
    if body.lang not in CODES:
        raise HTTPException(422, "Unknown language")
    say_as = {k.strip(): v.strip() for k, v in body.say_as.items() if k.strip() and v.strip()}
    parts = script.parts(body.text)
    if not parts:
        raise HTTPException(422, "There are no words to read.")
    async with one:
        try:
            faults = plant(parts) if body.plant else {}
            voice = await asyncio.to_thread(MockVoice, body.lang, parts, faults)
            result = await repair.narrate(voice, body.text, say_as)
        except Missing as e:
            raise HTTPException(503, str(e))
        return await asyncio.to_thread(write, uuid.uuid4().hex, result, dict(mode="mock", lang=body.lang, planted=tally(result, faults) if body.plant else None))


@router.get("/api/narrate/{run}/{name}.wav")
def clip(run: str, name: str):
    path = folder() / run / f"{name}.wav"
    if not re.fullmatch(r"[0-9a-f]{32}", run) or not re.fullmatch(r"(\d+-)?(before|after)", name) or not path.is_file():
        raise HTTPException(404, "No such recording")
    return FileResponse(path, media_type="audio/wav")
