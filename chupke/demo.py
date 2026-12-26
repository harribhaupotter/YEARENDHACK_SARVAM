"""A recorded version of the game that anyone can open from a link: no key, no install, no credits.

    python -m chupke.demo record        makes the clips that are still missing (this spends credits)
    python -m chupke.demo build FOLDER  writes the website

Every clip is a real Sarvam answer with its real verdict, slips included. Two choices are ours: the first try of the long
gallery uses a voice that often loses its whisper, and MORE adds a take on another voice where the first ones all slipped.
"""
import asyncio
import json
import shutil
import sys
from pathlib import Path

import config
from chupke import engine, levels, report
from db import store

CODE = "4715"
PAGES = config.ROOT / "app" / "static"
N, W, S = "normal", "whisper", "shout"
# The ways of saying each line that have a recording. A letter is a sentence, anything else is a sound.
WAYS = {
    "sleeping": [[W], [N], [S]],
    "corridor": [[W, W, W, W], [N, N, N, N]],
    "distraction": [[S, W], [N, N], [S, S], [W, W], [S, N]],
    "code": [[W], [N]],
    "time": [[W], [N]],
    "signal": [[N, "cough", N], [N, N], ["cough", N, N], [N, N, "cough"]],
    "party": [["laugh", N, N], [N, N], [N, "laugh", N]],
    "ghost": [["cry", N, "sigh", N], [N, N], ["cry", N, N]],
}
SLIPS = dict(hindi="sanchita_enhi_companion", english="aparna_en_companion")  # these lose a long whisper
HOLDS = dict(hindi="ratan_hi_latenight", english="chandrika_en_stories")


MORE = [("corridor", "hindi", "ashok_hi_news"), ("code", "english", "chandrika_en_stories")]


def cards(level, lang, way):
    lines = iter(p["text"] for p in levels.read(levels.BY_ID[level]["starters"][lang].replace("{code}", " ".join(CODE)))[0])
    return [dict(text=next(lines), style=x) if x in (N, W, S) else dict(sound=x) for x in way]


def script(cs):
    """The same text the page sends (script() in game.js)."""
    now, out = N, []
    for c in cs:
        if "sound" in c:
            out.append(f"[{c['sound'].upper()}]")
            continue
        out.append(("" if c["style"] == now else f"</{now}>" if c["style"] == N else f"<{c['style']}>") + c["text"])
        now = c["style"]
    return " ".join(out)


def plan():
    for lang in ("hindi", "english"):
        cast, n = list(engine.CAST["sarvam"][lang]), 0
        for level, ways in WAYS.items():
            for way in ways:
                if level == "corridor" and way[0] == W:
                    yield level, lang, way, SLIPS[lang], True
                    yield level, lang, way, HOLDS[lang], False
                else:
                    yield level, lang, way, cast[n % len(cast)], False
                    n += 1
    for level, lang, voice in MORE:
        yield level, lang, WAYS[level][0], voice, False


def rows(con):
    """{(level, script, voice): the newest recording}"""
    return {(r["level"], r["payload"]["text"], r["voice"]): r for r in map(store.decode, con.execute("SELECT * FROM chupke_turns WHERE source='demo' ORDER BY created_at, rowid"))}


async def record():
    studio, con = engine.Studio(), engine.db()
    have = rows(con)

    async def one(level, lang, way, voice, retest):
        text = script(cards(level, lang, way))
        if (level, text, voice) not in have:
            await studio.turn("sarvam", level, text, CODE if level == "code" else None, voice, lang, 1.0, 1, source="demo", retest=retest)
    await asyncio.gather(*(one(*x) for x in plan()))
    while studio.jobs:  # the retests of a slip are part of the demo
        await asyncio.gather(*studio.jobs, return_exceptions=True)
    print("credits used by the game so far:", round(studio.budget(con).spent()[0], 2))
    await studio.close()


