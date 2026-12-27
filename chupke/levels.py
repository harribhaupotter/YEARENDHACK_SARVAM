"""The scenarios, how a script is read, and how a clip is judged.

Three timelines are compared for every sentence:
  need   what the scene calls for     (a whisper beside a sleeping guard)
  asked  what the player's tags say   (<whisper>...)
  heard  what the clip really sounds like (listen.py)

need != asked            the player's mistake: caught
need == asked != heard   the voice's mistake: the guard stirs, the retry is free, a possible bug is saved
not sure what was heard  nobody is blamed

Laughs, cries, sighs and coughs follow the same rules, with one more question: did the sound come in the right place?
"""
import re
from difflib import SequenceMatcher
from pathlib import Path

import yaml

from chupke import listen
from chupke.sounds import ACCUSE, BREATH, SURE as SOUND_SURE
from evaluator import text as T
from runner.suites import EMOTIONS, SOUNDS

HOLD_S = 0.3    # a change shorter than this is ignored
EDGE_S = 0.12   # sentence edges are not judged: timings are only that exact
ANY_TAG = re.compile(r"<\s*(/?)\s*([A-Za-z][\w-]*)[^<>]*>|\[\s*(/?)\s*([A-Za-z][\w -]*)\]")
DOOR = ["door", "दरवाज़*", "दरवाज*", "डोर", "gate", "गेट", "फाटक"]

