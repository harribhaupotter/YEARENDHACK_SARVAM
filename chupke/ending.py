"""The report after the last scene: what each choice did, and where this voice fits.

Only what was asked for is judged, so a wrong choice still tests the voice fairly: a shout that wakes the guard is a
good shout. A clip can count for more than one use. Clips nobody could judge are left out, and retests are not counted,
because they only exist for lines that had already failed once.
"""
import re

from chupke import engine, levels, report
from db import store
from evaluator import text as T

FITS = 0.8   # at or above this share of good clips, the voice fits. A judgement call: 1 bad clip in 5 is a lot in a product
FEW = 10     # below this many clips the page says it is an early sign
SOUNDS = ("laugh", "cough", "cry", "sigh")  # counted one by one: laughs and coughs work far more often than cries and sighs
USES = ("whisper", "long", "shout", "switch", "numbers", "fast", *SOUNDS, "feeling", "plain")


def every(oks):
    """False if anything went wrong, None if something could not be judged, else True."""
    return False if False in oks else None if None in oks else True


def feeling(text):
    """The first feeling a script asks for, or None."""
    return (re.search(r"<(happy|sad|angry|fear)>", text) or [None, None])[1]


def said_in(turn):
    """{fact name: how the sentence with that key word was meant to be said}. A lost word only counts against its own sentence."""
    parts, _ = levels.read(turn["payload"].get("text", ""))
    level = levels.BY_ID.get(turn["level"])
    return {f["name"]: p["state"] for f in (level or {}).get("facts", []) for p in parts if levels.has(T.words(p["text"]), f["accept"])}


def uses(turn, felt=None):
    """{use: True, False or None} for one clip. felt: whether the player heard the feeling that was asked for. No machine here can tell."""
    r, pace = turn["result"], turn["payload"]["pace"]
    parts, sounds = r["parts"], r.get("sounds", [])
    if not parts:
        return {u: False for u in ("plain",)}  # silence
    asked = [p["asked"] for p in parts]
    words, home = every([f["heard"] for f in r["facts"]]), said_in(turn)
    words_of = lambda s: every([f["heard"] for f in r["facts"] if home.get(f["name"], s) == s])
    style = lambda s: every([p["ok"] for p in parts if p["asked"] == s])
    out = {}
    if "whisper" in asked:
        out["long" if asked.count("whisper") > 2 else "whisper"] = every([style("whisper"), words_of("whisper")])
    if "shout" in asked:
        out["shout"] = every([style("shout"), words_of("shout")])
    if len(set(asked)) > 1:
        out["switch"] = every([p["ok"] for p in parts])
    if turn["level"] == "code":
        out["numbers"] = words
    if pace > 1:
        out["fast"] = words
    for k in {s["kind"] for s in sounds}:
        out[k] = every([{"ok": True, "unclear": None}.get(s["status"], False) for s in sounds if s["kind"] == k])
    felt_one = feeling(turn["payload"].get("text", ""))
    if felt_one and felt is not None:
        out["feeling"] = felt
    if set(asked) == {"normal"} and not sounds and pace == 1 and not felt_one:
        out["plain"] = every([style("normal"), words])
    return out


def slips(turn):
    """What came out instead: [{asked, heard}]. heard is None for a sound that never came."""
    r = turn["result"]
    out = [dict(asked=p["asked"], heard=p["heard"]) for p in r["parts"] if p["ok"] is False]
    out += [dict(asked=s["kind"], heard=s["heard"] if s["status"] == "other" else None) for s in r.get("sounds", []) if s["status"] in ("other", "missing")]
    return [x for i, x in enumerate(out) if x not in out[:i]]


def build(ids):
    con = engine.db()
    try:
        rows = [store.decode(r) for r in con.execute("SELECT id, source, level, lang, payload_json, result_json, transcript FROM chupke_turns WHERE mode='sarvam' AND source IN ('game','fixed','sweep')")]
        heard = {}
        for r in con.execute("SELECT turn_id, kind, asked, heard FROM chupke_felt ORDER BY id"):
            heard.setdefault(r["turn_id"], dict(r))  # the first answer is the honest one
    finally:
        con.close()
    by, mine = {r["id"]: r for r in rows}, []
    seen = {r["id"]: uses(r, heard[r["id"]]["asked"] == heard[r["id"]]["heard"] if r["id"] in heard else None) for r in rows}
    for i in ids:
        if t := by.get(i):
            lost = any(f["heard"] is False for f in t["result"]["facts"])
            oks, h = list(seen[i].values()), heard.get(i)
            off = [dict(asked=h["asked"], heard=h["heard"])] if h and h["asked"] != h["heard"] else []
            mine.append(dict(id=i, ok=every(oks), slips=slips(t) + off, heard=t["transcript"] if lost else None))
    fits = []
    for u in USES:
        count = lambda got: report.rate(sum(x is True for x in got), sum(x is not None for x in got))
        now, all_ = count([seen[m["id"]][u] for m in mine if u in seen[m["id"]]]), count([x[u] for x in seen.values() if u in x])
        if all_["n"]:
            fits.append(dict(use=u, now=now, all=all_, fits=all_["k"] / all_["n"] >= FITS, early=all_["n"] < FEW))
    fits.sort(key=lambda f: -f["all"]["k"] / f["all"]["n"])
    return dict(turns=mine, voice=report.rate(sum(m["ok"] is True for m in mine), sum(m["ok"] is not None for m in mine)), uses=fits)
