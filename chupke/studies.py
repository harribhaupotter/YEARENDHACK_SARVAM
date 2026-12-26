"""Questions, not tables. Each study changes ONE thing between two lines, on every voice, so the answer has a cause.

The clips of a study are never used for anything else. The numbers of voices and takes are fixed before the run.
"""
import itertools
import random
from collections import defaultdict

GHOST = dict(hindi=("यहाँ से चले जाओ।", "यह मेरी हवेली है।"), english=("Leave this place.", "This house is mine."))
LONG = dict(hindi="धीरे चलो, मीरा। तीनों पहरेदार सो रहे हैं। चाबी दीये के नीचे रखी है। दीया सीढ़ियों के पास है। ", english="Walk slowly, Meera. All three guards are asleep. The key is under the lamp. The lamp is near the stairs. ")
LAST = dict(hindi="वहीं मेरा इंतज़ार करना।", english="Wait for me right there.")


def both(f):
    return {lang: f(lang) for lang in ("hindi", "english")}


def ghost(pattern):
    return both(lambda x: pattern.format(*GHOST[x]))


ARMS = {
    "plain": ghost("<whisper>{} {}"),
    "cry": ghost("[CRY] <whisper>{} {}"),
    "laugh": ghost("[LAUGH] <whisper>{} {}"),
    "long": both(lambda x: "<whisper>" + LONG[x] + LAST[x]),
    "alone": both(lambda x: "<whisper>" + LAST[x]),
    "digits": dict(hindi="<whisper>मीरा, कोड है 4 7 1 5।", english="<whisper>Meera, the code is 4 7 1 5."),
    "spelled": dict(hindi="<whisper>मीरा, कोड है चार सात एक पाँच।", english="<whisper>Meera, the code is four seven one five."),
    "wall": dict(hindi="<whisper>मीरा, पुरानी दीवार के पास रुको।", english="<whisper>Meera, wait beside the old wall."),
    "inside": ghost("<whisper>[CRY] {} {}"),
    "between": ghost("<whisper>{} [CRY] {}"),
    "again": ghost("<whisper>{} [CRY] <whisper>{}"),
    "cry_first": ghost("[CRY] {} {}"),
    "cry_middle": ghost("{} [CRY] {}"),
}
# a is the suspect, b is the same thing without it. measure: whisper (every sentence), last (only the last one) or cry.
QUESTIONS = [
    dict(id="cry", say="A cry before a whisper stops the whisper.", a="cry", b="plain", measure="whisper", ask="Does a cry stop a voice from whispering?", a_name="With [CRY] first", b_name="Without it",
         yes="Yes. Put a cry in front, and the voices stop whispering the same words.", no="We found no proof of that. The same words were whispered about as often with a cry in front.",
         tip="Until this is fixed, send the cry and the whisper as two requests."),
    dict(id="laugh", say="A laugh before a whisper does the same.", a="laugh", b="plain", measure="whisper", ask="Is it only crying, or does a laugh do it too?", a_name="With [LAUGH] first", b_name="Without it",
         yes="A laugh does it too, so the problem is a sound before a whisper, not crying itself.", no="We found no proof that a laugh does it.",
         tip="Test every sound tag in front of every style tag."),
    dict(id="order", a="cry", b="inside", measure="whisper", ask="Does writing the whisper tag before the cry help?", a_name="[CRY] <whisper>", b_name="<whisper> [CRY]",
         yes="Yes. The order of the two tags decides it: the whisper survives more often when its tag comes first.", no="We found no proof that the order of the two tags matters.",
         tip="Write the style tag first, then the sound."),
    dict(id="between", say="A cry in the middle of a whispered line ends the whisper.", a="between", b="plain", measure="last", ask="Does a cry in the middle end a whisper?", a_name="Second sentence, after a [CRY]", b_name="The same sentence, no cry",
         yes="Yes. The voice whispers the first sentence, cries, and then often forgets to whisper.", no="We found no proof of that. The whisper came back after the cry.",
         tip="Send the part after the cry as its own request."),
    dict(id="again", a="between", b="again", measure="last", ask="Does a second whisper tag after the cry bring it back?", a_name="[CRY] and no new tag", b_name="[CRY] <whisper>",
         yes="Yes. The whisper comes back more often when it is asked for again.", no="We found no proof that it helps. Asking again after the cry did about as well as not asking.",
         tip="Repeat the style tag after every sound."),
    dict(id="fade", say="A whisper fades during a long line.", a="long", b="alone", measure="last", ask="Does a whisper fade during a long line?", a_name="Fifth sentence of a long line", b_name="The same sentence alone",
         yes="Yes. The same sentence is whispered less often at the end of a long line than on its own.", no="We found no proof of that. The sentence did about as well at the end of a long line.",
         tip="Send one or two sentences at a time when the whisper matters."),
    dict(id="digits", a="digits", b="wall", measure="whisper", ask="Do numbers break a whisper?", a_name="Line with four digits", b_name="A similar line, no numbers",
         yes="Yes. A line with digits is whispered less often than one without.", no="We found no proof of that. Lines with and without digits were whispered about as often.",
         tip="Check whispered codes and phone numbers by ear."),
    dict(id="spelled", a="digits", b="spelled", measure="whisper", ask="Does writing numbers as words help the whisper?", a_name="4 7 1 5", b_name="four seven one five",
         yes="Yes. The same code is whispered more often when it is written in words.", no="We found no proof that it helps.",
         tip="Write whispered numbers as words."),
    dict(id="place", a="cry_first", b="cry_middle", measure="cry", ask="Do cries go missing more at the start of a line?", a_name="[CRY] at the start", b_name="[CRY] in the middle",
         yes="Yes. A cry at the very start is dropped more often than one between two sentences.", no="We found no proof of that. Cries came about as often in both places.",
         tip="Put the cry between two sentences."),
]
DEALS = 5000
LEVEL = dict(id="study", facts=[], guards=[0.5], need=None, par=99)