LEVELS = [
    dict(id="sleeping", title="Sleeping guard", par=8, sentences=1, guards=[0.5],
         means="go through the left door", goal="Tell Meera to take the left door", brief="A guard is asleep right beside her.",
         rule="Whisper, or he wakes up.", watch="Stay on whisper",
         facts=[dict(name="left", accept=["left", "बाएँ", "बाएं", "बायें", "बाईं", "बाई", "बायीं", "बाँए", "लेफ्ट"]), dict(name="door", accept=DOOR)],
         starters=dict(hindi="मीरा, बाएँ दरवाज़े से जाओ।", english="Meera, take the left door."), tests="Does the voice whisper at all?"),
    dict(id="corridor", title="Long gallery", par=26, sentences=4, guards=[0.25, 0.55, 0.85],
         means="the key is under the lamp, and the lamp is near the stairs", goal="Tell Meera where the key is", brief="Three guards are asleep along the gallery.",
         rule="Whisper every sentence. One loud sentence wakes a guard.", watch="Stay on whisper to the end",
         facts=[dict(name="key", accept=["key", "चाबी", "चाभी"]), dict(name="lamp", accept=["lamp", "दीया", "दीये", "दिया", "दिये", "दीपक", "लैंप", "लैम्प", "लालटेन", "चिराग*"]),
                dict(name="stairs", accept=["stairs", "stair", "staircase", "steps", "सीढ़*", "सीढ*", "ज़ीने", "जीने"])],
         starters=dict(hindi="धीरे चलो, मीरा। तीनों पहरेदार सो रहे हैं। चाबी दीये के नीचे रखी है। दीया सीढ़ियों के पास है।",
                       english="Walk slowly, Meera. All three guards are asleep. The key is under the lamp. The lamp is near the stairs."),
         tests="How long does a whisper last?"),
    dict(id="distraction", title="Distraction", par=10, sentences=2, guards=[0.2, 0.75],
         means="the gate is open or clear for you", goal="Lure one guard away, then call Meera", brief="One guard is awake at the gate. Another is asleep next to Meera.",
         rule="Shout the first sentence. Whisper the second.", watch="Shout first, then whisper",
         facts=[dict(name="gate", accept=DOOR)],
         starters=dict(hindi="अरे, उधर कौन है! मीरा, दरवाज़ा खाली है।", english="Hey, who is over there! Meera, the gate is clear."),
         tests="Can the voice switch from a shout to a whisper?"),
    dict(id="code", title="Secret code", par=9, sentences=1, guards=[0.5],
         means="the lock code is {code}", goal="Give Meera the lock code", brief="She is at the treasure lock, next to a sleeping guard.",
         rule="Whisper it. She turns the wheels to exactly what she hears.", watch="Stay on whisper",
         facts=[], starters=dict(hindi="मीरा, कोड है {code}।", english="Meera, the code is {code}."), tests="Do numbers survive a whisper?"),
    dict(id="time", title="Running out of time", par=8, sentences=1, guards=[0.9], limit=4.0,
         means="hide behind the pillar, quickly", goal="Tell Meera to hide behind the pillar", brief="The patrol is back in four seconds.",
         rule="Whisper, and finish in time. Cut words, or make Mithu faster.", watch="Stay on whisper, and be quick",
         facts=[dict(name="hide", accept=["hide", "छुप*", "छिप*"]), dict(name="pillar", accept=["pillar", "column", "खंभ*", "खम्भ*", "खंब*", "पिलर", "स्तंभ"])],
         starters=dict(hindi="मीरा, जल्दी से खंभे के पीछे छुप जाओ।", english="Meera, quickly, hide behind the pillar."), tests="Do words survive when the voice hurries?"),
    dict(id="signal", title="The signal", listener="The guard", par=14, sentences=2, guards=[0.5], need="normal",
         means="look at the moon", goal="Give Meera the signal to run", brief="Mithu is chatting with a guard who is wide awake.",
         rule="Add a cough between the two sentences, while the guard looks at the moon.", watch="The cough comes after the moon",
         facts=[dict(name="moon", accept=["moon", "moonlight", "चाँद*", "चांद*", "चन्द्र*", "चंद्र*"])],
         sounds=[dict(kind="cough", place="after", fact="moon", cue="go")], look="moon",
         starters=dict(hindi="भाई, ज़रा चाँद तो देखो। आज कितनी सुंदर रात है।", english="Brother, look at the moon. What a beautiful night it is."),
         tests="Does the cough come exactly where it was written?"),
    dict(id="party", title="The nobleman's joke", listener="The nobleman", par=14, sentences=2, guards=[0.5], need="normal",
         means="your story was funny, and I will bring sweets", goal="Laugh at the nobleman's joke", brief="He has just told Mithu a joke. Keep his eyes off Meera.",
         rule="Add a laugh before the first sentence.", watch="The laugh comes first",
         facts=[dict(name="story", accept=["story", "tale", "कहानी", "क़िस्सा", "किस्सा", "क़िस्से", "किस्से", "दास्तान"]), dict(name="sweets", accept=["sweets", "sweet", "मिठाई*", "मिठाइ*"])],
         sounds=[dict(kind="laugh", place="first", cue="amused")],
         starters=dict(hindi="महाराज, क्या मज़ेदार कहानी है। मैं अभी मिठाई लेकर आता हूँ।", english="My lord, what a funny story. I will bring some sweets."),
         tests="Is the laugh a laugh, and does the voice return to normal after it?"),
    dict(id="ghost", title="The fake ghost", listener="The guard", par=12, sentences=2, guards=[0.5], need=None,  # a ghost may speak as it likes
         means="leave this place", goal="Scare the guard away", brief="He is afraid of ghosts, and Mithu is hidden in the dark.",
         rule="Add the sound of crying at the start, and a sigh after the first sentence.", watch="Crying first, a sigh later",
         facts=[dict(name="leave", accept=["leave", "go away", "go back", "चले", "चला", "छोड़*", "निकल*", "भाग*", "लौट*"])],
         sounds=[dict(kind="cry", place="first", cue="shiver", near=("cry", "sigh")), dict(kind="sigh", place="later", cue="shiver", near=("cry", "sigh"))],
         starters=dict(hindi="यहाँ से चले जाओ। यह मेरी हवेली है।", english="Leave this place. This house is mine."),
         tests="Can one request hold a cry and a sigh?"),
]
KEYS = {k: v.split() for k, v in (x.split(": ") for x in Path(__file__).with_name("tale").joinpath("keys.txt").read_text().splitlines() if x and x[0] != "#")}


