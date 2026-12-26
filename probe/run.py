"""The wide test: many kinds of text, all 11 languages, several takes. Then 30 fresh takes of everything suspicious.

    python -m probe.run get                 download the public sentences
    python -m probe.run screen 4 350        four takes of every prompt, at most 350 credits in total for this test
    python -m probe.run confirm 30 30 550   thirty fresh takes of the 30 worst prompts
    python -m probe.run chapter 550         one long reading in every language, cut into requests
    python -m probe.run recheck 550         ask again about transcripts the readers could not agree on
    python -m probe.run second              Whisper listens to the suspects as well, see second.py
    python -m probe.run compare 550         and its transcripts are compared with the script too
    python -m probe.run mark                work out the flags again, for example after changing a limit

A second run only fills the gaps. The takes of "confirm" are new, so a prompt that was only unlucky gets a fair second chance.
"""
import asyncio
import random
import sys
import uuid
from collections import defaultdict
from statistics import median

import config
from chupke import engine
from db import store
from evaluator import audio
from probe import judge, prompts
from runner.budget import BudgetExceeded
from runner.clients import to_wav
from runner.suites import CODES


def db():
    con = store.connect()
    con.executescript((config.ROOT / "probe" / "schema.sql").read_text())
    return con


class Runner:
    def __init__(self, cap):
        self.con, self.studio = db(), engine.Studio("probe", cap)
        self.gate, self.stop, self.done = asyncio.Semaphore(3), None, 0
        self.reader = judge.Reader(self.con, self.studio.budget(self.con))

    async def close(self):
        await self.reader.close()
        await self.studio.close()

    async def clip(self, p, stage):
        """Make one clip and save it. Flags that need other clips are added at the end."""
        cid, lang = uuid.uuid4().hex, p["lang"]
        payload = dict(text=p["script"], language_code=CODES[lang], model=config.MODEL, speaker=p["voice"], pace=1.0)
        async with self.gate:
            if self.stop:
                return
            r = await self.studio.speak(self.con, "sarvam", payload, None, cid)
            if r.status in (0, 401, 402, 403, 429, 503, 504):
                print(p["id"], engine.why(r), flush=True)  # says nothing about the voice, so it is not saved
                if r.status in (401, 402, 403):
                    self.stop = engine.why(r)
                return
            row = dict(id=cid, stage=stage, prompt=p["id"], cat=p["cat"], lang=lang, voice=p["voice"], model=config.MODEL, script=p["script"], want=p["want"], status=r.status,
                       error=r.error, request_id=r.request_id, warnings_json=store.dumps(r.warnings), total_ms=r.total_ms)
            facts = problems = None
            if r.status == 200 and r.audio:
                samples, rate = audio.read_wav(r.audio)
                seconds, words, heard, note = len(samples) / rate, None, None, None
                try:
                    if seconds <= 29:
                        heard, words = await self.studio.transcribe(self.con, "sarvam", to_wav(samples, rate), seconds, lang, None)
                    else:  # Saaras takes 30 seconds at most
                        from evaluator.asr import split
                        heard, words, at = [], [], 0.0
                        for piece in split(samples, rate):
                            t, w = await self.studio.transcribe(self.con, "sarvam", to_wav(piece, rate), len(piece) / rate, lang, None)
                            heard.append(t)
                            words += [x | dict(start=x["start"] + at, end=x["end"] + at) for x in w or []]
                            at += len(piece) / rate
                        heard = " ".join(heard)
                except RuntimeError as e:
                    note = str(e)
                path = config.DATA / "probe-clips" / f"{cid}.wav"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(r.audio)
                facts = judge.signal(samples, rate, words) | dict(pace=seconds / max(1, len(p["want"])), note=note)
                row |= dict(audio_path=str(path.relative_to(config.DATA)), duration_s=seconds, transcript=heard)
                if p["count"] and heard is not None:
                    facts["heard_times"] = judge.repeats(p["count"], heard)[0]
        if facts and facts.get("heard_times") is None and row.get("transcript") is not None and p["want"].strip() and p["cat"] != "length":
            problems = await self.reader.compare(p["want"], row["transcript"])
            facts["problems"] = problems
        row["facts_json"] = store.dumps(facts)
        store.insert(self.con, "probe_clips", row)

    async def many(self, jobs):
        random.Random(3).shuffle(jobs)  # takes of one prompt are spread over the whole run

        queue = asyncio.Queue()
        for j in jobs:
            queue.put_nowait(j)

        async def worker():
            while not queue.empty() and not self.stop:
                p, stage = queue.get_nowait()
                try:
                    await self.clip(p, stage)
                except BudgetExceeded as e:
                    self.stop = str(e)
                except (engine.Problem, ValueError) as e:
                    print(p["id"], e, flush=True)
                self.done += 1
                if self.done % 100 == 0:
                    print(f"{self.done} of {len(jobs)}", flush=True)
        await asyncio.gather(*(worker() for _ in range(12)))  # the voice and the transcriber still get three at a time
        mark(self.con)
        spent = self.con.execute("SELECT COALESCE(SUM(credits),0) FROM credit_ledger WHERE run_id='probe'").fetchone()[0]
        print(f"Finished. {self.done} of {len(jobs)}. {spent:.1f} credits so far." + (f" Stopped: {self.stop}" if self.stop else ""))


