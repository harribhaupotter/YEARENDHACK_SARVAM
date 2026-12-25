"""Live testing from the dashboard: speak, check the text, send to the model, compare, decide."""
import asyncio
import json
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Literal

import numpy as np
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

import config
from db import store
from evaluator import asr, audio, evaluate
from runner import cases, engine, suites
from runner.budget import Budget, BudgetExceeded
from runner.clients import SarvamTTS, Synth, to_wav

router = APIRouter()
RECORDINGS = "recordings"
MAX_RECORDING = 8_000_000  # about 2 minutes of 16-bit mono at 32 kHz
MAX_TEXT = 3000
MAX_REQUESTS = 8
_clients = {}


def client(kind):
    """Kept open between tests, so timings do not include a new TLS handshake each time."""
    if kind not in _clients:
        _clients[kind] = {"tts": SarvamTTS, "asr": asr.SaarasASR, "verbatim": lambda: asr.SaarasASR("verbatim")}[kind]()
    return _clients[kind]


async def close_clients():
    for c in _clients.values():
        await c.close()
    _clients.clear()


def run_id():
    return "live-tests-" + re.sub(r"[^a-z0-9]+", "-", config.MODEL.lower()).strip("-")


def open_run(con):
    try:
        budget = Budget(con, run_id(), "live", config.TOTAL_BUDGET)
    except SystemExit as e:
        raise HTTPException(503, str(e))
    con.execute("INSERT OR IGNORE INTO runs (id, created_at, mode, model, asr_provider, status, max_credits, config_json) "
                "VALUES (?,?,?,?,?,?,?,?)",
                [run_id(), datetime.now(timezone.utc).isoformat(), "live", config.MODEL, "saaras:v4", "done",
                 config.TOTAL_BUDGET, store.dumps(dict(source="dashboard"))])
    con.commit()
    return budget


def language(lang):
    if lang not in suites.CODES:
        raise HTTPException(422, "Unknown language")
    return suites.CODES[lang]


class Settings(BaseModel):
    """Ranges are not enforced on purpose: out-of-range values are worth testing."""
    model_config = ConfigDict(extra="forbid")
    pace: float | None = None
    pitch: float | None = None
    loudness: float | None = None
    temperature: float | None = None
    enable_preprocessing: bool | None = None
    speech_sample_rate: int | None = None
    output_audio_codec: Literal["wav", "mp3", "aac", "flac", "opus"] | None = None
    dict_id: str | None = Field(None, max_length=200)


class Send(BaseModel):
    case_id: str | None = None
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    lang: str
    speaker: str = Field("", max_length=100)
    transport: Literal["rest", "stream", "websocket"] = "stream"
    settings: Settings = Settings()
    recording_id: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")


class NewCase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = "custom"
    basis: Literal["documented_rule", "admitted_weakness", "undocumented"]
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    docs: str = Field(min_length=1, max_length=500)
    look: str = Field(min_length=1, max_length=500)
    lang: str
    speaker: str = Field("", max_length=100)
    transport: Literal["rest", "stream"] = "stream"


class Final(BaseModel):
    passed: bool
    severity: Literal["P0", "P1", "P2"] = "P1"
    note: str = Field("", max_length=1000)


@router.get("/api/live/cases")
def list_cases():
    con = store.connect()
    groups, items = cases.load(con)
    life = con.execute("SELECT COALESCE(SUM(credits),0) FROM credit_ledger WHERE mode='live'").fetchone()[0]
    return dict(groups=groups, cases=items, voices=cases.voices(), speakers=cases.default_speakers(),
                run_id=run_id(), credits_left=config.TOTAL_BUDGET - life, char_limit=config.CHAR_LIMIT,
                emotions=suites.EMOTIONS, sounds=suites.SOUNDS)


@router.post("/api/live/cases")
def add_case(body: NewCase):
    language(body.lang)
    con = store.connect()
    if body.category not in cases.load(con)[0]:
        raise HTTPException(422, "Unknown group")
    case = body.model_dump()
    if not all(case[k].strip() for k in ("name", "text", "docs", "look")):
        raise HTTPException(422, "Fill in every field")
    case_id = "custom-" + uuid.uuid4().hex[:8]
    store.insert(con, "cases", dict(id=case_id, case_json=store.dumps(case)))
    return next(c for c in cases.load(con)[1] if c["id"] == case_id)


