"""python -m narrate: plants mistakes in a chapter of every language and counts what is caught and repaired. Offline, no credits."""
import asyncio
import time

import yaml

import config
from narrate import repair, script
from narrate.mock import MARKS, MockVoice, plant


def stories():
    """The short stories, then a chapter in every language."""
    return [x for f in ("narrate.yaml", "literature.yaml") for x in yaml.safe_load((config.ROOT / "cases" / f).read_text())]


def tally(result, faults):
    """What was planted, what was found, and what was flagged where nothing was planted."""
    kinds = lambda issues: {i["kind"] for i in issues}
    marked = {n for n, d in enumerate(result.parts) if any(m in d.part for m in MARKS)}
    expected = {n: faults.get(n, "markup") for n in [*faults, *(marked - set(faults))]}
    return dict(planted=len(expected), caught=sum(k in kinds(result.parts[n].before) for n, k in expected.items()), fixed=sum(k in kinds(result.parts[n].before) and not result.parts[n].after for n, k in expected.items()),
                false=sum(bool(d.before) for n, d in enumerate(result.parts) if n not in expected), clean=len(result.parts) - len(expected))


async def main():
    total = {}
    print(f"{'story':<34}{'parts':>6}{'planted':>9}{'caught':>8}{'fixed':>7}{'false alarms':>14}{'extra text':>12}")
    for s in stories():
        parts, start = script.parts(s["text"]), time.time()
        faults = plant(parts)
        r = await repair.narrate(MockVoice(s["lang"], parts, faults), s["text"])
        t = tally(r, faults) | dict(parts=len(parts), first=r.sent["first"], repair=r.sent["repair"])
        total = {k: total.get(k, 0) + v for k, v in t.items()}
        show(f"{s['lang']}: {s['name']}"[:32], t, time.time() - start)
        for n, d in enumerate(r.parts):
            if n in faults and faults[n] not in {i["kind"] for i in d.before}:
                print("   check part", n + 1, "planted:", faults.get(n), "found:", [(i["kind"], i["note"][:70]) for i in d.before])
    show("all", total, None)


def show(name, t, seconds):
    print(f"{name:<34}{t['parts']:>6}{t['planted']:>9}{t['caught']:>8}{t['fixed']:>7}{t['false']:>8} of {t['clean']:<3}{t['repair'] / t['first']:>11.0%}" + (f"  {seconds:.1f} s" if seconds else ""))


if __name__ == "__main__":
    asyncio.run(main())