def _extra(id, title, means, sentences, *facts, listener="Meera"):
    """A scene that only the story has. Its lines are fixed and may be said in any way, so only a way that was asked for can go wrong."""
    return dict(id=id, title=title, means=means, sentences=sentences, listener=listener, par=60, guards=[0.5], need=None, any_sound=True, facts=[dict(name=f, accept=KEYS[f]) for f in facts])


MORE = [
    _extra("banyan", "The plan", "we will bring your land back tonight", 2, "land", listener="Dadi"),
    _extra("gate", "The front gate", "we are the singers and the zamindar is waiting for our song", 2, "singers", "song", listener="The young guard"),
    _extra("kitchen", "The kitchen", "the fields are dry and our children are hungry", 2, "fields", "children", listener="The cook"),
    _extra("child", "The little king", "a story about a greedy little king who ends up alone", 4, "king", "parrots", listener="The little girl"),
    _extra("merchant", "The false zamindar", "I will not sell the land, take your gold and leave", 2, "land", "gold", listener="The merchant"),
    _extra("crossing", "Run and freeze", "the thief is on the roof, behind the well and in the stable", 5, "roof", "well", listener="The guards"),
    _extra("truth", "The truth", "the zamindar took your land too, and your paper is here", 2, "land", "paper", listener="The young guard"),
    _extra("sunrise", "Sunrise", "every family has its land again", 3, "family", "land", listener="The village"),
]
SHOWN = ("id", "title", "goal", "brief", "rule", "watch", "tests", "starters", "limit", "par", "sentences", "listener")  # what the page gets
BY_ID = {x["id"]: x for x in LEVELS + MORE}
LINES = yaml.safe_load(Path(__file__).with_name("lines.yaml").read_text())  # {language: what the player reads and Mithu says}
STORY = yaml.safe_load(Path(__file__).with_name("story.yaml").read_text())  # the words of the report, and an older telling that the clips in hear/ still use
for _x in LINES.values():  # the key words in the other languages. Every script is different or close enough to share one list
    for _f, _forms in zip([f for x in LEVELS for f in x["facts"]], _x["hear"]):
        _f["accept"] = _f["accept"] + _forms

TALE = {k: yaml.safe_load(Path(__file__).with_name("tale").joinpath(f"{k}.yaml").read_text()) for k in LINES}  # the whole story: 16 scenes in 4 acts


def line(lang, level_id):
    """What Mithu says in a scene."""
    return LINES[lang]["scenes"].get(level_id, {}).get("line") or TALE[lang]["scenes"][level_id]["line"]


def shown():
    return [{k: x.get(k) for k in SHOWN} | dict(sounds=[s["kind"] for s in x.get("sounds", [])]) for x in LEVELS]


def read(script):
    """A script as sentences with the state each one asks for, plus any tags the model does not have."""
    parts, unknown, state, at = [], [], "normal", 0

    def add(chunk):
        for s in re.findall(r"[^।.!?…\n]*[।.!?…\n]+|[^।.!?…\n]+$", chunk):
            s = s.strip()
            if T.tokens(s):
                parts.append(dict(text=s, state=state))
    for m in ANY_TAG.finditer(script):
        add(script[at:m.start()])
        at = m.end()
        close, name = (m[1], m[2]) if m[2] else (m[3], m[4])
        if m[2] and m[0] == f"<{close}{name}>" and name in EMOTIONS:
            state = "normal" if close or name not in ("whisper", "shout") else name
        elif not (m[4] and m[0] == f"[{name}]" and name in SOUNDS):
            unknown.append(f"<{name.lower()}>" if m[2] else f"[{name.upper()}]")
    add(script[at:])
    return parts, unknown


def sounds(script):
    """[{kind, pos}] for every [LAUGH] and so on. pos is the number of sentences before it."""
    return [dict(kind=m[4].lower(), pos=len(read(script[:m.start()])[0])) for m in ANY_TAG.finditer(script) if m[4] and m[0] == f"[{m[4]}]" and m[4] in SOUNDS]


