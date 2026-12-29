import os
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import urlsplit

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
from app import breaks, chupke, export, hear, lab, live, narrate, pages, read
from chupke.engine import studio
from db import store
from lab import engine


@asynccontextmanager
async def lifespan(_):
    engine.recover()
    yield
    await engine.close()
    await live.close_clients()
    await studio.close()


app = FastAPI(title="TTS-Fuzz", lifespan=lifespan)
app.include_router(live.router)
app.include_router(lab.router)
app.include_router(chupke.router)
app.include_router(hear.router)
app.include_router(breaks.router)
app.include_router(read.router)
app.include_router(narrate.router)
app.include_router(pages.router)
app.mount("/static", StaticFiles(directory=config.ROOT / "app" / "static"), name="static")


@app.middleware("http")
async def same_origin(request, call_next):
    """Other websites open in the same browser must not be able to spend credits."""
    origin = request.headers.get("origin")
    if request.method != "GET" and origin and urlsplit(origin).netloc != request.headers.get("host"):
        return JSONResponse({"detail": "Cross-site request refused"}, 403)
    response = await call_next(request)
    if not request.url.path.startswith("/api"):  # ask before reusing a page or script, so an update shows at once
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


HOSTS = ["localhost", "127.0.0.1", "testserver", *filter(None, os.getenv("ALLOWED_HOSTS", "").split(","))]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=HOSTS)


class Verdict(BaseModel):
    verdict: Literal["unreviewed", "confirmed", "rejected"]


def get_run(con, run_id):
    run = con.execute("SELECT * FROM runs WHERE id=?", [run_id]).fetchone()
    if not run:
        raise HTTPException(404, "No such run")
    return dict(run)


def percentiles(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    p50, p95, p99 = np.percentile(values, [50, 95, 99])
    return dict(n=len(values), p50=p50, p95=p95, p99=p99)


@app.get("/voice-tests")
def index():
    return FileResponse(config.ROOT / "app" / "static" / "index.html")


@app.get("/api/runs")
def runs():
    with store.connect() as con:
        return [dict(r) | dict(name=config.label(r["model"])) for r in con.execute("SELECT id, mode, model, status, asr_provider FROM runs ORDER BY created_at DESC")]


@app.get("/api/runs/{run_id}")
def run_detail(run_id: str):
    con = store.connect()
    run, rows = get_run(con, run_id), store.results(con, run_id)
    spent = con.execute("SELECT COALESCE(SUM(credits),0) FROM credit_ledger WHERE run_id=?", [run_id]).fetchone()[0]
    for r in rows:
        r.pop("mock_spoken")
    return dict(run=run, results=rows, credits=spent, latency={
        "Time to first audio (ms)": percentiles([r["ttfa_ms"] for r in rows]),
        "Total time (ms)": percentiles([r["total_ms"] for r in rows if r["audio_path"]]),
        "Real-time factor": percentiles([r["rtf"] for r in rows]),
        "Chunk jitter (ms)": percentiles([r["jitter_ms"] for r in rows]),
    })


@app.get("/api/results/{result_id}/audio")
def clip(result_id: int):
    row = store.connect().execute("SELECT audio_path FROM results WHERE id=?", [result_id]).fetchone()
    path = config.DATA / row["audio_path"] if row and row["audio_path"] else None
    if not path or not path.is_file():
        raise HTTPException(404, "No audio")
    return FileResponse(path, media_type="audio/wav")


@app.post("/api/results/{result_id}/verdict")
def set_verdict(result_id: int, body: Verdict):
    con = store.connect()
    row = con.execute("SELECT source FROM results WHERE id=?", [result_id]).fetchone()
    if not row:
        raise HTTPException(404, "No such result")
    if row["source"] == "dashboard":
        raise HTTPException(409, "Live tests use the final verdict")
    store.update(con, "results", result_id, dict(verdict=body.verdict))
    return body


@app.get("/api/runs/{run_id}/export.md", response_class=PlainTextResponse)
def export_run(run_id: str, severity: list[Literal["P0", "P1", "P2"]] = Query(["P0", "P1"])):
    con = store.connect()
    run = get_run(con, run_id)
    return PlainTextResponse(export.markdown(run, store.results(con, run_id), severity), media_type="text/markdown",
                             headers={"Content-Disposition": f'attachment; filename="tts-bugs-{run_id}.md"'})
