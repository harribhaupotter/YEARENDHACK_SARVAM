"""Runs the lab tests one after another in the background and stores every clip."""
import asyncio
import json
import re
import uuid
from datetime import datetime, timezone

import numpy as np

import config
from db import store
from evaluator import asr
from lab import net, tests
from runner import suites
from runner.budget import Budget, BudgetExceeded
from runner.clients import to_wav

FATAL = {401, 402, 403, 422}
RETRY = {0, 429, 500, 503, 504}
SCHEMA = """
CREATE TABLE IF NOT EXISTS lab_runs (id TEXT PRIMARY KEY, test TEXT NOT NULL, created_at TEXT NOT NULL, model TEXT NOT NULL,
  status TEXT NOT NULL, note TEXT, planned INTEGER NOT NULL DEFAULT 0, body_json TEXT NOT NULL, verdict TEXT, headline TEXT);
CREATE TABLE IF NOT EXISTS lab_clips (id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, clip_json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS lab_clips_run ON lab_clips(run_id);
CREATE TABLE IF NOT EXISTS lab_guesses (clip_id INTEGER NOT NULL, run_id TEXT NOT NULL, guess TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lab_inputs (id TEXT PRIMARY KEY, test TEXT NOT NULL, input_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS arena_rounds (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, round_json TEXT NOT NULL,
  choice TEXT, reasons_json TEXT, voter TEXT);
"""
_net = _ears = _exact = _worker = None
_stop = set()


def connect():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def tools():
    """The network, the scoring transcriber, and a word-for-word one for second opinions."""
    global _net, _ears, _exact
    if _net is None:
        _net, _ears, _exact = net.Net(), asr.SaarasASR(), asr.SaarasASR("verbatim")
    return _net, _ears, _exact


async def close():
    global _net, _ears, _exact, _worker
    if _worker:
        _worker.cancel()
        await asyncio.gather(_worker, return_exceptions=True)
    if _net:
        await _net.close()
        await _ears.close()
        await _exact.close()
    _net = _ears = _exact = _worker = None


def recover():
    """Runs left over from a server that stopped."""
    con = connect()
    con.execute("UPDATE lab_runs SET status='stopped', note='The server was restarted' WHERE status IN ('queued','running')")
    con.commit()


def enqueue(test_id, body):
    """Validate, save and queue. Tests never overlap, so one cannot spoil another's timings."""
    global _worker
    test = tests.BY_ID[test_id]
    body = body | dict(params=tests.settings(test, body["params"], "params"), limits=tests.settings(test, body["limits"], "limits"))
    planned = sum(len(s["jobs"]) for s in tests.plan(test_id, body, body["params"]))
    if planned > 5000:
        raise ValueError(f"That is {planned} requests. Keep one run under 5,000.")
    run_id = f"lab-{test_id}-" + datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    con = connect()
    store.insert(con, "lab_runs", dict(id=run_id, test=test_id, created_at=datetime.now(timezone.utc).isoformat(), model=body["model"],
                                       status="queued", planned=planned, body_json=store.dumps(body)))
    if _worker is None or _worker.done():
        _worker = asyncio.create_task(work())
    return run_id


def stop(run_id):
    con = connect()
    con.execute("UPDATE lab_runs SET status='stopped', note='Stopped by you' WHERE id=? AND status='queued'", [run_id])
    con.commit()
    if con.execute("SELECT 1 FROM lab_runs WHERE id=? AND status='running'", [run_id]).fetchone():
        _stop.add(run_id)