@router.post("/api/live/transcribe")
async def transcribe(request: Request, lang: str):
    code = language(lang)
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_RECORDING:
            raise HTTPException(413, "Recording is too long")
    try:
        samples, rate = audio.read_wav(bytes(data))
    except (ValueError, ArithmeticError, IndexError) as e:
        raise HTTPException(422, f"Could not read the recording: {e}")
    if not len(samples) or audio.analyse(samples, rate)["silent"]:
        raise HTTPException(422, "The recording is silent. Check that the right microphone is selected.")
    con = store.connect()
    budget = open_run(con)
    ears = client("asr")
    try:
        budget.reserve("asr", len(samples) / rate)
    except BudgetExceeded as e:
        raise HTTPException(402, f"Credit guard: {e}")
    rec = uuid.uuid4().hex
    folder = config.DATA / RECORDINGS
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{rec}.wav"
    path.write_bytes(data)
    try:
        text = await ears.transcribe(path, code, None)
    except Exception as e:
        raise HTTPException(502, f"Saaras could not transcribe this: {type(e).__name__}: {e}")
    return dict(recording_id=rec, text=text.strip())


def split_script(text, limit=config.CHAR_LIMIT):
    """Split between sentences and repeat the opening emotion tag, as the docs advise."""
    lead = re.match(rf"\s*<(?:{'|'.join(suites.EMOTIONS)})>", text)
    tag = lead.group().strip() if lead else ""
    parts, current = [], ""
    for s in re.split(r"(?<=[.!?।])\s+", text[lead.end():].strip() if lead else text.strip()):
        if current and len(tag) + len(current) + 1 + len(s) > limit:
            parts.append(tag + current)
            current = s
        else:
            current = f"{current} {s}".strip()
    return parts + [tag + current]


def decode(data, codec):
    """Other codecs become WAV, so they can be measured, transcribed and played."""
    if codec in (None, "wav"):
        return data
    if not shutil.which("ffmpeg"):
        raise ValueError(f"install ffmpeg to read {codec} audio")
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-c:a", "pcm_s16le", "-f", "wav", "pipe:1"],
                       input=data, capture_output=True, timeout=60)
    if p.returncode or not p.stdout:
        raise ValueError(f"could not decode the {codec} audio")
    return p.stdout


def as_prompt(body, case):
    """Keep a case's own checks only while its text is unchanged."""
    if case and body.text == case["text"]:
        return case
    base = dict(case) if case else dict(id="free-test", name="Free test", category="custom", basis="undocumented",
                                        docs="", look="", note="")
    base.pop("expect_warning", None)
    numbers = dict.fromkeys(n for n in evaluate.text.tokens(suites.strip_tags(body.text)) if n.isdigit() and len(n) >= 4)
    return base | dict(text=body.text, references=[suites.strip_tags(body.text)], forbidden=[], expect_status=None,
                       listen=True, entities=[dict(name=n, accept=[n]) for n in numbers])