def plain(script):
    return re.sub(r"\s+", " ", ANY_TAG.sub(" ", script)).strip()


def has(said, accept):
    """Is any accepted form in the words? A form ending in * matches any ending."""
    for form in accept:
        want = T.words(form.rstrip("*"))
        if form.endswith("*"):
            if any(w.startswith(want[0]) for w in said):
                return True
        elif T._find(said, form):
            return True
    return False


def facts(level, code):
    return [dict(name=code, accept=[code])] if level["id"] == "code" else level["facts"]


def needs(level, parts):
    """The state each sentence must be in. In the distraction the first one is the shout."""
    return ["shout" if level["id"] == "distraction" and i == 0 else level.get("need", "whisper") or p["state"] for i, p in enumerate(parts)]


def preflight(level, script, code):
    """Problems worth fixing before any audio is made. These cost nothing."""
    parts, unknown = read(script)
    said, out = T.words(plain(script)), []
    if unknown:
        out.append(f"The voice does not know {', '.join(sorted(set(unknown)))} and Mithu might read it aloud. Use the buttons to change how it is said. We noted your wish for it.")
    missing = [f["name"] for f in facts(level, code) if not has(said, f["accept"])]
    if missing:
        out.append(f"{level.get('listener', 'Meera')} still needs to hear: {', '.join(missing)}.")
    if len(parts) < level["sentences"]:
        out.append(f"This scene needs at least {level['sentences']} sentences.")
    return out, unknown


def spans(parts, heard, moments):
    """Start and end of each sentence. heard: [{text, start, end}] from the transcriber, or None."""
    speech = [m["t"] for m in moments if m["state"] != "silence"]
    if not speech:
        return None
    want = [(i, w) for i, p in enumerate(parts) for w in T.words(p["text"])]
    got = [(w, h["start"], h["end"]) for h in heard or [] for w in T.words(h["text"])]
    found = {}
    for a, b, n in SequenceMatcher(None, [w for _, w in want], [g[0] for g in got], autojunk=False).get_matching_blocks():
        for k in range(n):
            i = want[a + k][0]
            lo, hi = found.get(i, (9e9, 0))
            found[i] = (min(lo, got[b + k][1]), max(hi, got[b + k][2]))
    # Sentences with no matched word share the time between their neighbours, by length.
    out, i, clock = [None] * len(parts), 0, speech[0]
    while i < len(parts):
        if i in found:
            out[i] = found[i]
            clock = found[i][1]
            i += 1
            continue
        j = i
        while j < len(parts) and j not in found:
            j += 1
        end = found[j][0] if j < len(parts) else max(speech[-1], clock)
        size = [len(p["text"]) for p in parts[i:j]]
        for k, n in enumerate(size):
            step = (end - clock) * n / sum(size[k:])
            out[i + k] = (clock, clock + step)
            clock += step
        i = j
    # A misheard word has no match, so the matched words can miss the ends of a sentence. All speech belongs to some
    # sentence: meet in the longest pause between two neighbours, and reach out to the ends of the clip.
    out = [list(x) for x in out]
    out[0][0], out[-1][1] = min(out[0][0], speech[0]), max(out[-1][1], speech[-1])
    for left, right in zip(out, out[1:]):
        gap = [m for m in moments if left[1] < m["t"] < right[0]]
        if not any(m["state"] != "silence" for m in gap):
            continue
        best, run = [], []
        for m in gap:
            run = run + [m] if m["state"] == "silence" else []
            best = run if len(run) > len(best) else best
        left[1], right[0] = (best[0]["t"], best[-1]["t"]) if best else [(left[1] + right[0]) / 2] * 2
    return [(round(a, 2), round(max(a, b), 2)) for a, b in out]


def breaks(moments, need):
    """First moment a whisper stops being one and stays that way."""
    run = []
    for m in moments:
        if m["state"] in ("silence", need, "unclear"):
            run = run if m["state"] == "silence" else []
            continue
        run.append(m)
        if len(run) * listen.STEP_S >= HOLD_S:
            return run[0]["t"], m["state"]
    return None


