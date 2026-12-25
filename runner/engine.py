"""Plan a run, synthesize every clip, store the evidence, then evaluate it."""
import asyncio
import hashlib
import statistics
import uuid
from datetime import datetime, timezone

import config
from db import store
from evaluator import audio, evaluate
from runner import suites
from runner.budget import Budget, BudgetExceeded

RETRYABLE = {429, 503, 504}
MAX_ATTEMPTS = 3
FATAL = {401, 402, 403, 422}  # key, credits or access: every later request would fail too


def make_jobs(prompts, transport="rest", takes=1, all_speakers=False, model=None, pace=1.0, temperature=None):
    jobs, voices = [], suites.speakers()
    for p in prompts:
        names = voices[p["lang"]]
        # Fixed-status checks do not depend on the voice, so one request is enough.
        single = p["expect_status"] != 200
        for speaker in names if all_speakers and not single else names[:1]:
            for take in range(1, (1 if single else takes) + 1):
                payload = dict(text=p["text"], language_code=suites.CODES[p["lang"]],
                               model=model or config.MODEL, speaker=speaker, pace=pace)
                if temperature is not None:
                    payload["temperature"] = temperature
                key = store.dumps([sorted(payload.items()), transport, take])
                jobs.append(dict(prompt=p, payload=payload, transport=transport, take=take,
                                 clip_id=hashlib.sha256(key.encode()).hexdigest()[:16]))
    return jobs


def estimate(jobs, budget):
    """First attempts only. ASR length is guessed at 10 characters a second."""
    tts = sum(budget.tts_cost(len(j["payload"]["text"])) for j in jobs)
    asr = sum(budget.asr_cost(len(j["payload"]["text"]) / 10) for j in jobs if j["prompt"]["expect_status"] == 200)
    return tts + asr


async def _attempts(client, job, budget):
    for attempt in range(1, MAX_ATTEMPTS + 1):
        budget.reserve("tts", len(job["payload"]["text"]))
        res = await client.synthesize(job["payload"], job["transport"], job["take"])
        if res.status not in RETRYABLE or attempt == MAX_ATTEMPTS:
            return res, attempt
        await asyncio.sleep(res.retry_after if res.retry_after is not None else 2 ** attempt)


async def execute(client, asr, jobs, mode, max_credits, concurrency=3, log=print):
    con = store.connect()
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    budget = Budget(con, run_id, mode, max_credits, jobs[0]["payload"]["model"])
    need = estimate(jobs, budget)
    budget.check(need)
    store.insert(con, "runs", dict(
        id=run_id, created_at=datetime.now(timezone.utc).isoformat(), mode=mode,
        model=jobs[0]["payload"]["model"], asr_provider=asr.name, status="running", max_credits=max_credits,
        config_json=store.dumps(dict(jobs=len(jobs), estimate=need, tts_rate=budget.tts_rate, asr_rate=budget.asr_rate))))
    folder = config.AUDIO_DIR / run_id
    folder.mkdir(parents=True)
    gate, stopped = asyncio.Semaphore(concurrency), asyncio.Event()

    async def one(job):
        async with gate:
            if stopped.is_set():
                return
            try:
                res, attempts = await _attempts(client, job, budget)
            except BudgetExceeded as e:
                stopped.set()
                log(f"Stopped by the credit guard: {e}")
                return
            save(con, run_id, folder, job, res, attempts)
            if res.status in FATAL and not stopped.is_set():
                stopped.set()
                log(f"Stopped: HTTP {res.status}: {res.error}")

    await asyncio.gather(*(one(j) for j in jobs))
    try:
        await evaluate.evaluate_run(con, run_id, asr, budget)
    except BudgetExceeded as e:
        stopped.set()
        log(f"Transcription stopped by the credit guard: {e}")
    con.execute("UPDATE runs SET status=? WHERE id=?", ["stopped" if stopped.is_set() else "done", run_id])
    con.commit()
    return run_id, budget.spent()[0]


def save(con, run_id, folder, job, res, attempts, record=None, **extra):
    p, body = job["prompt"], job["payload"]
    path, seconds, bad = None, None, None
    if res.audio:
        path = folder / f"{job['clip_id']}.wav"
        path.write_bytes(res.audio)
        try:
            samples, rate = audio.read_wav(res.audio)
            seconds = len(samples) / rate
        except ValueError as e:
            bad = f"unreadable audio: {e}"
    gaps = [b - a for a, b in zip(res.chunk_ms, res.chunk_ms[1:])]
    return store.insert(con, "results", dict(
        run_id=run_id, clip_id=job["clip_id"], prompt_id=p["id"], category=p["category"], lang=p["lang"],
        speaker=body["speaker"], language_code=body["language_code"], transport=job["transport"], take=job["take"],
        pace=body.get("pace"), temperature=body.get("temperature"),
        prompt_json=store.dumps(p), payload_json=store.dumps(record or body),
        http_status=res.status, attempts=attempts, request_id=res.request_id, error=res.error or bad,
        warnings_json=store.dumps(res.warnings),
        ttfa_ms=res.chunk_ms[0] if res.chunk_ms else None, total_ms=res.total_ms,
        rtf=res.total_ms / 1000 / seconds if seconds else None,
        jitter_ms=statistics.pstdev(gaps) if len(gaps) > 1 else None, max_gap_ms=max(gaps, default=None),
        audio_path=str(path.relative_to(config.DATA)) if path else None, duration_s=seconds,
        mock_spoken=res.mock_spoken, **extra))
