"""Which clip somebody hears next, and what all the answers say together.

Rules that keep the answers honest:
- the words are hidden until the answer is in, and the page is never told what the right answer was before that
- nobody gets the same clip twice, and the clip with the fewest answers comes first
- about one clip in six is a control with a known answer. It checks the listener, so controls are never counted for the voice
- a listener with 4 or more controls and under 75% of them right is left out. This was fixed before the first answer came in
"""
import random
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from chupke.report import rate
from db import store
from hear import bank

KINDS = ("code", "fade", "sound", "emotion", "join")
WORDS = yaml.safe_load(Path(__file__).with_name("words.yaml").read_text())
OPTIONS = dict(fade=("1", "2", "3", "4", "never"), sound=(*bank.SOUNDS, "none"), emotion=(*bank.FEELINGS, "neutral"), join=("1", "2"))
CHANCE = dict(code=1 / 10_000, sound=1 / 5, emotion=1 / 6, join=1 / 2)
CONTROL_SHARE, MIN_CONTROLS, PASS = 1 / 6, 4, 0.75
ENOUGH = 5  # people per clip before its answer counts as settled


def pick(lang, player, kinds=KINDS, rng=random):
    """The next clip for this person, or None."""
    con = bank.db()
    try:
        rows = con.execute("""SELECT c.id, c.kind, c.control, c.detail_json, (SELECT COUNT(*) FROM hear_answers a WHERE a.clip_id=c.id) n FROM hear_clips c
                              WHERE c.lang=? AND c.id NOT IN (SELECT clip_id FROM hear_answers WHERE player=?)""", [lang, player]).fetchall()
        place = con.execute("SELECT COUNT(*) FROM hear_answers WHERE player=?", [player]).fetchone()[0]
    finally:
        con.close()
    by = defaultdict(list)
    for r in rows:
        if r["kind"] in kinds:
            by[r["kind"]].append(r)
    if not by:
        return None
    pool = by[rng.choice(sorted(by))]
    tests, controls = [r for r in pool if not r["control"]], [r for r in pool if r["control"]]
    pool = controls if controls and (not tests or rng.random() < CONTROL_SHARE) else tests
    least = min(r["n"] for r in pool)
    r = rng.choice([r for r in pool if r["n"] == least])
    spans = store.decode(r)["detail"].get("spans") if r["kind"] == "fade" else None
    return dict(id=r["id"], kind=r["kind"], options=OPTIONS.get(r["kind"]), spans=spans, sides=2 if r["kind"] == "join" else 1, place=place)


def fits(kind, answer):
    return answer in OPTIONS[kind] if kind in OPTIONS else len(answer) == 4 and answer.isdigit()


def good_listeners(rows):
    """People who passed the controls, or who have not had enough of them yet."""
    seen = defaultdict(list)
    for r in rows:
        if r["control"]:
            seen[r["player"]].append(r["answer"] == r["truth"])
    return {r["player"] for r in rows} - {p for p, oks in seen.items() if len(oks) >= MIN_CONTROLS and sum(oks) / len(oks) < PASS}


def agreement(rows):
    """Share of pairs of people who gave the same answer to the same clip."""
    by, same, pairs = defaultdict(list), 0, 0
    for r in rows:
        by[r["clip"]].append(r["answer"])
    for answers in by.values():
        n = len(answers)
        pairs += n * (n - 1) // 2
        same += sum(c * (c - 1) // 2 for c in Counter(answers).values())
    return dict(k=same, n=pairs)


def tally(rows):
    """One kind of clip: [{clip, arm, truth, machine, answer, ...}] without controls."""
    kind = rows[0]["kind"]
    out = dict(answers=len(rows), people=len({r["player"] for r in rows}), clips=len({r["clip"] for r in rows}), agree=agreement(rows))
    known = [r for r in rows if r["truth"] is not None]
    if known:
        out["right"] = rate(sum(r["answer"] == r["truth"] for r in known), len(known))
        out["chance"] = CHANCE[kind]
    judged = [r for r in rows if r["machine"] is not None]
    if judged:
        out["machine"] = rate(sum(r["answer"] == r["machine"] for r in judged), len(judged))
    if kind == "fade":
        out["held"] = rate(sum(r["answer"] == "never" for r in rows), len(rows))
    if kind != "join":
        table = defaultdict(Counter)
        for r in rows:
            table[r["arm"]][r["answer"] if kind != "code" else "right" if r["answer"] == r["truth"] else "wrong"] += 1
        out["table"] = {a: dict(c) for a, c in sorted(table.items())}
    return out


def results():
    con = bank.db()
    try:
        rows = [dict(r) for r in con.execute("""SELECT a.player, a.native, a.answer, a.origin, c.id clip, c.kind, c.lang, c.voice, c.arm, c.control, c.truth, c.machine
                                                FROM hear_answers a JOIN hear_clips c ON c.id=a.clip_id""")]
        have = Counter()
        machine = defaultdict(Counter)
        for r in con.execute("SELECT kind, lang, arm, control, truth, machine FROM hear_clips"):
            have[r["kind"]] += 1
            if r["kind"] in ("fade", "sound", "code") and not r["control"]:
                m = r["machine"]
                machine[r["kind"], r["arm"]]["unclear" if m is None else "right" if m == (r["truth"] or "never") else "wrong"] += 1
    finally:
        con.close()
    ok = good_listeners(rows)
    use = [r for r in rows if r["player"] in ok and not r["control"]]
    controls = [r for r in rows if r["control"]]
    return dict(clips=dict(have), people=len({r["player"] for r in rows}), left_out=len({r["player"] for r in rows} - ok), controls=rate(sum(r["answer"] == r["truth"] for r in controls), len(controls)),
                kinds={k: tally(x) for k in KINDS if (x := [r for r in use if r["kind"] == k])},
                langs={lang: tally_langs([r for r in use if r["lang"] == lang]) for lang in sorted({r["lang"] for r in use})},
                machine=[dict(kind=k, arm=a, **{s: c[s] for s in ("right", "wrong", "unclear")}) for (k, a), c in sorted(machine.items())])


def tally_langs(rows):
    return {k: tally(x) for k in KINDS if (x := [r for r in rows if r["kind"] == k])}
