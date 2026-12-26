"""Another company's transcriber listens to the suspects, on this computer. Saaras and Whisper make different mistakes, so a
problem both of them hear is much more likely to be the voice. Whisper does not know Odia, and it is weak in several of our languages.

    uv run --no-project --with-requirements requirements.txt --with faster-whisper python -m probe.run second
"""
import asyncio
import sys
from collections import Counter

from db import store
from runner.suites import CODES

SKIP = {"odia"}
KINDS = {"words", "count"}
EACH = 3  # clips per text: enough to see if the two agree, and the computer is slow at this


def todo(con):
    rows = [store.decode(r) for r in con.execute("SELECT * FROM probe_clips WHERE second IS NULL AND audio_path IS NOT NULL AND stage IN ('screen','confirm') AND flags_json != '[]' ORDER BY stage, created_at")]
    left = Counter({r[0]: EACH - r[1] for r in con.execute("SELECT prompt, COUNT(*) FROM probe_clips WHERE second IS NOT NULL GROUP BY 1")})
    out, used = [], Counter()
    for r in rows:
        if r["lang"] not in SKIP and {f["kind"] for f in r["flags"]} & KINDS and used[r["prompt"]] < left.get(r["prompt"], EACH):
            used[r["prompt"]] += 1
            out.append(r)
    return sorted(out, key=lambda r: used[r["prompt"]] < 2)  # texts that failed more than once come first


def run(model="large-v3-turbo", most=None):
    from faster_whisper import WhisperModel

    import config
    from chupke.listen import resample
    from evaluator.audio import read_wav
    from probe.run import db
    con = db()
    rows = todo(con)[:most]
    print(len(rows), "suspects", flush=True)
    if not rows:
        return
    ear = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=12)  # leaves room for everything else on the computer
    for n, r in enumerate(rows, 1):
        parts, _ = ear.transcribe(resample(*read_wav((config.DATA / r["audio_path"]).read_bytes())).astype("float32"), language=CODES[r["lang"]][:2], condition_on_previous_text=False, beam_size=1, temperature=0)
        con.execute("UPDATE probe_clips SET second=? WHERE id=?", [" ".join(p.text.strip() for p in parts), r["id"]])
        con.commit()
        if n in (3, 10) or n % 20 == 0:
            print(n, "done", flush=True)


async def compare(runner):
    """Does Whisper's transcript show a problem too? Saved in the facts as "second": True, False or None."""
    from probe import judge, prompts
    by = {p["id"]: p for p in prompts.every()}
    rows = [store.decode(r) for r in runner.con.execute("SELECT * FROM probe_clips WHERE second IS NOT NULL")]
    gate = asyncio.Semaphore(8)

    async def one(r):
        if "second" in r["facts"]:
            return
        if by[r["prompt"]]["count"]:
            got, want = judge.repeats(by[r["prompt"]]["count"], r["second"])
            bad = abs(got - want) >= 2
        else:
            async with gate:
                p = await runner.reader.compare(r["want"], r["second"])
            bad = None if p is None else bool(p)
        runner.con.execute("UPDATE probe_clips SET facts_json=? WHERE id=?", [store.dumps(r["facts"] | dict(second=bad)), r["id"]])
        runner.con.commit()
    await asyncio.gather(*(one(r) for r in rows))
    print(len(rows), "compared")


if __name__ == "__main__":
    run(*sys.argv[1:2])
