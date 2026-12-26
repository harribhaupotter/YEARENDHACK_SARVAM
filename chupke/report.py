"""What the clips taught us, in a form Sarvam's team can act on."""
import json
import math
from collections import defaultdict

import config
from chupke import engine, levels, listen, sounds, studies
from db import store


# 180 clips of four human actors from Meta's Expresso recordings, judged by the second whisper judge (sounds.breath).
PEOPLE = dict(whisper=[30, 30], other=[0, 150])


def wilson(k, n, z=1.96):
    """95% range for a rate. Honest even with few clips."""
    if not n:
        return None
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0, mid - half), min(1, mid + half)]


def survival(rows, at):
    """Kaplan-Meier: the share of whispers still whispering after `at` seconds. A clip that ended without breaking
    counts for as long as it lasted, instead of being treated as a failure or thrown away. None past the longest clip."""
    alive = 1.0
    for t in sorted({t for t, broke in rows if broke and t <= at}):
        risk = sum(s >= t for s, _ in rows)
        alive *= 1 - sum(b and s == t for s, b in rows) / risk
    return None if at > max((s for s, _ in rows), default=0) and alive > 0 else alive


def rate(k, n):
    return dict(k=k, n=n, range=wilson(k, n))


def build(mode):
    con = engine.db()
    try:
        turns = [store.decode(r) for r in con.execute("SELECT * FROM chupke_turns WHERE mode=? AND source NOT IN ('calibration','demo') ORDER BY created_at DESC, rowid DESC", [mode])]
        again = defaultdict(list)
        for r in con.execute("SELECT * FROM chupke_retests ORDER BY id"):
            again[r["turn_id"]].append(dict(r))
        wishes = [dict(r) for r in con.execute("SELECT tag, COUNT(*) n FROM chupke_wishes WHERE mode=? GROUP BY tag ORDER BY n DESC, tag LIMIT 20", [mode])]
        ears = [dict(r) for r in con.execute("SELECT e.person, e.machine, e.part, e.turn_id FROM chupke_ears e JOIN chupke_turns t ON t.id=e.turn_id WHERE t.mode=?", [mode])]
    finally:
        con.close()
    for t in turns:
        t.pop("moments", None)
    everything = turns
    study = [dict(id=t["id"], arm=t["level"], voice=t["voice"], result=t["result"]) for t in turns if t["source"] == "study"]
    turns = [t for t in turns if t["source"] != "study"]  # a study breaks things on purpose
    of = {t["id"]: t for t in study}
    study_ears = [e | dict(arm=of[e["turn_id"]]["arm"], parts=len(of[e["turn_id"]]["result"]["parts"])) for e in ears if e["turn_id"] in of]
    fixed = [t for t in turns if t["source"] == "fixed"]
    same = {engine.FIXED[1]["hindi"], engine.FIXED[1]["english"]}  # the fixed test has the very same long line
    long = [dict(voice=t["voice"], lang=t["lang"], result=t["result"]) for t in everything if t["payload"]["text"] in same and t["source"] in ("study", "fixed")]

    styles = lambda t, state: [p for p in t["result"]["parts"] if p["asked"] == state and p["ok"] is not None]
    voices = []
    for v in sorted({(t["voice"], t["lang"]) for t in fixed}):
        mine = [t for t in fixed if (t["voice"], t["lang"]) == v and t["level"] != "ghost"]  # a cry changes how a voice whispers: see that line on its own
        lives = [x for t in mine if (x := levels.lifetime(t["result"]["parts"]))]
        w, s = [p for t in mine for p in styles(t, "whisper")], [p for t in mine for p in styles(t, "shout")]
        voices.append(dict(voice=v[0], lang=v[1], clips=len(mine), whisper=rate(sum(p["ok"] for p in w), len(w)), shout=rate(sum(p["ok"] for p in s), len(s)),
                           lasts=[survival(lives, at) if lives else None for at in (2, 4, 6, 8, 10)]))
    lines = []
    for f in engine.FIXED:
        mine = [t for t in fixed if t["payload"]["text"] in (f["hindi"], f["english"])]
        ps = [t for t in mine if t["result"]["parts"]]
        ok = [t for t in ps if all(p["ok"] is not None for p in t["result"]["parts"])]
        lost = [t for t in mine if t["transcript"] is not None]
        # Does the whisper fade as the line goes on? One rate for each sentence, first to last.
        order = [[p for t in ps if len(t["result"]["parts"]) > i and (p := t["result"]["parts"][i])["ok"] is not None] for i in range(len(levels.read(f["hindi"])[0]))]
        lines.append(dict(name=f["name"], order=[rate(sum(p["ok"] for p in x), len(x)) for x in order], style=rate(sum(all(p["ok"] for p in t["result"]["parts"]) for t in ok), len(ok)),
                          words=rate(sum(all(x["heard"] for x in t["result"]["facts"]) for t in lost), len(lost))))

    # Sounds that are not words, from every clip of the fixed test.
    noises, made = [], [s for t in fixed for s in t["result"].get("sounds", [])]
    for k in sounds.KINDS:
        mine = [s for s in made if s["kind"] == k]
        known = [s for s in mine if s["status"] != "unclear"]
        noises.append(dict(kind=k, right=rate(sum(s["status"] == "ok" for s in known), len(known)), unclear=len(mine) - len(known),
                           **{x: sum(s["status"] == x for s in mine) for x in ("missing", "moved", "other")}))

    bugs = []
    for t in turns:
        if t["fault"] != "voice":
            continue
        same = [r for r in again[t["id"]] if r["kind"] == "same" and r["failed"] is not None]
        plain = next((r for r in again[t["id"]] if r["kind"] == "plain" and r["failed"] is not None), None)
        k, n = 1 + sum(r["failed"] for r in same), 1 + len(same)
        cause = "voice"
        if t["kind"] == "words":
            cause = "voice or transcription" if not plain or not plain["failed"] else "transcription or wording, since it also fails with no tags"
        bugs.append(dict(id=t["id"], source=t["source"], level=t["level"], lang=t["lang"], voice=t["voice"], text=t["payload"]["text"], pace=t["payload"]["pace"],
                         kind=t["kind"], detail=t["result"]["detail"], transcript=t["transcript"], request_id=t["request_id"], warnings=t["warnings"],
                         failed=k, tries=n, repeats=sum(r["failed"] for r in same), retests=len(same), cause=cause, clips=[r["id"] for r in same if r["failed"]]))
    # Rank by how often the retests failed. The first clip is left out: it is only here because it failed.
    bugs.sort(key=lambda b: (-(wilson(b["repeats"], b["retests"]) or [0])[0], b["retests"] == 0))

    # One line that breaks on five voices is one bug, not five.
    seen, kept = {}, []
    for b in bugs:
        first = seen.get((b["text"], b["kind"]))
        if first:
            first["also"] += b["voice"] != first["voice"] and b["voice"] not in first["others"]
            first["others"].append(b["voice"])
        else:
            seen[b["text"], b["kind"]] = b
            b.update(also=0, others=[])
            kept.append(b)
    one_offs = sum(b["retests"] >= 3 and not b["repeats"] for b in kept)  # it never happened again: bad luck, not a bug
    bugs = [b for b in kept if b["retests"] < 3 or b["repeats"]]

    # What made a repeating slip go away, one change at a time.
    cures = []
    for fix, name in engine.FIXES.items():
        done = [r for t in turns for r in again[t["id"]] if r["kind"] == f"fix:{fix}" and r["failed"] is not None]
        if done:
            cures.append(dict(name=name, slips=len({r["turn_id"] for r in done}), **rate(sum(not r["failed"] for r in done), len(done))))
    cures.sort(key=lambda c: -c["range"][0])
    tried = {t["id"] for t in turns if any(r["kind"].startswith("fix:") for r in again[t["id"]])}
    same = [r for i in tried for r in again[i] if r["kind"] == "same" and r["failed"] is not None]

    def ear_check(rows):
        agree = [e for e in rows if e["person"] != "mixed"]
        return dict(**rate(sum(e["person"] == e["machine"] for e in agree), len(agree)), mixed=len(rows) - len(agree))
    played = [t for t in turns if t["source"] == "game"]
    return dict(mode=mode, answers=studies.answers(study, rate, study_ears), hold=studies.hold(long, rate), cures=cures, uncured=rate(sum(not r["failed"] for r in same), len(same)), people=PEOPLE, totals=dict(study=len(study), turns=len(played), fixed=len(fixed), voice_slips=sum(t["fault"] == "voice" for t in played),
                                       player_mistakes=sum(t["fault"] == "you" for t in played), unclear=sum(t["fault"] == "nobody" for t in played)),
                voices=voices, lines=lines, noises=noises, bugs=bugs[:60], one_offs=one_offs, wishes=wishes, lasts_at=[2, 4, 6, 8, 10],
                ears=ear_check([e for e in ears if e["part"] >= 0]), sound_ears=ear_check([e for e in ears if e["part"] < 0]),
                detector=json.loads(listen.WEIGHTS.read_text())["test"], sound_detector=json.loads(sounds.WEIGHTS.read_text())["test"], fixed=engine.studio.fixed)


