"""The whole story as a plain website: the real 3D game with recorded Sarvam answers, slips included, and the dashboard.
It needs no key and no server, and nobody who opens it can spend credits.

    python -m chupke.share record 50 hindi english   makes the clips that are missing, for at most 50 credits in total
    python -m chupke.share build FOLDER              writes the website, in every language

The first take of a choice is always the one a player hears first, good or bad. RETRIES more are made only when the
voice slipped, because the game then offers to send Mithu again. A line that has no recording yet is shown as text, and the page
says so: it is never counted, and nothing is claimed about the voice. Recording more and building again fills those gaps.
"""
import asyncio
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config
from chupke import brain, dashboard, ending, engine, levels, play, report
from db import store
from runner.budget import Budget, BudgetExceeded

CODE, RETRIES, SOURCE = "4715", 2, "demo"  # "demo" clips are never counted in the findings
PAGES = config.ROOT / "app" / "static"
# The last scene lets the player direct every sentence. A recording cannot follow that, so it offers these instead.
DIRECTIONS = ["shout happy normal", "laugh happy happy happy", "whisper whisper shout", "sad normal happy"]


def voice(lang):
    """One voice for the whole story, as in the game: simply the first in the list, not the one that does best."""
    return next(iter(engine.CAST["sarvam"][lang]))


def turns(lang):
    """[(scene, choice, script, pace)]: everything a player of the recorded game can send."""
    out = []
    for level, kind in play.KIND.items():
        ways = DIRECTIONS if kind == "direct" else [None] * len(play.CHOICES[level])  # wrong choices too, so a player can hear what they do
        for i, w in enumerate(ways):
            out.append((level, i, *play.script(lang, level, 0 if w else i, CODE if level == "code" else None, w)))
    return out


def lines(lang):
    """[(scene, part, n)]: every spoken line of the story."""
    return [(s, part, n) for s in play.ORDER for part in play.PARTS for n in range(len(levels.TALE[lang]["scenes"][s].get(part, [])))]


def takes(con, lang, level, script, pace, source=SOURCE):
    """The recordings of one line, oldest first."""
    rows = map(store.decode, con.execute("SELECT * FROM chupke_turns WHERE source=? AND mode='sarvam' AND model=? AND lang=? AND level=? AND voice=? ORDER BY created_at, rowid",
                                         [source, config.MODEL, lang, level, voice(lang)]))
    return [r for r in rows if r["payload"]["text"] == script and r["payload"]["pace"] == pace]


def said(lang, scene, part, n):
    """Where Brain.speech keeps this line."""
    text, model, speaker, _ = play.say(lang, scene, part, n, voice(lang))
    return brain.said_path(text, engine.CODES[lang], model, speaker)


async def record(cap, langs):
    studio, con, problems = engine.Studio(run="chupke-share", cap=cap), engine.db(), []
    actors = [brain.Brain(lambda con: Budget(con, "chupke-share", "live", cap)) for _ in range(3)]

    async def turn(lang, level, script, pace):
        for _ in range(1 + RETRIES):
            have = takes(con, lang, level, script, pace)
            if have and (have[-1]["fault"] != "voice" or len(have) > RETRIES):
                return
            await studio.turn("sarvam", level, script, CODE if level == "code" else None, voice(lang), lang, pace, len(have) + 1, source=SOURCE, retest=False)

    async def speak(actor, todo):
        while todo:
            lang, *line = todo.pop(0)
            text, model, speaker, price = play.say(lang, *line, voice(lang))
            await safe(actor.speech(con, text, engine.CODES[lang], model, speaker, price), f"{lang} {line}")

    async def safe(work, name):
        if any(isinstance(p, BudgetExceeded) for p in problems):
            work.close()
            return
        try:
            await work
        except (engine.Problem, brain.Failed, BudgetExceeded, ValueError) as e:
            problems.append(e)
            print(f"{name}: {e}", flush=True)
    todo = [(lang, *x) for lang in langs for x in lines(lang)]
    try:
        await asyncio.gather(*(speak(a, todo) for a in actors), *(safe(turn(lang, level, script, pace), f"{lang} {level}") for lang in langs for level, _, script, pace in turns(lang)))
        print(f"{len(problems)} not made. Credits used by this recording so far: {studio.budget(con).spent()[0]:.2f}")
    finally:
        await studio.close()
        await asyncio.gather(*(a.close() for a in actors))
        con.close()


def missing(con, lang):
    return [f"{lang} {level} {i}" for level, i, script, pace in turns(lang) if not takes(con, lang, level, script, pace)] + [f"{lang} {x}" for x in lines(lang) if not said(lang, *x).exists()]