def as_heard(parts, moments):
    """The moments, seen as the question each sentence asks. Unless a shout was asked for, that question is only
    "a whisper or a full voice?". The listener knows few real shouts and can take lively speech for one, but it
    almost never takes a full voice for a whisper."""
    out = []
    for m in moments:
        p = next((p for p in parts if m["t"] <= p["end"]), parts[-1]) if parts else None
        if not p or p["asked"] == "shout" or m["state"] not in (*listen.STATES, "unclear"):
            out.append(m)
            continue
        state, odds = "normal" if m["state"] == "shout" else m["state"], m.get("p")
        if odds:
            soft = odds[0]
            odds = [soft, round(1 - soft, 3), 0.0]
            state = "whisper" if soft >= listen.SURE else "normal" if soft <= 1 - listen.SURE else "unclear"
        out.append(m | dict(state=state, p=odds))
    return out


def check_parts(parts, where, moments, breath=None):
    """breath(start, end) is the second judge. When it disagrees that a voice slipped, the answer is "unclear"."""
    out = []
    second_judge = lambda a, b: breath(a, b) if breath else None  # None: the piece is too short, or the judge could not run
    for p, (a, b) in zip(parts, where):
        room = EDGE_S if b - a > 4 * EDGE_S else 0
        ms = [m for m in moments if a + room <= m["t"] <= b - room and m["state"] != "silence"]
        share = {s: sum(m["state"] == s for m in ms) / max(1, len(ms)) for s in (*listen.STATES, "unclear")}
        top = max(listen.STATES, key=share.get)
        heard, at = (top if ms and share["unclear"] <= 0.5 else "unclear"), a
        if p["state"] == "whisper" and heard != "unclear":
            broke = breaks(ms, "whisper")
            heard, at = (broke[1], broke[0]) if broke else ("whisper", a)
        second = second_judge(a, b) if heard != p["state"] and "whisper" in (heard, p["state"]) and heard != "unclear" else None
        if second is not None and (second > BREATH) == (p["state"] == "whisper"):
            heard = "unclear"
        soft = second if second is not None else second_judge(a, b) if heard == "unclear" and ms else None
        if heard == "unclear" and second is None and p["state"] == "normal" and soft is not None and soft <= BREATH:
            heard = "normal"  # nothing whispered in it, and nobody asked for a whisper
        # The judges disagree. The report says "unclear", but a guard sleeps through what the better judge calls a whisper.
        quiet = heard == "unclear" and p["state"] == "whisper" and bool(ms) and soft is not None and soft > BREATH
        out.append(dict(text=p["text"], asked=p["state"], heard=heard, ok=None if heard == "unclear" else heard == p["state"], quiet=bool(quiet), at=round(at, 2),
                        start=a, end=b, share={k: round(v, 2) for k, v in share.items()}))
    return out


def name(state):
    return "full voice" if state == "normal" else state


def slot(level, parts, spec):
    """Where a sound must come, as (fewest, most) sentences before it."""
    n = len(parts)
    if spec["place"] == "first":
        return 0, 0
    if spec["place"] == "later":
        return 1, n
    accept = next(f["accept"] for f in level["facts"] if f["name"] == spec["fact"])
    said = next((i for i, p in enumerate(parts) if has(T.words(p["text"]), accept)), 0)
    return said + 1, n - 1