def build(folder):
    out, con = Path(folder), engine.db()
    if out.exists() and any(out.iterdir()) and not (out / "demo.json").exists():
        raise SystemExit(f"{out} is not an old copy of the demo. Pick an empty folder.")
    shutil.rmtree(out, ignore_errors=True)
    (out / "clips").mkdir(parents=True)
    shutil.copytree(PAGES / "chupke", out / "static" / "chupke")
    shutil.copytree(PAGES / "vendor" / "three", out / "static" / "vendor" / "three")
    shutil.copy(PAGES / "app.css", out / "static" / "app.css")
    for name, page in (("index.html", "index.html"), ("findings.html", "findings.html")):
        html = (out / "static" / "chupke" / page).read_text()
        html = html.replace('"/static/', '"./static/').replace('href="/chupke/findings"', 'href="findings.html"').replace('href="/chupke"', 'href="./"')
        (out / name).write_text(html.replace("<body>", '<body class="demo">\n<script src="./static/chupke/demo.js"></script>', 1))
        (out / "static" / "chupke" / page).unlink()

    def clip(path, name):
        shutil.copy(config.DATA / path, out / "clips" / f"{name}.wav")
    have, turns, again = rows(con), {}, {}
    for level, lang, way, voice, _ in plan():
        cs = cards(level, lang, way)
        r = have.get((level, script(cs), voice))
        if not r:
            raise SystemExit(f"No recording of {level}, {lang}, {way}. Run: python -m chupke.demo record")
        clip(r["audio_path"], r["id"])
        tests = [dict(x) for x in con.execute("SELECT id, kind, failed, audio_path FROM chupke_retests WHERE turn_id=? ORDER BY id", [r["id"]])]
        for x in tests:
            if x["kind"].startswith("fix:") and x["failed"] == 0:
                clip(x["audio_path"], f"r{x['id']}")
            del x["audio_path"]
        same = sum(x["kind"] == "same" for x in tests)
        again[r["id"]] = dict(rows=tests, running=False, names=engine.FIXES)
        said = r["result"] | dict(id=r["id"], duration=round(r["duration_s"], 2), moments=levels.as_heard(r["result"]["parts"], r["moments"]), transcript=r["transcript"], warnings=[], retesting=same)
        said.pop("words", None)
        turns.setdefault(f"{level}|{lang}", {}).setdefault(script(cs), dict(cards=cs, takes=[]))["takes"].append(said)
    found = report.build("sarvam")
    for b in found["bugs"]:
        b.update(request_id=None, warnings=None)
        clip(con.execute("SELECT audio_path FROM chupke_turns WHERE id=?", [b["id"]]).fetchone()[0], b["id"])
    for a in found["answers"]:
        for i in filter(None, (a["listen"][0]["bad"], a["listen"][0]["good"])):
            clip(con.execute("SELECT audio_path FROM chupke_turns WHERE id=?", [i]).fetchone()[0], i)
    keep = ("id", "title", "brief", "tip", "tests", "starters", "limit", "par", "sentences", "listener")
    setup = dict(live=True, demo=True, code=CODE, cast=engine.CAST, order={m: {x: list(c) for x, c in y.items()} for m, y in engine.CAST.items()}, normal=engine.NORMAL,
                 levels=[{k: x.get(k) for k in keep} | dict(sounds=[s["kind"] for s in x.get("sounds", [])]) for x in levels.LEVELS])
    (out / "demo.json").write_text(json.dumps(dict(setup=setup, turns=turns, again=again, report=found), ensure_ascii=False, separators=(",", ":")))
    (out / ".nojekyll").write_text("")
    con.close()
    print(f"{out}: {sum(len(t['takes']) for x in turns.values() for t in x.values())} turns, {sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) / 1e6:.1f} MB")


if __name__ == "__main__":
    if sys.argv[1:] == ["record"]:
        asyncio.run(record())
    elif len(sys.argv) == 3 and sys.argv[1] == "build":
        build(sys.argv[2])
    else:
        raise SystemExit(__doc__)
