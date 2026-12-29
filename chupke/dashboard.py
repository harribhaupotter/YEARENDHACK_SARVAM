"""Everything the dashboard shows, counted from the saved tests: the 12 stress tests, the difficult texts and the sweep of the scenes.

Only real clips are counted. Mock runs, retests and clips nobody could judge never reach a chart, and nothing that belongs to
our account (request IDs, credits, the name of the model) leaves this file.
"""
import json
import re
from collections import defaultdict

import config
from chupke import ending, engine, play, report
from db import store
from lab import engine as lab, tests
from probe import report as hard, run

SKILLS = dict(shout="Shout", numbers="Four-digit code", laugh="Laugh", switch="Change of style", cough="Cough", whisper="Short whisper", cry="Cry", fast="Fast speech", sigh="Sigh", long="Long whisper")
TEXTS = {"repeats": "Repeated words", "numbers": "Numbers", "names": "Names", "science": "Science words", "mixed languages": "Mixed languages", "web addresses": "Web addresses",
         "tags": "Tags in the text", "short forms": "Short forms", "hidden characters": "Hidden characters", "clean": "Plain sentences"}
# Our team's experiment of 28 December 2026 on 10 Hindi and English voices: one tag added before the same whisper. The clips are
# kept on the computer that made them, so only the counts are here (README, "The finding to hear first").
BEFORE = [dict(name="Whisper alone", k=27, n=27), dict(name="Laugh, then whisper", k=4, n=27), dict(name="Cry, then whisper", k=0, n=29)]


def read(con, sql, args=()):
    return [store.decode(r) for r in con.execute(sql, args)]


def tally(oks):
    """[came out right, came out wrong, could not tell]"""
    oks = list(oks)
    return [sum(x is True for x in oks), sum(x is False for x in oks), sum(x is None for x in oks)]


def sweep(con):
    """The right line of eight scenes, five times in each language."""
    rows = read(con, "SELECT * FROM chupke_turns WHERE source='sweep' AND mode='sarvam'")
    seen = [(r["lang"], ending.uses(r)) for r in rows]
    skills = [dict(id=s, name=name, all=tally(u[s] for _, u in seen if s in u), langs={lang: tally(u[s] for x, u in seen if x == lang and s in u) for lang in play.levels.TALE})
              for s, name in SKILLS.items() if any(s in u for _, u in seen)]
    for s in skills:
        s["range"] = report.rate(s["all"][0], s["all"][0] + s["all"][1])["range"]
    skills.sort(key=lambda s: -s["all"][0] / max(1, s["all"][0] + s["all"][1]))
    long = [r["result"]["parts"] for r in rows if r["level"] == "corridor"]
    size = max(map(len, long), default=0)
    ends = tally(ending.every(ending.uses(r).values()) for r in rows)
    lines, pair = [r for r in rows if r["level"] == "corridor"], {}
    for lang in ("english", "hindi", *play.levels.TALE):  # one language with a whisper that held and one that started well and faded
        oks = lambda r: [p["ok"] for p in r["result"]["parts"]]
        good = next((r for r in lines if r["lang"] == lang and set(oks(r)) == {True}), None)
        bad = next((r for r in lines if r["lang"] == lang and oks(r)[0] is True and oks(r)[-1] is False), None)
        if good and bad:
            pair = dict(bad=bad, good=good)
            break
    return dict(clips=len(rows), ends=ends, skills=skills, fade=[tally(p[i]["ok"] for p in long if len(p) > i) for i in range(size)],
                fades=[dict(kind=kind, lang=r["lang"], text=" ".join(p["text"] for p in r["result"]["parts"]), clip=r["id"]) for kind, r in pair.items()])


def texts():
    """The difficult texts, and the ones that failed again when they were repeated."""
    d, count = hard.build(), lambda r: [r["k"], r["n"]]
    rows = [dict(id=t["cat"], name=TEXTS.get(t["cat"], t["cat"].capitalize()), what=t["what"], all=count(t["all"]), range=t["all"]["range"], langs={k: count(v) for k, v in t["langs"].items()}) for t in d["table"]]
    shown, used = [], set()
    for r in sorted((r for r in d["repeats"] if r["breaks"] and r["clips"]), key=lambda r: (-r["rate"]["k"] / r["rate"]["n"], -r["rate"]["n"])):
        if r["cat"] in used or len(r["script"]) > 260:
            continue
        used.add(r["cat"])
        c = r["clips"][0]
        shown.append(dict(cat=TEXTS.get(r["cat"], r["cat"]), name=r["id"].split("/")[-1], lang=r["lang"], text=r["script"], means=(r.get("explain") or {}).get("means"), heard=c.get("heard"), k=r["rate"]["k"], n=r["rate"]["n"], clip=f"hard-{c['id']}"))
    arms = defaultdict(dict)
    for f in d["fixes"]:
        arms[f["test"]][f["arm"]] = [f["k"], f["n"]]
    fixes = []
    for name, a in arms.items():
        if "as it is" not in a:
            continue
        how, best = max(((k, v) for k, v in a.items() if k != "as it is"), key=lambda x: x[1][0] / x[1][1])
        fixes.append(dict(name=name, before=a["as it is"], after=best, how="Added to the pronunciation dictionary" if how == "dictionary" else "Written another way", also=[k for k, v in a.items() if k not in ("as it is", how) and v == best]))
    return dict(clips=d["clips"], prompts=d["prompts"], rows=rows, broken=sum(r["breaks"] for r in d["repeats"]), repeated=len(d["repeats"]), examples=shown, fixes=fixes)