async def work():
    con = connect()
    while row := con.execute("SELECT * FROM lab_runs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone():
        run_id = row["id"]
        store.update(con, "lab_runs", run_id, dict(status="running"))
        try:
            note = await run(con, run_id, row["test"], json.loads(row["body_json"]))
            state = "stopped" if note else "done"
        except asyncio.CancelledError:
            raise
        except (Exception, SystemExit) as e:  # one bad run must not block the queue
            state, note = "stopped", f"{type(e).__name__}: {e}"
        _stop.discard(run_id)
        s = summary(con, run_id)
        store.update(con, "lab_runs", run_id, dict(status=state, note=note, verdict=s["verdict"], headline=s["headline"]))


async def run(con, run_id, test_id, body):
    """Returns why it stopped early, or None."""
    p, lim = body["params"], body["limits"]
    http, ears, exact = tools()
    budget = Budget(con, run_id, "live", config.TOTAL_BUDGET, body["model"])
    folder = config.AUDIO_DIR / run_id
    folder.mkdir(parents=True, exist_ok=True)
    state = dict(note=None, full=None)
    hearing = asyncio.Semaphore(6)
    clock = asyncio.get_running_loop().time

    def payload(job):
        codec = job.get("codec", "wav")
        out = dict(text=job["text"], language_code=suites.CODES[job["lang"]], model=body["model"], speaker=job["speaker"], output_audio_codec=codec, **job["extra"])
        if job.get("rate"):
            out["speech_sample_rate"] = job["rate"]
        return out

    async def request(job, **kw):
        sent, began = payload(job), clock()
        for attempt in range(1, (3 if job.get("retry", True) else 1) + 1):
            budget.reserve("tts", len(job["text"]))
            res = await http.fetch(sent, job["transport"], **kw)
            if res["status"] not in RETRY or not job.get("retry", True) or attempt == 3:
                break
            await asyncio.sleep(res["retry_after"] or 2 ** attempt)
        # The wait includes every retry, because that is what a user sits through.
        return sent, res, dict(attempts=attempt, wait_ms=(clock() - began) * 1000, began=began, ended=clock())

    async def synth(job):
        kw = dict(job.get("net") or {})
        if job.get("cut"):
            if not state["full"]:
                raise RuntimeError("No complete stream to compare with")
            kw["cut_bytes"] = max(100, int(state["full"][0] * job["cut"] / 100))
        sent, res, facts = await request(job, **kw)
        if res["status"] in FATAL and not state["note"]:
            state["note"] = f"HTTP {res['status']}: {res['error']}"
        second = await request({k: v for k, v in job.items() if k != "cut"}) if job.get("cut") and res["status"] == 200 else None
        return job, sent, res, facts, second

    async def measure(job, sent, res, facts, second):
        codec, rate = job.get("codec", "wav"), job.get("rate", 8000)
        chunks = res["chunks"]
        clip = dict(n=job["n"], group=job["group"], text=job["text"], lang=job["lang"], speaker=job["speaker"], transport=job["transport"], status=res["status"],
                    error=res["error"], warnings=res["warnings"], request_id=res["request_id"], total_ms=res["total_ms"], first_ms=None, payload=sent,
                    heard=None, duration_s=None, silent=True, wer=None, cut_pct=job.get("cut"), part=job.get("part"), reading=job.get("reading"),
                    **facts, **{k: v for k, v in (job.get("net") or {}).items()})
        path = None
        if res["status"] == 200:
            try:
                samples, rate = await asyncio.to_thread(net.decode, res["data"], codec, rate)
                seconds = len(samples) / rate
                clip.update(duration_s=seconds, **await asyncio.to_thread(net.sound, samples, rate))
                clip["pace"] = len("".join(tests.words.tokens(suites.strip_tags(job["text"])))) / clip["speech_s"] if clip["speech_s"] else None
                path = folder / f"{uuid.uuid4().hex[:12]}.wav"
                path.write_bytes(to_wav(samples, rate))
                clip["audio"] = str(path.relative_to(config.DATA))
            except Exception as e:
                clip["decode_error"] = f"Audio could not be read: {e}"
        if clip["duration_s"] and chunks:
            header = 44 if codec == "wav" else 0
            size, seen = sum(n for _, n in chunks), 0
            for ms, n in chunks:
                seen += n
                if seen > header:
                    clip["first_ms"] = ms
                    break
            clip["needs_kbps"] = (size - header) * 8 / clip["duration_s"] / 1000
            clip.update(net.playback(chunks, clip["duration_s"], header, p.get("prebuffer", 200) / 1000))
            if test_id == "cut" and not job.get("cut"):
                state["full"] = (size, clip["duration_s"])
        if job.get("cut") and res["status"] == 200:
            declared = int.from_bytes(res["data"][40:44], "little") if codec == "wav" and res["data"][36:40] == b"data" else None
            clip["looks_complete"] = clip["duration_s"] is not None and declared in (None, 0, 0xFFFFFFFF)
            again = second[1]
            try:
                samples, r = await asyncio.to_thread(net.decode, again["data"], codec)
                clip["retry_ok"] = again["status"] == 200 and len(samples) / r > 0.7 * state["full"][1]
            except Exception:
                clip["retry_ok"] = False
        if path and not clip["silent"]:
            try:
                budget.reserve("asr", clip["duration_s"])
                async with hearing:
                    clip["heard"] = await ears.transcribe(path, suites.CODES[job["lang"]], None)
                clip.update(tests.transcript_facts(job.get("ref") or job["text"], clip["heard"], job["text"]))
                if clip["wrong_numbers"]:
                    budget.reserve("asr", clip["duration_s"])
                    async with hearing:
                        clip["second"] = await exact.transcribe(path, suites.CODES[job["lang"]], None)
                    clip["second_wrong"] = tests.misread(job.get("ref") or job["text"], clip["second"])
            except BudgetExceeded:
                raise
            except Exception as e:
                clip["asr_error"] = f"{type(e).__name__}: {e}"
        clip["broken"], clip["check"] = tests.judge(test_id, job, clip, lim)
        store.insert(con, "lab_clips", dict(run_id=run_id, clip_json=store.dumps(clip)))
        return clip

    stages, n = tests.plan(test_id, body, p), 0
    for stage in stages:
        for job in stage["jobs"]:
            job["n"] = n = n + 1
    halted = lambda: run_id in _stop or state["note"]
    for stage in stages:
        gate, waiting = asyncio.Semaphore(stage["at_once"]), []

        async def one(job):
            async with gate:
                if halted():
                    return
                got = await synth(job)
            if stage.get("defer"):
                waiting.append(got)  # measured after the burst, so our own work does not slow it
                return
            clip = await measure(*got)
            if p.get("until_break") and clip["broken"] and not state["note"]:
                state["note"] = "Stopped at the first break, as asked"
        try:
            async with asyncio.TaskGroup() as group:
                for job in stage["jobs"]:
                    group.create_task(one(job))
            clips = await asyncio.gather(*(measure(*w) for w in waiting))
        except (ExceptionGroup, BudgetExceeded) as e:
            first = e.exceptions[0] if isinstance(e, ExceptionGroup) else e
            if isinstance(first, BudgetExceeded):
                return f"Credit guard: {first}"
            raise first
        if run_id in _stop:
            return "Stopped by you"
        if state["note"]:
            break
        if test_id == "load" and p["until_break"] and clips:
            so_far = tests.summarise("load", lim, p, load_clips(con, run_id))
            if so_far["headline"].startswith("First broke"):
                return None  # finding the breaking point is a finished test
    if test_id == "long":
        await asyncio.to_thread(join, con, run_id, folder)
    return None if state["note"] and state["note"].startswith("Stopped at the first") else state["note"]


def join(con, run_id, folder):
    """One file per reading, as an audiobook would be put together."""
    clips = load_clips(con, run_id)
    for reading in sorted({c["reading"] for c in clips}):
        parts = [store_read(c) for c in sorted(clips, key=lambda c: c["part"]) if c["reading"] == reading and c.get("audio")]
        if parts:
            (folder / f"joined-{reading}.wav").write_bytes(to_wav(np.concatenate([s for s, _ in parts]), parts[0][1]))


def store_read(clip):
    return net.audio.read_wav((config.DATA / clip["audio"]).read_bytes())


def load_clips(con, run_id):
    return [json.loads(r["clip_json"]) | dict(id=r["id"]) for r in con.execute("SELECT id, clip_json FROM lab_clips WHERE run_id=? ORDER BY id", [run_id])]


def summary(con, run_id):
    row = con.execute("SELECT * FROM lab_runs WHERE id=?", [run_id]).fetchone()
    body = json.loads(row["body_json"])
    guesses = [dict(g) for g in con.execute("SELECT clip_id, guess FROM lab_guesses WHERE run_id=?", [run_id])]
    first = con.execute("SELECT id FROM lab_runs WHERE test='drift' AND model=? AND status='done' AND created_at<? ORDER BY created_at LIMIT 1",
                        [row["model"], row["created_at"]]).fetchone() if row["test"] == "drift" else None
    return tests.summarise(row["test"], body["limits"], body["params"], load_clips(con, run_id), guesses, load_clips(con, first["id"]) if first else None)