def pct(r):
    return "not tested" if not r["n"] else f"{r['k']} of {r['n']} ({r['range'][0]:.0%} to {r['range'][1]:.0%})"


def markdown(r):
    cell = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
    d = r["detector"]
    right = sum(d["clip"][i][i] for i in range(3))
    out = ["# Chupke: findings on Sarvam's latest TTS model" if r["mode"] == "sarvam" else "# Chupke: PRACTICE VOICE, not Sarvam", "",
           "Ranges are 95% confidence ranges. Voices and lines are compared only on the fixed test, where every voice gets the same lines.", "",
           "## What we found", ""]
    for a in r["answers"]:
        if a["verdict"] == "none":
            continue
        out += [f"### {a['ask']}", "", a["text"], "", f"- {a['a']['name']}: {pct(a['a'])}", f"- {a['b']['name']}: {pct(a['b'])}",
                f"- Worse on {a['worse_in']} of {a['voices']} voices. Luck alone would give a gap this big {a['luck']:.1%} of the time. Left out as too close to call: {a['unsure']}."]
        e = a["ear"]
        out += [f"- By ear, not knowing which line it was: people heard a whisper in {e['a']['k']} of {e['a']['n']} and {e['b']['k']} of {e['b']['n']}."] if e["a"]["n"] or e["b"]["n"] else []
        out += [f"- What to do: {a['tip']}"] if a["tip"] else []
        out += [""]
    if r["hold"]["voices"]:
        n = max(len(v["each"]) for v in r["hold"]["voices"])
        out += ["## Which voices can hold a whisper?", "", "The same five sentences with one whisper tag. Each cell counts the takes where that sentence was still a whisper."]
        out += [f"Voices would differ this much by luck {r['hold']['luck']:.1%} of the time."] if r["hold"]["luck"] is not None else []
        out += ["", "| Voice | Language | " + " | ".join(f"Sentence {i + 1}" for i in range(n)) + " |", "|---" * (n + 2) + "|"]
        out += [f"| {v['voice']} | {v['lang']} | " + " | ".join(f"{e['k']} of {e['n']}" if e["n"] else "too close to call" for e in v["each"]) + " |" for v in r["hold"]["voices"]] + [""]
    if r["cures"]:
        out += ["## What makes a repeating slip go away", "", f"Sending the identical request again worked in {pct(r['uncured'])}.", ""] + [f"- With {c['name']}: {pct(c)}" for c in r["cures"]] + [""]
    out += ["## How far to trust this", "",
           "- Each question changes one thing between two lines, on the same voices. Numbers count clips. Luck is worked out per voice, and the bar rises with the number of questions.",
           f"- A whisper is only called missing when two separate judges agree. On recordings of human actors the second judge heard {r['people']['whisper'][0]} of {r['people']['whisper'][1]} whispers, and called {r['people']['other'][0]} of {r['people']['other'][1]} other clips a whisper.",
           f"- The listener matched the requested style on {right} of {d['clips']} public clips, always on voices it had not learned from. The labels are the tags that were requested, not human opinions.",
           f"- People agreed with it on {pct(r['ears'])} clips in our blind listening check." if r["ears"]["n"] else "- Our own blind listening check has not been done yet.", "",
           "## Voices, on the fixed test", "", "| Voice | Language | Whispered when asked | Shouted when asked | Still whispering after 2 s | 4 s | 6 s | 8 s |", "|---|---|---|---|---|---|---|---|"]
    show = lambda x: "no data" if x is None else f"{x:.0%}"
    out += [f"| {v['voice']} | {v['lang']} | {pct(v['whisper'])} | {pct(v['shout'])} | " + " | ".join(show(x) for x in v["lasts"][:4]) + " |" for v in r["voices"]]
    out += ["", "## Lines, on the fixed test", "", "| Line | Style as asked | Key words heard |", "|---|---|---|"]
    out += [f"| {x['name']} | {pct(x['style'])} | {pct(x['words'])} |" for x in r["lines"]]
    long = [x for x in r["lines"] if len(x["order"]) > 2 and any(o["n"] for o in x["order"])]
    if long:
        n = max(len(x["order"]) for x in long)
        out += ["", "## Does the whisper fade? Sentences still whispered, first to last", "", "| Line | " + " | ".join(f"Sentence {i + 1}" for i in range(n)) + " |", "|---" * (n + 1) + "|"]
        out += [f"| {x['name']} | " + " | ".join(pct(o) for o in x["order"]) + " |" for x in long]
    if any(x["right"]["n"] or x["unclear"] for x in r["noises"]):
        d = r["sound_detector"]
        sure = [sum(row[:4]) for row in d["clip"]]
        out += ["", "## Laughs, cries, sighs and coughs, on the fixed test", "",
                f"The sound check was sure about {sum(sure)} of {d['clips']} test sounds, and right on {sum(row[i] for i, row in enumerate(d['clip']))} of those, always on voices it had not learned from."
                + (f" People agreed with it on {pct(r['sound_ears'])} sounds in our blind listening check." if r["sound_ears"]["n"] else " Nobody has checked these by ear yet."), "",
                "| Sound | Right sound, right place | Missing | Wrong place | Sounded like something else | Could not tell |", "|---|---|---|---|---|---|"]
        out += [f"| {x['kind']} | {pct(x['right'])} | {x['missing']} | {x['moved']} | {x['other']} | {x['unclear']} |" for x in r["noises"]]
    out += ["", "## Possible bugs, most repeatable first", ""]
    for b in r["bugs"][:15]:
        out += [f"### {b['voice']}, {b['lang']}: {b['detail']}", "", *([f"- The same line also went wrong on {b['also']} other voices"] if b["also"] else []), f"- Failed again in {b['repeats']} of {b['retests']} retests of the identical request" if b["retests"] else "- Not retested",
                f"- Likely cause: {b['cause']}", f"- Request ID: `{b['request_id']}`, pace {b['pace']}, warnings: {b['warnings'] or 'none'}",
                f"- Heard: {b['transcript'] or 'not transcribed'}", "", "```text", b["text"], "```", ""]
    out += ["None yet.", ""] if not r["bugs"] else []
    out += [f"Left out: {r['one_offs']} that never went wrong again when retested.", ""] if r["one_offs"] else []
    out += ["## Tags players tried that do not exist", ""] + ([f"- `{cell(w['tag'])}`: {w['n']}" for w in r["wishes"]] or ["None yet."])
    return "\n".join(out) + "\n"