def stress(con):
    """The first dashboard of this project: 12 tests that each try to break the voice in one way."""
    out, clips = [], {}
    for t in tests.TESTS:
        last = con.execute("SELECT * FROM lab_runs WHERE test=? AND model=? AND verdict IS NOT NULL AND verdict != 'empty' ORDER BY created_at DESC LIMIT 1", [t["id"], config.MODEL]).fetchone()
        if not last:
            continue
        body = json.loads(last["body_json"])
        mine = clips[t["id"]] = [json.loads(r["clip_json"]) | dict(id=r["id"]) for r in con.execute("SELECT id, clip_json FROM lab_clips WHERE run_id=? ORDER BY id", [last["id"]])]
        groups = {}
        for c in mine:
            g = groups.setdefault(c["group"], dict(name=c["group"], n=0))
            g["n"] += 1
        heard = [c for c in mine if c.get("audio") and (config.DATA / c["audio"]).is_file()]
        bad = [c for c in heard if c.get("broken")]
        listen = [("Broke", c) for c in bad[:2]] + [("Fine", c) for c in heard if not c.get("broken")][:2 if not bad else 1]
        out.append(dict(id=t["id"], name=t["name"], ask=t["ask"], how=t["how"], verdict=last["verdict"], headline=last["headline"], day=last["created_at"][:10], clips=len(mine), input=body["text"][:600], lang=body["lang"],
                        groups=list(groups.values())[:14], listen=[dict(clip=f"lab-{c['id']}", kind=kind, text=c["text"][:220], heard=(c.get("heard") or "")[:220], why=(c.get("broken") or [None])[0]) for kind, c in listen]))
    return out, clips


def speed(clips):
    steps, tags = defaultdict(lambda: [0, 0]), defaultdict(list)
    for c in clips.get("load", []):
        steps[int(c["group"].split()[0])][c["status"] != 200] += 1
    for c in clips.get("tail", []):
        if (m := re.match(r"(\d+) tag", c["group"])) and c["status"] == 200:
            tags[int(m[1])].append(round(c["total_ms"]))
    # A slowed or cut connection says nothing about the voice, so those clips are left out.
    first = [round(c["first_ms"]) for name, mine in clips.items() if name not in ("stall", "cut") for c in mine if c["status"] == 200 and c["first_ms"]]
    return dict(load=[dict(at=k, ok=v[0], refused=v[1]) for k, v in sorted(steps.items())], tags=[dict(tags=k, ms=v) for k, v in sorted(tags.items())], first=sorted(first))


def otp(clips):
    """One six-digit code, 482915, wherever a test sent it: [read with an extra or wrong digit, all]"""
    mine = [c for x in ("repeat", "load") for c in clips.get(x, []) if "482915" in c["text"] and c["status"] == 200]
    return [sum(any("Wrong number" in b for b in c.get("broken") or []) for c in mine), len(mine)]


def ears(con, clips):
    """The feelings test: one person heard each clip without seeing the tag."""
    group = {c["id"]: c["group"] for c in clips.get("emotion", [])}
    return [[group[r["clip_id"]], r["guess"]] for r in con.execute("SELECT clip_id, guess FROM lab_guesses") if r["clip_id"] in group]


def build():
    con, labs = engine.db(), lab.connect()
    try:
        tests_, clips = stress(labs)
        s, t = sweep(con), texts()
        made = s["clips"] + t["clips"] + sum(x["clips"] for x in tests_)
        return dict(clips=made, langs={k: v["name"] for k, v in play.levels.LINES.items()}, sweep=s, texts=t, tests=tests_, speed=speed(clips), ears=ears(labs, clips), otp=otp(clips), before=BEFORE)
    finally:
        con.close()
        labs.close()


def used(data):
    """The ID of every clip that can be played on the page."""
    return [x["clip"] for x in (*data["sweep"]["fades"], *data["texts"]["examples"], *(c for t in data["tests"] for c in t["listen"]))]


def audio(cid):
    """Where a clip is kept, or None. Only clips the dashboard names can be asked for."""
    kind, _, rest = cid.partition("-")
    table, column = dict(lab=("lab_clips", None), hard=("probe_clips", "audio_path")).get(kind, ("chupke_turns", "audio_path"))
    con = dict(lab=lab.connect, hard=run.db).get(kind, engine.db)()  # each opens the same file and makes its own tables if they are missing
    try:
        row = con.execute(f"SELECT * FROM {table} WHERE id=?", [rest or cid]).fetchone()
    finally:
        con.close()
    path = row and (row[column] if column else json.loads(row["clip_json"]).get("audio"))
    return config.DATA / path if path else None