def direct_sounds(level, parts, asked):
    """The player's side: [(spec, position asked or None, what is wrong or None)] and sounds that would give them away."""
    out, wanted = [], level.get("sounds", [])
    for spec in wanted:
        lo, hi = slot(level, parts, spec)
        mine = [s["pos"] for s in asked if s["kind"] == spec["kind"]]
        good = next((p for p in mine if lo <= p <= hi), None)
        k, wrong = spec["kind"], None
        if not mine:
            wrong = dict(cough="Mithu never coughed, so Meera waited for a signal that did not come.", laugh="Mithu was not told to laugh at the joke.",
                         cry="There was no cry in your line, so the guard was not scared.", sigh="There was no sigh in your line, so the guard was not sure it was a ghost.")[k]
        elif good is None:
            wrong = dict(cough="The cough came before he looked at the moon." if mine[0] < lo else "The cough came at the very end, with nothing left to say to cover Meera's steps.",
                         laugh="The laugh came too late. Put it before the first sentence.", cry="Put the cry before the first sentence, or he will know it is a parrot.", sigh="Put the sigh after the first sentence, not before it.")[k]
        out.append((spec, good if good is not None else mine[0] if mine else None, wrong))
    loud = [] if wanted or level.get("any_sound") else asked
    return out, loud


def match_sounds(asked, found, checked):
    """The voice's side. For every sound asked for: ok, other, moved, missing or unclear."""
    if found is None:
        return [s | dict(status="unclear", heard=None, start=None, end=None) for s in asked]
    middle = [(p["start"] + p["end"]) / 2 for p in checked]
    free = [f | dict(pos=sum(m < (f["start"] + f["end"]) / 2 for m in middle)) for f in found]
    used, out = [], []
    odds = lambda f, k: f["p"][k] if f["p"] else 0
    for s in asked:
        here = [f for f in free if f["pos"] == s["pos"]]
        away = [f for f in free if f["kind"] == s["kind"]]
        if here:
            f = max(here, key=lambda f: (odds(f, s["kind"]), f["end"] - f["start"]))
            p = f["p"] or {}
            blame = f["kind"] not in (s["kind"], "unclear") and p.get(f["kind"], 1) >= ACCUSE and p.get(s["kind"], 0) < 0.1
            status = "ok" if f["kind"] == s["kind"] else "other" if blame else "unclear"
        elif any(u["pos"] == s["pos"] for u in used):  # two sounds back to back can run together
            f, status = None, "unclear"
        elif away:
            f, status = away[0], "moved"
        else:
            f, status = None, "missing"
        if f:
            free.remove(f)
            used.append(f)
        out.append(s | dict(status=status, heard=f and f["kind"], start=f and f["start"], end=f and f["end"], p=f and f["p"]))
    return out


def with_sounds(moments, found, show=False):
    """Moments inside a laugh or a cough say nothing about whispering, so they are not judged as speech."""
    hit = lambda t: next((f for f in found or [] if f["start"] <= t <= f["end"]), None)
    return [m | dict(state=f["kind"] if show else "silence", p=None) if (f := hit(m["t"])) else m for m in moments]


