"""Says every scene's right line several times in every language, so the report rests on more than a few games.

    python -m chupke.sweep 5      five clips of each line. A second run only fills the gaps

Clips are saved with source "sweep". Nothing is sent again after a slip: repeats are what the takes are for.
"""
import asyncio
import random
import sys

from chupke import engine, levels, play
from runner.budget import BudgetExceeded

CODE = "4715"


def jobs(takes):
    """What is still missing. Voices of a language take turns."""
    con = engine.db()
    try:
        have = {(r[0], r[1]): r[2] for r in con.execute("SELECT lang, level, COUNT(*) FROM chupke_turns WHERE source='sweep' AND mode='sarvam' GROUP BY 1,2")}
    finally:
        con.close()
    return [(lang, level, list(engine.CAST["sarvam"][lang])[n % len(engine.CAST["sarvam"][lang])])
            for lang in levels.LINES for level in (x["id"] for x in levels.LEVELS) for n in range(have.get((lang, level), 0), takes)]


async def run(takes):
    todo, failed, gate = jobs(takes), [], asyncio.Semaphore(3)
    random.shuffle(todo)  # a slow minute at Sarvam cannot favour one language
    done = 0

    async def one(lang, level, voice):
        nonlocal done
        code = CODE if level == "code" else None
        text, pace = play.script(lang, level, 0, code)
        async with gate:
            if any(isinstance(e, BudgetExceeded) for e in failed):
                return
            try:
                await engine.studio.turn("sarvam", level, text, code, voice, lang, pace, 1, source="sweep", retest=False)
            except (engine.Problem, BudgetExceeded, ValueError) as e:
                failed.append(e)
                print(f"{lang} {level} {voice}: {e}", flush=True)
        done += 1
        if done % 20 == 0:
            print(f"{done} of {len(todo)}", flush=True)
    try:
        await asyncio.gather(*(one(*j) for j in todo))
    finally:
        await engine.studio.close()
    print(f"Finished. {len(todo) - len(failed)} clips, {len(failed)} not made.")


if __name__ == "__main__":
    asyncio.run(run(int(sys.argv[1]) if len(sys.argv) > 1 else 3))