def mark(con):
    """Works out the flags again from what was saved, so a changed limit needs no new clips."""
    by = {p["id"]: p for p in prompts.every()}
    rows = [store.decode(r) for r in con.execute("SELECT * FROM probe_clips WHERE stage IN ('screen','confirm')")]
    pace = defaultdict(list)
    for r in rows:
        if r["facts"] and r["cat"] == "clean":
            pace[r["lang"], r["voice"]].append(r["facts"]["pace"])
    for r in rows:
        p = by.get(r["prompt"])
        if not p:
            continue
        f = r["facts"]
        usual = median(pace[r["lang"], r["voice"]]) if f and pace[r["lang"], r["voice"]] and r["cat"] in ("clean", "hidden characters", "tags", "repeats") else None
        out = judge.flags(p, r["status"], f or dict(silent=True), f and f.get("problems"), usual)
        con.execute("UPDATE probe_clips SET flags_json=? WHERE id=?", [store.dumps(out), r["id"]])
    con.commit()


async def recheck(runner):
    """Transcripts without a verdict. Sarvam's reader sometimes thinks until it runs out of room, so this time it answers straight away."""
    rows = [store.decode(r) for r in runner.con.execute("SELECT * FROM probe_clips WHERE transcript IS NOT NULL AND cat != 'length' AND stage IN ('screen','confirm')")]
    rows = [r for r in rows if r["facts"].get("problems") is None and r["facts"].get("heard_times") is None]
    quick, gate = dict(reasoning_effort="none"), asyncio.Semaphore(8)

    async def one(r):
        async with gate:
            first = await runner.reader.ask("gemma4", r["want"], r["transcript"])
            out = first if not first else await runner.reader.ask("sarvam-105b", r["want"], r["transcript"], quick)
        if out is not None:
            runner.con.execute("UPDATE probe_clips SET facts_json=? WHERE id=?", [store.dumps(r["facts"] | dict(problems=out)), r["id"]])
            runner.con.commit()
    await asyncio.gather(*(one(r) for r in rows))
    mark(runner.con)
    print(len(rows), "asked again")


def screen(con, takes):
    have = {r[0]: r[1] for r in con.execute("SELECT prompt, COUNT(*) FROM probe_clips WHERE stage='screen' GROUP BY 1")}
    return [(p, "screen") for p in prompts.every() for _ in range(takes - have.get(p["id"], 0))]


def suspects(con, most):
    """Prompts with at least one flagged take, worst first."""
    rate = defaultdict(list)
    for r in con.execute("SELECT prompt, cat, flags_json FROM probe_clips WHERE stage='screen'"):
        rate[r["prompt"]].append(r["flags_json"] not in ("[]", None))
    bad = [(sum(v) / len(v), k) for k, v in rate.items() if any(v) and not k.startswith("length/")]
    return [k for _, k in sorted(bad, key=lambda x: (-x[0], x[1]))][:most]


def confirm(con, takes, most):
    by = {p["id"]: p for p in prompts.every()}
    have = {r[0]: r[1] for r in con.execute("SELECT prompt, COUNT(*) FROM probe_clips WHERE stage='confirm' GROUP BY 1")}
    chosen = list(have) or suspects(con, most)  # the choice is made once
    return [(by[k], "confirm") for k in chosen for _ in range(takes - have.get(k, 0))]


async def main(what, *args):
    if what == "get":
        print(prompts.get(), "sentences")
        return
    run = Runner(float(args[-1]))
    try:
        if what == "chapter":
            from probe import chapter
            await chapter.run(run)
        elif what == "recheck":
            await recheck(run)
        elif what == "compare":
            from probe import second
            await second.compare(run)
        else:
            await run.many(screen(run.con, int(args[0])) if what == "screen" else confirm(run.con, int(args[0]), int(args[1])))
    finally:
        await run.close()


if __name__ == "__main__":
    if sys.argv[1:2] == ["second"]:
        from probe import second
        second.run()
    elif sys.argv[1:2] == ["mark"]:
        mark(db())
    else:
        asyncio.run(main(*sys.argv[1:]))
