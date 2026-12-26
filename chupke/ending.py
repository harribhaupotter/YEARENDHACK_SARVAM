"""The report after the last scene: what each choice did, and where this voice fits.

Only what was asked for is judged, so a wrong choice still tests the voice fairly: a shout that wakes the guard is a
good shout. A clip can count for more than one use. Clips nobody could judge are left out, and retests are not counted,
because they only exist for lines that had already failed once.
"""
from chupke import engine, levels, report
from db import store

FITS = 0.8   # at or above this share of good clips, the voice fits. A judgement call: 1 bad clip in 5 is a lot in a product
FEW = 10     # below this many clips the page says it is an early sign
USES = ("whisper", "long", "shout", "switch", "numbers", "fast", "sound", "plain")


def every(oks):
    """False if anything went wrong, None if something could not be judged, else True."""
    return False if False in oks else None if None in oks else True


def uses(turn):
    """{use: True, False or None} for one clip."""
    r, pace = turn["result"], turn["payload"]["pace"]
    parts, sounds = r["parts"], r.get("sounds", [])
    if not parts:
        return {u: False for u in ("plain",)}  # silence
    asked = [p["asked"] for p in parts]
    words = every([f["heard"] for f in r["facts"]])
    style = lambda s: every([p["ok"] for p in parts if p["asked"] == s])
    out = {}
    if "whisper" in asked:
        out["long" if asked.count("whisper") > 2 else "whisper"] = every([style("whisper"), words])
    if "shout" in asked:
        out["shout"] = every([style("shout"), words])
    if len(set(asked)) > 1:
        out["switch"] = every([p["ok"] for p in parts])
    if turn["level"] == "code":
        out["numbers"] = words
    if pace > 1:
        out["fast"] = words
    if sounds:
        out["sound"] = every([{"ok": True, "unclear": None}.get(s["status"], False) for s in sounds])
    if set(asked) == {"normal"} and not sounds and pace == 1:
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
    finally:
        con.close()
    by, mine = {r["id"]: r for r in rows}, []
    for i in ids:
        if t := by.get(i):
            lost = any(f["heard"] is False for f in t["result"]["facts"])
            oks = list(uses(t).values())
            mine.append(dict(id=i, ok=every(oks), slips=slips(t), heard=t["transcript"] if lost else None))
    seen = {r["id"]: uses(r) for r in rows}
    fits = []
    for u in USES:
        count = lambda got: report.rate(sum(x is True for x in got), sum(x is not None for x in got))
        now, all_ = count([seen[m["id"]][u] for m in mine if u in seen[m["id"]]]), count([x[u] for x in seen.values() if u in x])
        if all_["n"]:
            fits.append(dict(use=u, now=now, all=all_, fits=all_["k"] / all_["n"] >= FITS, early=all_["n"] < FEW))
    fits.sort(key=lambda f: -f["all"]["k"] / f["all"]["n"])
    return dict(turns=mine, voice=report.rate(sum(m["ok"] is True for m in mine), sum(m["ok"] is not None for m in mine)), uses=fits)