@router.post("/api/live/send")
async def send(body: Send):
    code = language(body.lang)
    if not body.text.strip():
        raise HTTPException(422, "The text is empty")
    con = store.connect()
    case = next((c for c in cases.load(con)[1] if c["id"] == body.case_id), None)
    if body.case_id and not case:
        raise HTTPException(404, "No such test case")
    settings = body.settings.model_dump(exclude_none=True)
    if case and case.get("needs_dict") and not settings.get("dict_id"):
        raise HTTPException(422, "This case needs a dict_id. Add it under Settings.")
    speaker = body.speaker.strip()
    if "<lust>" in body.text.lower() and "kids" in speaker:
        raise HTTPException(422, "The lust tag cannot be used with a kids' voice.")
    if body.recording_id and not (config.DATA / RECORDINGS / f"{body.recording_id}.wav").is_file():
        raise HTTPException(404, "Recording not found. Record again.")

    texts = split_script(body.text) if case and case.get("split") else [body.text]
    if len(texts) > MAX_REQUESTS:
        raise HTTPException(422, "This script is too long to split")
    payloads = [dict(text=t, language_code=code, model=config.MODEL, **({"speaker": speaker} if speaker else {}), **settings)
                for t in texts]
    prompt = as_prompt(body, case) | dict(lang=body.lang)
    budget, voice = open_run(con), client("tts")
    try:
        budget.check(sum(budget.tts_cost(len(t)) for t in texts))
    except BudgetExceeded as e:
        raise HTTPException(402, f"Credit guard: {e}")

    clips, attempts, warnings, total = [], 0, [], 0
    for payload in payloads:
        try:
            res, tries = await engine._attempts(voice, dict(payload=payload, transport=body.transport, take=1), budget)
        except BudgetExceeded as e:
            raise HTTPException(402, f"Credit guard: {e}")
        attempts += tries
        total += res.total_ms
        warnings += res.warnings
        if res.audio:
            try:
                res.audio = await asyncio.to_thread(decode, res.audio, settings.get("output_audio_codec"))
            except (ValueError, subprocess.TimeoutExpired) as e:
                res.audio, res.error = None, str(e)
        clips.append(res)
        if not res.audio:
            break
    res = clips[-1]
    if len(clips) > 1 and res.audio:
        decoded = [audio.read_wav(c.audio) for c in clips]
        res = Synth(200, to_wav(np.concatenate([s for s, _ in decoded]), decoded[0][1]), request_id=", ".join(c.request_id or "" for c in clips))
    res.total_ms, res.warnings = total, warnings

    folder = config.AUDIO_DIR / run_id()
    folder.mkdir(parents=True, exist_ok=True)
    shown = speaker or "(default voice)"
    take = 1 + con.execute("SELECT COUNT(*) FROM results WHERE run_id=? AND prompt_id=? AND speaker=? AND transport=?",
                           [run_id(), prompt["id"], shown, body.transport]).fetchone()[0]
    record = payloads[0] if len(payloads) == 1 else dict(requests=payloads)
    row_id = engine.save(con, run_id(), folder, dict(
        prompt=prompt, payload=payloads[0] | dict(speaker=shown), transport=body.transport, take=take,
        clip_id=uuid.uuid4().hex[:16]), res, attempts, record=record, source="dashboard",
        recording_path=f"{RECORDINGS}/{body.recording_id}.wav" if body.recording_id else None)
    try:
        await asyncio.gather(evaluate.evaluate_run(con, run_id(), client("asr"), budget, only=row_id),
                             second_opinion(con, row_id, budget))
    except BudgetExceeded as e:
        # The clip is paid for and saved, so a person can still judge it.
        store.update(con, "results", row_id, dict(outcome="listen", asr_error=f"Credit guard: {e}"))
    return result(con, row_id)


async def second_opinion(con, row_id, budget):
    """Word-for-word transcript. The scoring mode tidies numbers, which can hide a misreading."""
    row = con.execute("SELECT audio_path, duration_s, language_code FROM results WHERE id=?", [row_id]).fetchone()
    if not row["duration_s"]:
        return
    try:
        budget.reserve("asr", row["duration_s"])
        heard = await client("verbatim").transcribe(config.DATA / row["audio_path"], row["language_code"], None)
    except Exception:
        return  # optional: the main check reports its own errors
    store.update(con, "results", row_id, dict(verbatim=heard))


def result(con, row_id):
    row = store.decode(con.execute("SELECT * FROM results WHERE id=?", [row_id]).fetchone())
    row.pop("mock_spoken")
    return row


@router.get("/api/results/{result_id}/recording")
def recording(result_id: int):
    row = store.connect().execute("SELECT recording_path FROM results WHERE id=?", [result_id]).fetchone()
    path = config.DATA / row["recording_path"] if row and row["recording_path"] else None
    if not path or not path.is_file():
        raise HTTPException(404, "No recording")
    return FileResponse(path, media_type="audio/wav")


@router.post("/api/results/{result_id}/final")
def final(result_id: int, body: Final):
    con = store.connect()
    row = con.execute("SELECT source, outcome, findings_json FROM results WHERE id=?", [result_id]).fetchone()
    if not row:
        raise HTTPException(404, "No such result")
    if row["source"] != "dashboard":
        raise HTTPException(409, "Only live dashboard tests take a final verdict")
    findings = json.loads(row["findings_json"] or "[]")
    if not body.passed:
        findings.insert(0, dict(severity=body.severity, code="human", detail=body.note.strip() or "Did not match when compared by ear"))
    # The WHERE clause makes the first verdict win, even if two arrive together.
    cur = con.execute("UPDATE results SET outcome=?, severity=?, verdict=?, findings_json=? "
                      "WHERE id=? AND outcome='listen' AND verdict='unreviewed'",
                      ["pass" if body.passed else "fail", None if body.passed else body.severity,
                       "rejected" if body.passed else "confirmed", store.dumps(findings), result_id])
    con.commit()
    if not cur.rowcount:
        raise HTTPException(409, "This test already has a final result")
    return result(con, result_id)
