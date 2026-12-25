"""python -m runner [run|evaluate RUN_ID] ..."""
import argparse
import asyncio

import config
from db import store
from evaluator import asr, evaluate
from runner import engine, suites
from runner.budget import Budget, BudgetExceeded
from runner.clients import MockTTS, SarvamTTS


def main():
    ap = argparse.ArgumentParser(prog="python -m runner")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="synthesize and score clips (mock unless --live)")
    r.add_argument("--live", action="store_true", help="spend real credits")
    r.add_argument("--dry-run", action="store_true", help="print the plan and cost; send nothing")
    r.add_argument("--max-credits", type=float, default=100)
    r.add_argument("--category", action="append")
    r.add_argument("--prompt", action="append")
    r.add_argument("--takes", type=int, default=1)
    r.add_argument("--all-speakers", action="store_true")
    r.add_argument("--transport", choices=["rest", "stream"], default="rest")
    r.add_argument("--model", default=config.MODEL, help="name another model for a control run")
    r.add_argument("--pace", type=float, default=1.0)
    r.add_argument("--temperature", type=float, help="documented as having no effect")
    r.add_argument("--concurrency", type=int, default=3)
    e = sub.add_parser("evaluate", help="re-score a run without new TTS requests")
    e.add_argument("run_id")
    e.add_argument("--asr", choices=["saaras", "whisper"], help="transcribe again (saaras spends credits)")
    e.add_argument("--max-credits", type=float, default=100, help="cap for this run, including what it already spent")
    args = ap.parse_args()

    if args.cmd == "evaluate":
        con = store.connect()
        if not con.execute("SELECT 1 FROM runs WHERE id=?", [args.run_id]).fetchone():
            raise SystemExit(f"No run {args.run_id}")
        run = con.execute("SELECT mode, model FROM runs WHERE id=?", [args.run_id]).fetchone()
        if args.asr and run["mode"] == "mock":
            raise SystemExit("Mock clips are beeps; there is nothing to transcribe.")
        budget = Budget(con, args.run_id, run["mode"], args.max_credits, run["model"])
        try:
            asyncio.run(evaluate.evaluate_run(con, args.run_id, asr.get(args.asr) if args.asr else None, budget))
        except BudgetExceeded as err:
            raise SystemExit(f"Stopped by the credit guard: {err}")
        print("Re-scored", args.run_id)
        return

    try:
        prompts = suites.load(args.category, args.prompt)
    except ValueError as err:
        raise SystemExit(str(err))
    jobs = engine.make_jobs(prompts, args.transport, args.takes, args.all_speakers, args.model, args.pace, args.temperature)
    if not jobs:
        raise SystemExit("Nothing to run.")
    mode = "live" if args.live else "mock"
    budget = Budget(store.connect(), "plan", mode, args.max_credits, args.model)
    chars = sum(len(j["payload"]["text"]) for j in jobs)
    print(f"{mode}: {len(jobs)} clips, {chars:,} characters, about {engine.estimate(jobs, budget):.2f} credits "
          f"(cap {args.max_credits:g})")
    if args.dry_run:
        for j in jobs:
            print(f"  {j['clip_id']}  {j['prompt']['id']:<26} {j['payload']['speaker']:<24} take {j['take']}  {len(j['payload']['text'])} chars")
        return
    if args.live and config.ASR_PROVIDER == "mock":
        raise SystemExit("Set ASR_PROVIDER=saaras or whisper in .env for live runs.")
    client = SarvamTTS() if args.live else MockTTS(prompts)
    ears = asr.get(config.ASR_PROVIDER if args.live else "mock")
    try:
        run_id, spent = asyncio.run(engine.execute(client, ears, jobs, mode, args.max_credits, args.concurrency))
    except BudgetExceeded as err:
        raise SystemExit(f"Refused before sending anything: {err}")
    counts = {}
    for row in store.results(store.connect(), run_id):
        label = row["severity"] or row["outcome"]
        counts[label] = counts.get(label, 0) + 1
    print(f"Run {run_id}: {counts}; {spent:.2f} {'simulated ' if mode == 'mock' else ''}credits")


if __name__ == "__main__":
    main()