def counts(arm, i, n):
    """Is sentence i of n one that a whisper question is decided on?"""
    return any(arm in (q["a"], q["b"]) and (q["measure"] == "whisper" and i >= 0 or q["measure"] == "last" and i == n - 1) for q in QUESTIONS)


def by_ear(q, ears):
    """What people heard in the clips behind one question, without knowing which line they came from."""
    out = {}
    for side in "ab":
        got = [e["person"] == "whisper" for e in ears if e["arm"] == q[side] and e["person"] != "mixed" and e["part"] >= 0
               and (q["measure"] == "whisper" or q["measure"] == "last" and e["part"] == e["parts"] - 1)]
        out[side] = dict(k=sum(got), n=len(got))
    return out


def passed(result, measure):
    """Did this clip do what was asked? None when the judges were not sure."""
    if measure == "cry":
        s = result["sounds"][0]
        return False if s["status"] == "missing" else None if s["start"] is None else s["status"] != "moved"
    parts = result["parts"][-1:] if measure == "last" else result["parts"]
    if any(p["ok"] is False for p in parts):
        return False
    return None if not parts or any(p["ok"] is None for p in parts) else True


def chance(pairs):
    """How often luck alone would give a gap this big. Every voice counts once, and its two lines are swapped in every possible way."""
    gaps = [b - a for a, b in pairs if a != b]
    if not gaps:
        return 1.0
    seen = abs(sum(gaps)) - 1e-9
    return sum(abs(sum(g * s for g, s in zip(gaps, signs))) >= seen for signs in itertools.product((1, -1), repeat=len(gaps))) / 2 ** len(gaps)