SHORT = dict(whisper="w", normal="n", shout="s", silence="_", unclear="u", laugh="l", cry="c", sigh="i", cough="k")


def packed(moments):
    """One letter for the state and one digit for the loudness, every 0.05 seconds. recorded.js opens it again."""
    return "".join(SHORT.get(m["state"], "u") for m in moments), "".join(str(min(9, max(0, round(m["level"] * 9)))) for m in moments)


def unsaid(lang, level, script, pace):
    """A choice nobody has recorded: what the story does when Mithu says it exactly as asked. The words are shown, not spoken."""
    parts, sounds = levels.read(script)[0], levels.sounds(script)
    words, noises, spans, t = [], [], [], 0.3
    for i in range(len(parts) + 1):
        for s in sounds:
            if s["pos"] == i:
                noises.append(dict(start=round(t, 2), end=round(t + 0.9, 2), kind=s["kind"], p=None))
                t += 1.2
        if i < len(parts):
            end = t + max(1.2 if pace >= 1 else 4.5, len(parts[i]["text"]) / 14 / pace)  # a slow line is always too slow: that is its point
            spans.append((t, end, parts[i]["state"]))
            words.append(dict(text=parts[i]["text"], start=round(t, 2), end=round(end, 2)))
            t = end + 0.3
    at = lambda x: next((state for a, b, state in spans if a <= x <= b), "silence")
    loud = dict(whisper=0.25, shout=0.95, silence=0.0)
    moments = [dict(t=round(k * 0.05, 2), state=at(k * 0.05), p=None, level=loud.get(at(k * 0.05), 0.55)) for k in range(int(t / 0.05) + 1)]
    r = levels.judge(levels.BY_ID[level], script, CODE if level == "code" else None, moments, t, levels.plain(script), words, 1, noises, None)
    return dict(id=f"unsaid-{lang}-{level}", unsaid=True, duration=round(t, 2), moments=packed(levels.with_sounds(moments, noises, show=True)), **{k: r[k] for k in ("outcome", "fault", "kind", "events", "parts")})


class Clips:
    """Copies clips into the website, as MP3 when ffmpeg is there: about a sixth of the size."""
    def __init__(self, folder):
        self.folder, self.jobs, self.end = folder, {}, "mp3" if shutil.which("ffmpeg") else "wav"

    def add(self, path, name):
        self.jobs[name] = path
        return name

    def write(self):
        if self.end == "wav":
            for name, path in self.jobs.items():
                shutil.copy(path, self.folder / f"{name}.wav")
            return
        items = list(self.jobs.items())

        def some(batch):  # one ffmpeg for many clips is much faster than one for each
            cmd = ["ffmpeg", "-v", "error", "-y", "-threads", "1", *(x for _, path in batch for x in ("-i", str(path)))]
            for k, (name, _) in enumerate(batch):
                cmd += ["-map", f"{k}:a", "-ac", "1", "-b:a", "48k", "-map_metadata", "-1", str(self.folder / f"{name}.mp3")]
            subprocess.run(cmd, check=True)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(some, (items[i:i + 20] for i in range(0, len(items), 20))))


def shown(con, clips):
    """What the page needs instead of a server: (the game, {language: its clips})."""
    game, everything, books = play.shown(), [], {}
    for lang, x in game.items():
        for s in x["scenes"]:
            if s["kind"] == "direct":
                s["kind"] = "ways"
                s["choices"] = [dict(id=i, steps=play.steps(lang, s["id"], 0, None, w)[0], pace=None) for i, w in enumerate(DIRECTIONS)]
        played, spoken = {}, {}
        for level, i, script, pace in turns(lang):
            out = played[f"{level}|{i}"] = []
            # The sweep sent some of the same lines in the same voice. Its first take fills a gap, good or bad.
            for r in takes(con, lang, level, script, pace) or takes(con, lang, level, script, pace, "sweep")[:1]:
                res = r["result"]
                everything.append(r)
                lost = any(f["heard"] is False for f in res["facts"])
                out.append({k: res[k] for k in ("outcome", "fault", "kind", "events", "parts")} | dict(
                    id=clips.add(config.DATA / r["audio_path"], r["id"]), duration=round(r["duration_s"], 2), moments=packed(levels.as_heard(res["parts"], r["moments"])),
                    end=dict(uses=ending.uses(r), slips=ending.slips(r), heard=r["transcript"] if lost else None, asked=CODE if level == "code" else ending.feeling(script) or "none")))
            if not out:
                out.append(unsaid(lang, level, script, pace))
        all_ = lines(lang)
        for line in all_:
            if said(lang, *line).exists():
                spoken["/".join(map(str, line))] = clips.add(said(lang, *line), said(lang, *line).stem)
        real = sum(not t[0].get("unsaid") for t in played.values())
        mithu, others = real / len(played), len(spoken) / len(all_)
        x["voiced"] = "some" if mithu < 0.7 else "mithu" if others < 0.5 else "all" if mithu == others == 1 else "most"
        books[lang] = dict(turns=played, say=spoken)
        print(f"  {lang}: Mithu {real} of {len(played)}, the others {len(spoken)} of {len(all_)}")
    seen = [ending.uses(r) for r in everything]
    count = {u: report.rate(sum(x[u] is True for x in seen if u in x), sum(x[u] is not None for x in seen if u in x)) for u in ending.USES}
    return dict(play=dict(live=True, recorded=True, code=CODE, languages=game), voice={x: voice(x) for x in game}, all=count, uses=ending.USES, fits=ending.FITS, few=ending.FEW, end=clips.end), books


