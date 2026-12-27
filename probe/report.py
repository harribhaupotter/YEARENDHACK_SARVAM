"""What the wide test found, for the page and for Sarvam."""
import json
from collections import Counter, defaultdict

import config
from chupke import levels
from chupke.report import rate
from db import store
from probe import chapter, prompts
from probe.run import db

SURE = 0.10  # after 30 fresh takes: a prompt "breaks" if the low end of the range is above this
SHOW = 6     # clips per prompt on the page


def bad(r):
    return bool(r["flags"])


def unread(r):
    """The readers could not agree, or the flags are not worked out yet. Such a clip is neither right nor wrong, so no rate counts it."""
    f = r["facts"] or {}
    return r["flags"] is None or not r["flags"] and r["transcript"] is not None and r["cat"] != "length" and bool(r["want"].strip()) and f.get("problems") is None and f.get("heard_times") is None


def both(r):
    """Did the second transcriber hear a problem too? None: it was not asked, or could not say."""
    return (r["facts"] or {}).get("second")


def chapters(con):
    """Reading 100 clips takes a while, so the answer is kept next to them until there are more."""
    n = con.execute("SELECT COUNT(*) FROM probe_clips WHERE stage='chapter'").fetchone()[0]
    f = config.DATA / "probe-clips" / "chapter.json"
    if f.exists() and (old := json.loads(f.read_text()))["n"] == n:
        return old
    if not n:
        return None
    out = chapter.results(con) | dict(n=n)
    f.write_text(store.dumps(out))
    return out


def clip(r):
    return dict(id=r["id"], lang=r["lang"], voice=r["voice"], request_id=r["request_id"], seconds=r["duration_s"] and round(r["duration_s"], 1), heard=r["transcript"], second=r["second"], agrees=both(r), flags=r["flags"], ear=r["ear"], warnings=r["warnings"])


def fixes():
    """What repairing a word did, see fixes.py."""
    f, by = config.DATA / "probe-clips" / "fixes.json", defaultdict(list)
    for r in json.loads(f.read_text()) if f.exists() else []:
        by[r["test"], r["arm"]].append(bool(r.get("ok")))
    return [dict(test=t, arm=a, **rate(sum(v), len(v))) for (t, a), v in sorted(by.items())]


def build():
    from probe.explain import saved
    con, plain = db(), saved()
    try:
        rows = [store.decode(r) for r in con.execute("SELECT * FROM probe_clips WHERE stage IN ('screen','confirm') ORDER BY created_at")]
        spent = {r[0]: round(r[1], 1) for r in con.execute("SELECT run_id, SUM(credits) FROM credit_ledger WHERE run_id IN ('probe','hear','translate') GROUP BY 1")}
        long_ = chapters(con)
    finally:
        con.close()
    first, again = defaultdict(list), defaultdict(list)
    left = [r for r in rows if unread(r)]
    rows = [r for r in rows if not unread(r)]
    for r in rows:
        (first if r["stage"] == "screen" else again)[r["prompt"]].append(r)
    grid = defaultdict(lambda: defaultdict(list))
    for rs in first.values():
        for r in rs:
            if r["cat"] not in ("length", "tags"):
                grid[r["cat"]][r["lang"]].append(bad(r))
    table = [dict(cat=c, what=prompts.NAMES[c], all=rate(sum(map(sum, by.values())), sum(map(len, by.values()))), langs={x: dict(k=sum(v), n=len(v)) for x, v in by.items()}) for c, by in grid.items()]
    table.sort(key=lambda t: -t["all"]["k"] / t["all"]["n"])
    repeats = []
    for pid, rs in again.items():
        wrong = [r for r in rs if bad(r)]
        x = rate(len(wrong), len(rs))
        asked = [both(r) for r in wrong if both(r) is not None]
        repeats.append(dict(id=pid, cat=rs[0]["cat"], lang=rs[0]["lang"], voice=rs[0]["voice"], script=rs[0]["script"], explain=plain.get(pid), rate=x, breaks=x["range"][0] > SURE, kinds=dict(Counter(f["kind"] for r in wrong for f in r["flags"])),
                            second=dict(k=sum(asked), n=len(asked)), ear=dict(Counter(r["ear"] for r in rs if r["ear"])), clips=[clip(r) for r in sorted(wrong, key=lambda r: (both(r) is not True, -len(r["flags"])))[:SHOW]]))
    repeats.sort(key=lambda r: (-r["rate"]["range"][0], r["id"]))
    small = lambda cat: [dict(id=pid, name=pid.split("/")[-1], lang=rs[0]["lang"], script=rs[0]["script"], chars=len(rs[0]["script"]), n=len(rs), status=dict(Counter(str(r["status"]) for r in rs)), wrong=sum(bad(r) for r in rs),
                              warned=sum(bool(r["warnings"]) for r in rs), warning=next((str(r["warnings"][0]) for r in rs if r["warnings"]), None), heard=next((r["transcript"] for r in rs if bad(r)), rs[0]["transcript"]), error=next((r["error"] for r in rs if r["error"]), None), clip=rs[0]["id"] if rs[0]["audio_path"] else None)
                         for pid, rs in first.items() if rs[0]["cat"] == cat]
    odd = [r for r in rows if {"gap", "tail", "silent", "distorted"} & {f["kind"] for f in r["flags"] or []}]
    return dict(clips=len(rows) + len(left), prompts=len(first), spent=spent, langs=list(levels.LINES), table=table, repeats=repeats, tags=sorted(small("tags"), key=lambda t: (t["name"], t["lang"])), length=small("length"),
                odd=[clip(r) | dict(prompt=r["prompt"]) for r in odd[-40:]], chapters=long_, fixes=fixes(), unread=len(left))


def markdown(d):
    """The confirmed part, ready to send: only what repeated in fresh takes."""
    out = ["# What broke, with fresh takes", "", f"{d['clips']} clips of {d['prompts']} texts. A computer flagged these. \"Second\" is how many flagged clips a transcriber from another company also got wrong.", ""]
    for r in d["repeats"]:
        if not r["breaks"]:
            continue
        lo, hi = r["rate"]["range"]
        out += [f"## {r['id']}: {r['rate']['k']} of {r['rate']['n']} ({lo:.0%} to {hi:.0%})", "", f"- Voice: `{r['voice']}`", f"- Text sent: `{r['script']}`", f"- What went wrong: {', '.join(f'{k} {n}' for k, n in r['kinds'].items())}",
                f"- Second transcriber agreed: {r['second']['k']} of {r['second']['n']}", f"- Checked by ear: {', '.join(f'{k} {n}' for k, n in r['ear'].items()) or 'not yet'}", ""]
        out += [f"  - `{c['request_id']}`: {'; '.join(f['note'] for f in c['flags'])}" for c in r["clips"]] + [""]
    return "\n".join(out)