def answer(q, clips, rate):
    """clips: [{arm, voice, result, id}]."""
    got = {side: defaultdict(list) for side in "ab"}
    sample, unsure = defaultdict(dict), 0
    for c in clips:
        for side in "ab":
            if c["arm"] == q[side]:
                ok = passed(c["result"], q["measure"])
                unsure += ok is None
                if ok is not None:
                    got[side][c["voice"]].append(ok)
                    sample[side, ok].setdefault(c["voice"], c["id"])
    count = lambda side: rate(sum(map(sum, got[side].values())), sum(map(len, got[side].values())))
    a, b = count("a"), count("b")
    pairs = [(sum(got["a"][v]) / len(got["a"][v]), sum(got["b"][v]) / len(got["b"][v])) for v in sorted(set(got["a"]) & set(got["b"]))]
    luck = chance(pairs) if pairs else None
    worse = bool(pairs) and sum(y - x for x, y in pairs) > 0
    bad, good = sample["a", False], sample["b", True]
    both = [v for v in bad if v in good]  # the same voice twice makes the fairest listening
    listen = [dict(voice=v, bad=bad[v], good=good[v]) for v in both] or [dict(voice=None, bad=next(iter(bad.values()), None), good=next(iter(good.values()), None))]
    return dict(id=q["id"], say=q.get("say"), ask=q["ask"], worse=worse,
                a=dict(name=q["a_name"], **a), b=dict(name=q["b_name"], **b), luck=luck, voices=len(pairs), unsure=unsure,
                worse_in=sum(x < y for x, y in pairs), listen=listen[:3])


def answers(clips, rate, ears=()):
    """Every question, strongest answer first. Asking many questions at once finds something by luck sooner or later,
    so the bar for "clear" rises with the number of questions (Holm's method)."""
    out = [answer(q, clips, rate) | dict(ear=by_ear(q, ears), yes=q["yes"], no=q["no"], tip=q["tip"]) for q in QUESTIONS]
    ready, firm = sorted((a for a in out if a["voices"] >= 5), key=lambda a: a["luck"]), True
    for i, a in enumerate(ready):
        firm = firm and a["luck"] <= 0.05 / (len(ready) - i)
        a["verdict"] = "clear" if firm and a["worse"] else "hint" if a["worse"] and a["luck"] <= 0.2 else "no"
    for a in out:
        a.setdefault("verdict", "none")
        yes, no, sure = a.pop("yes"), a.pop("no"), a["verdict"]
        a["text"] = {"clear": yes, "hint": "Probably, but not proven yet. " + yes.removeprefix("Yes. "), "no": no, "none": "Not tested on enough voices yet."}[sure]
        if sure in ("no", "none"):
            a["tip"] = None
    return sorted(out, key=lambda a: ("clear", "hint", "no", "none").index(a["verdict"]))


def hold(clips, rate):
    """Which voices can keep a whisper going? One row for each voice, one number for each sentence of the same long line."""
    rows, last = defaultdict(list), defaultdict(list)
    for c in clips:
        rows[c["voice"], c["lang"]].append([p["ok"] for p in c["result"]["parts"]])
    out = []
    for (voice, lang), takes in rows.items():
        each = [[t[i] for t in takes if len(t) > i and t[i] is not None] for i in range(max(map(len, takes)))]
        last[voice] = each[-1]
        out.append(dict(voice=voice, lang=lang, takes=len(takes), each=[rate(sum(x), len(x)) for x in each]))
    out.sort(key=lambda v: -sum(e["k"] / e["n"] if e["n"] else 0 for e in v["each"]))
    # Would voices differ this much if the voice did not matter? Deal the same results to the voices at random and see.
    sizes, pool = [len(x) for x in last.values() if x], [ok for x in last.values() for ok in x]
    spread = lambda xs: sum(sum(x) ** 2 / len(x) for x in xs)
    seen, dice, hits = spread([x for x in last.values() if x]), random.Random(0), 0
    for _ in range(DEALS if len(sizes) > 1 else 0):
        dice.shuffle(pool)
        at = iter(pool)
        hits += spread([[next(at) for _ in range(n)] for n in sizes]) >= seen - 1e-9
    return dict(voices=out, luck=(hits + 1) / (DEALS + 1) if len(sizes) > 1 else None)