def findings(con, clips):
    """The insights without anything that belongs to our account, and the clips behind them."""
    found = report.build("sarvam")
    for b in found["bugs"]:
        b.update(request_id=None, warnings=None)
        clips.add(audio_of(con, b["id"]), b["id"])
    for a in found["answers"]:
        a["pair"] = {}
        for side in ("bad", "good"):
            if i := a["listen"][0][side]:
                r = store.decode(con.execute("SELECT * FROM chupke_turns WHERE id=?", [i]).fetchone())
                a["pair"][side] = dict(id=clips.add(config.DATA / r["audio_path"], i), text=r["payload"]["text"], voice=r["voice"], lang=r["lang"])
    return found


def audio_of(con, tid):
    return config.DATA / con.execute("SELECT audio_path FROM chupke_turns WHERE id=?", [tid]).fetchone()[0]


def page(source, **swap):
    """A page of the game, changed so that it works from any folder and answers itself."""
    html = source.read_text()
    for a, b in {'"/static/': '"./static/', 'href="/chupke/findings"': 'href="findings.html"', 'href="/chupke"': 'href="play.html"', 'href="/dashboard"': 'href="dashboard.html"', 'href="/"': 'href="./"',
                 '<script type="module" src="./static/site.js"></script>': "", **swap}.items():
        html = html.replace(a, b)
    return html.replace("<body>", '<body class="demo">\n<script src="./static/play/recorded.js"></script>', 1)


def build(folder):
    out, con = Path(folder), engine.db()
    if out.exists() and any(out.iterdir()) and not (out / "story.json").exists():
        raise SystemExit(f"{out} is not an old copy of this website. Pick an empty folder.")
    shutil.rmtree(out, ignore_errors=True)
    (out / "clips").mkdir(parents=True)
    skip = shutil.ignore_patterns("source", "*.html", "game.js", "mic.js", "demo.js")
    for name in ("chupke", "dashboard", "play", "share", "vendor"):
        shutil.copytree(PAGES / name, out / "static" / name, ignore=skip)
    shutil.copy(PAGES / "app.css", out / "static" / "app.css")
    shutil.copy(PAGES / "share" / "index.html", out / "index.html")
    (out / "play.html").write_text(page(PAGES / "play" / "index.html"))
    (out / "dashboard.html").write_text(page(PAGES / "dashboard" / "index.html"))
    clips = Clips(out / "clips")
    write = lambda name, data: (out / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    game, books = shown(con, clips)
    write("story.json", game)
    for lang, book in books.items():  # a player only loads the language they play
        write(f"story-{lang}.json", book)
    found, board = findings(con, clips), dashboard.build() | dict(end=clips.end)
    for cid in dashboard.used(board):
        clips.add(dashboard.audio(cid), cid)
    write("dashboard.json", board)
    if any(a["verdict"] != "none" for a in found["answers"]):  # the experiments may have been run on another computer
        write("findings.json", found | dict(end=clips.end))
        (out / "findings.html").write_text(page(PAGES / "chupke" / "findings.html"))
    clips.write()
    (out / ".nojekyll").write_text("")
    con.close()
    print(f"{out}: {len(books)} languages, {len(clips.jobs)} clips, {sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) / 1e6:.1f} MB")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) > 2 and args[0] == "record" and set(args[2:]) <= set(levels.TALE):
        asyncio.run(record(float(args[1]), args[2:]))
    elif len(args) == 2 and args[0] == "build":
        build(args[1])
    else:
        raise SystemExit(__doc__)