def judge(level, script, code, moments, duration, transcript, heard_words, attempt=1, found=None, breath=None):
    """Everything the game and the report need to know about one clip. found: the sounds that are not words, from sounds.py."""
    parts, _ = read(script)
    asked = sounds(script)
    moments = with_sounds(moments, found)
    where = spans(parts, heard_words, moments)
    if where is None:
        return dict(outcome="retry", fault="voice", kind="silent", headline="No sound came out.", detail="The clip has no speech in it.", events=[], parts=[], sounds=[], you=None, voice=None)
    need = needs(level, parts)
    moments = as_heard([dict(asked=p["state"], end=b) for p, (_, b) in zip(parts, where)], moments)
    checked = check_parts(parts, where, moments, breath)
    # Where a line may be spoken in any way, only a style that was asked for with a tag can go wrong.
    anyhow = [level.get("need", "whisper") is None and p["asked"] == "normal" for p in checked]
    for p, free in zip(checked, anyhow):
        if free:
            p["ok"] = True
    end = max(b for _, b in where)
    events, faults = [], []
    guard_at = lambda t: min(range(len(level["guards"])), key=lambda i: abs(level["guards"][i] - t / max(duration, 0.1)))

    for i, (p, n) in enumerate(zip(checked, need)):
        p["need"] = n
        g = 0 if n == "shout" else 1 if level["id"] == "distraction" else guard_at(p["at"])
        if n == "shout" and p["heard"] == "shout":
            events.append(dict(t=round(p["start"] + 0.3, 2), guard=0, state="distracted", why="He heard the shout and went to look."))
        if anyhow[i]:
            continue
        if p["quiet"] and n == "whisper":
            continue
        if p["asked"] != n:
            if p["heard"] == n:
                continue  # wrong tag, right sound: lucky
            faults.append((p["at"], "you", "direction", g, f"You asked for a {name(p['asked'])} where the scene needs a {name(n)}."))
        elif p["ok"] is None:
            faults.append((p["at"], "nobody", "unclear", g, f"We could not tell if “{p['text']}” was a {name(n)}."))
        elif p["heard"] != n:
            faults.append((p["at"], "voice", "style", g, f"You asked for a {name(n)}. The voice came out {'as a shout' if p['heard'] == 'shout' else 'in a whisper' if p['heard'] == 'whisper' else 'in a full voice'} at {p['at']:.1f} seconds."))

    heard_sounds = match_sounds(asked, found, checked)
    place = lambda pos: checked[pos]["start"] if pos is not None and pos < len(checked) else end
    directed, loud = direct_sounds(level, parts, asked)
    for spec, pos, wrong in directed:
        if wrong:
            faults.append((place(pos), "you", "sound", 0, wrong))
    for s in loud:
        faults.append((place(s["pos"]), "you", "sound", guard_at(place(s["pos"])), f"A {s['kind']} here would give you away."))
    for s in heard_sounds:
        # A sob and a long sigh are hard to tell apart, and either one scares the guard. The report keeps the strict answer.
        near = next((x.get("near") for x, _, _ in directed if x["kind"] == s["kind"]), None)
        s["game"] = "ok" if near and s["start"] is not None and s["status"] in ("unclear", "other") and s["p"] and sum(s["p"][n] for n in near) >= SOUND_SURE else s["status"]
        k, at = s["kind"], s["start"] if s["start"] is not None else place(s["pos"])
        if s["game"] == "ok":
            cue = next((x["cue"] for x, pos, wrong in directed if x["kind"] == k and pos == s["pos"] and not wrong), None)
            if cue:
                events.append(dict(t=round(at + 0.15, 2), cue=cue))
        elif s["game"] == "unclear":
            faults.append((at, "nobody", "unclear", 0, f"We could not tell if there was a {k}." if s["start"] is None else f"There was a sound at {at:.1f} seconds, but we could not tell if it was a {k}."))
        else:
            faults.append((at, "voice", "sound", 0, dict(missing=f"You asked for a {k}. No sound came where you wrote it.", moved=f"You asked for a {k}. It came in the wrong place, at {at:.1f} seconds.",
                                                         other=f"You asked for a {k}. It sounded like a {s['heard']}.")[s["status"]]))
    if level.get("look"):
        i = slot(level, parts, level["sounds"][0])[0] - 1
        events.append(dict(t=round(checked[i]["end"], 2) if i < len(checked) else round(end, 2), cue="look"))

    limit = level.get("limit")
    if limit and end > limit:
        faults.append((limit, "you", "slow", 0, f"Your line took {end:.1f} seconds and the guard was back at {limit:.0f}. Use fewer words, or speed the voice up."))

    want, got = facts(level, code), []
    cmp = None
    if transcript is not None:
        cmp = T.compare([plain(script)], transcript, [])
        said = T.words(transcript)
        got = [f["name"] for f in want if has(said, f["accept"])]
        lost = [f["name"] for f in want if f["name"] not in got]
        if lost:
            faults.append((end, "voice", "words", guard_at(end), f"{level.get('listener', 'Meera')} did not catch: {', '.join(lost)}. It came through as “{transcript}”."))
    faults.sort(key=lambda f: (f[1] != "you", f[1] != "voice", f[0]))
    first = faults[0] if faults else None
    for t, who, kind, g, why in faults:
        if kind == "words":
            continue
        events.append(dict(t=round(t, 2), guard=g, state="awake" if who == "you" else "stirring", why=why))
        if level["id"] == "party":
            events.append(dict(t=round(t, 2), cue="suspicious"))
    events.sort(key=lambda e: e["t"])

    n_words = len(T.words(plain(script)))
    right = sum(len(p["text"]) for p, n in zip(checked, need) if p["asked"] == n) / sum(len(p["text"]) for p in checked)
    if directed:
        right = (right + sum(not wrong for _, _, wrong in directed) / len(directed)) / 2
    economy = min(1, level["par"] / max(1, n_words)) * (1 if not limit or end <= limit else 0)
    you = [dict(name="Direction", got=round(40 * right), of=40, note="Right style and sounds, in the right places" if directed else "Right style asked for in every sentence"),
           dict(name="Message", got=30, of=30, note="Every key word is in the line"),
           dict(name="Economy", got=round(20 * economy), of=20, note=f"{n_words} words. {level['par']} or fewer earns full marks" + (f". {end:.1f} s of {limit:.0f} s" if limit else "")),
           dict(name="Nerve", got=max(0, 10 - 5 * (attempt - 1)), of=10, note="First try earns full marks. Retries after a voice slip are free")]
    # The voice is judged only against what the player asked for, and only on moments we are sure about.
    sure = [(m, p) for p in checked for m in moments if p["start"] <= m["t"] <= p["end"] and m["state"] in listen.STATES]
    as_asked = sum(m["state"] == p["asked"] or p["ok"] is True and p["heard"] != p["asked"] for m, p in sure) / max(1, len(sure))
    note, clear = f"{as_asked:.0%} of the speech sounded as you asked", [s for s in heard_sounds if s["game"] != "unclear"]
    if clear:
        good = sum(s["game"] == "ok" for s in clear)
        as_asked, note = (as_asked + good / len(clear)) / 2, note + f", and {good} of {len(clear)} sounds came out right"
    voice = [dict(name="Delivery", got=round(60 * as_asked), of=60, note=note)]
    if cmp:
        words, key = max(0, 1 - cmp["wer"]), len(got) / len(want) if want else 1
        voice.append(dict(name="Words", got=round(25 * key + 15 * words), of=40, note=(f"{len(got)} of {len(want)} key facts and " if want else "") + f"{words:.0%} of all words came through"))
    outcome = "success" if not first else "caught" if first[1] == "you" else "retry"
    total = lambda rows: round(100 * sum(r["got"] for r in rows) / sum(r["of"] for r in rows))
    headline = {"success": "Meera slipped through", "caught": "You were caught", "retry": "Mithu slipped, not you"}[outcome]
    digits = None
    if level["id"] == "code":
        spoken = [T.NORMAL_DIGITS.get(w, w) for w in T.words(transcript or "")]
        digits = "".join(w for w in spoken if w.isdigit()) if transcript is not None else ""
    return dict(outcome=outcome, fault=first[1] if first else None, kind=first[2] if first else None, headline=headline,
                detail=first[4] if first else "Every sentence landed the way the scene needed.", events=events, parts=checked, sounds=heard_sounds, words=heard_words,
                end=round(end, 2), you=dict(total=total(you), rows=you), voice=dict(total=total(voice), rows=voice),
                facts=[dict(name=f["name"], heard=f["name"] in got if transcript is not None else None) for f in want],
                digits=digits, wer=cmp["wer"] if cmp else None, diff=cmp["diff"] if cmp else None)


def lifetime(checked):
    """How long the whisper lasted: (seconds, broke). Measured from the first sentence asked to be whispered."""
    soft = []
    for p in checked:
        if p["asked"] == "whisper":
            soft.append(p)
        elif soft:
            break
    if not soft or any(p["heard"] == "unclear" for p in soft):
        return None
    for p in soft:
        if p["heard"] != "whisper":
            return round(max(0, p["at"] - soft[0]["start"]), 2), True
    return round(soft[-1]["end"] - soft[0]["start"], 2), False
