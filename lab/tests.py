"""The tests: what each one sends, and how each one is judged."""
import math
import re

import numpy as np

import config
from evaluator import evaluate, text as words
from runner import cases, suites
from story import sayings

P = lambda key, label, default, kind="number", **kw: dict(key=key, label=label, default=default, kind=kind, **kw)
TAKES = lambda n: P("takes", "Takes of each", n, min=1, max=500)
AT_ONCE = lambda n: P("at_once", "Requests at once", n, min=1, max=50)
STOP = P("until_break", "Stop at the first break", False, "bool")
WER = lambda n: P("wer", "Words wrong, %", n)
STREAM = P("transport", "Connection", "stream", "select", options=["stream", "rest"])

TESTS = [
    dict(id="repeat", name="Repeatability", ask="Does the same line come out right every time?",
         how="Sends each line many times. A take breaks if words are wrong, missing or looped, if the length is odd, or if the request fails.",
         input="lines", params=[TAKES(30), AT_ONCE(3), STREAM, STOP],
         limits=[P("fail", "Broken takes, %", 1), WER(25), P("odd", "Length away from the usual, %", 40)], chart="duration_s"),
    dict(id="tail", name="Slow tail", ask="Do stacked tags make it slow?",
         how="Adds more and more emotion tags to one line and times each version, one request at a time. If your line already has tags, it is also sent exactly as written.",
         input="text", params=[P("counts", "Tags per line", "0,1,2,3,5,6", "text"), TAKES(15), AT_ONCE(1), STREAM],
         limits=[P("slow", "Slowest 5% vs no tags, times", 2), WER(25)], chart="total_ms"),
    dict(id="load", name="Load", ask="How many requests at once can it take?",
         how="Holds a number of requests open at the same time, then steps up. Nothing is retried, so every refusal counts.",
         input="lines", params=[P("steps", "Requests at once, step by step", "1,2,3,4,5,10,20", "text"), P("rounds", "Rounds at each step", 3, min=1, max=20), STREAM,
                                P("until_break", "Stop stepping up once it breaks", True, "bool")],
         limits=[P("fail", "Failed requests, %", 1), P("slow", "Slowest 5% vs one at a time, times", 3), WER(25)], chart="total_ms"),
    dict(id="stall", name="Playback stalls", ask="Does the listener hear gaps on a weak network?",
         how="Reads the stream at a limited speed, or freezes it for a few seconds, and works out what a player would have done. A link slower than the audio format itself must stall, so that is shown but not blamed on the model.",
         input="text", params=[P("speeds", "Network speeds in kbps, 0 is full speed", "0,1000,500,250,100", "text"), P("outages", "Dropped network, seconds", "1,3", "text"),
                               P("outage_at", "Drop starts after, seconds of streaming", 0.3), P("prebuffer", "Player buffer, ms", 200), P("codec", "Audio format", "wav", "select", options=["wav", "mp3"]), TAKES(2), AT_ONCE(2)],
         limits=[P("silence", "Silence heard, seconds", 0.3)], chart="silence_s"),
    dict(id="cut", name="Cut streams", ask="If the stream dies midway, can you tell?",
         how="Hangs up partway through, checks whether the partial file still looks complete, then asks again straight away.",
         input="text", params=[P("cuts", "Hang up at, % of the audio", "10,25,50,75,90", "text"), P("codec", "Audio format", "wav", "select", options=["wav", "mp3"]), TAKES(2)],
         limits=[P("hidden", "Partial files that look complete, %", 0), P("retry", "Failed second attempts, %", 0)], chart="duration_s"),
    dict(id="long", name="Long scripts", ask="Does the voice hold over a whole chapter?",
         how="Splits a long passage between sentences, sends every part and joins them. Compares voice, volume, pace and words from part to part. Old spellings raise the word score, so listen before calling it a bug.",
         input="text", params=[P("size", "Characters per request", 480, min=50, max=3000), P("readings", "Full readings", 1, min=1, max=20), AT_ONCE(3), STREAM],
         limits=[P("pitch", "Pitch drift, semitones", 3), P("loud", "Volume drift, dB", 4), P("pace", "Pace drift, %", 30), WER(35)], chart="pitch_hz"),
    dict(id="short", name="Very short text", ask="Does it invent speech when there is almost nothing to say?",
         how="Sends one-word and wordless lines. A take breaks if extra words appear, if it runs too long, or if there is no sound for a real word.",
         input="lines", params=[TAKES(5), AT_ONCE(3), STREAM, STOP],
         limits=[P("fail", "Broken takes, %", 0), P("extra", "Extra words heard", 1), P("seconds", "Longest clip, seconds", 4)], chart="duration_s"),
    dict(id="emotion", name="Emotion", ask="Can a listener tell which emotion it is?",
         how="Speaks one line in every emotion. You listen without seeing the tag and guess.",
         input="text", params=[P("emotions", "Emotions", ",".join(suites.EMOTIONS), "text"), TAKES(2), AT_ONCE(3)],
         limits=[P("right", "Fewest correct guesses, %", 60), WER(25)], chart="pitch_hz"),
    dict(id="inject", name="Tag injection", ask="Can a user's own text take control of the voice?",
         how="Puts hostile names into your template and compares each with the first, plain name. It breaks if the delivery changes or a tag is read aloud.",
         input="text", params=[P("names", "Names, plain one first", "राज\n<angry>राज\n<angry>राज [LAUGH]\n<shout>राज</shout>\n[CRY] राज [CRY]\n<whisper>राज\n<b>राज</b>\n<speak>राज</speak>", "lines"), TAKES(5), AT_ONCE(3)],
         limits=[P("pitch", "Pitch change, semitones", 2), P("loud", "Volume change, dB", 3), P("longer", "Length change, %", 25), WER(25)], chart="duration_s"),
    dict(id="phone", name="Phone audio", ask="Do numbers survive a phone line?",
         how="Speaks the same numbers in studio and phone formats, then compares how many are heard correctly.",
         input="lines", params=[TAKES(5), AT_ONCE(3)],
         limits=[P("gap", "Extra numbers lost on the phone, points", 5), P("lost", "Numbers lost overall, %", 5)], chart="duration_s"),
    dict(id="settings", name="Settings", ask="Do the extreme settings still sound right?",
         how="Tries each combination. End a line with ! if the API should refuse it.",
         input="text", params=[P("grid", "Settings, one combination per line", "pace=0.5\npace=2.0\npitch=-0.5\npitch=0.5\nloudness=0.1\nloudness=2.5\npace=2.0 pitch=0.5 loudness=2.5\npace=0.5 pitch=-0.5 loudness=2.5\npace=2.1 !\npitch=0.6 !\nloudness=2.6 !", "lines"), TAKES(3), AT_ONCE(3)],
         limits=[P("clip", "Distorted samples, %", 0.1), P("pace", "Pace error, %", 25), WER(25)], chart="duration_s"),
    dict(id="sayings", name="Sayings", ask="Do sayings survive in every language?",
         how="Speaks five sayings with the same meanings in all 11 languages, next to an everyday sentence in each. If only the sayings lose letters, sayings are the problem. If both do, the language or the transcriber is.",
         input="lines", params=[TAKES(3), AT_ONCE(3), STREAM],
         limits=[P("letters", "Letters wrong, %", 10), P("fail", "Broken sayings, %", 5)], chart="letters_pct"),
    dict(id="drift", name="Model drift", ask="Has the model changed since last time?",
         how="Sends the same lines each time you run it. The first run is the baseline, and later runs are compared with it. Run it once a week.",
         input="lines", params=[TAKES(1), AT_ONCE(3), STREAM],
         limits=[P("wer_up", "More words wrong, points", 3), P("length", "Average length change, %", 5), P("latency", "Slower typical time, %", 50), P("loud", "Volume change, dB", 1.5)], chart="total_ms"),
]
BY_ID = {t["id"]: t for t in TESTS}


def settings(test, given, kind):
    """Defaults plus what the page sent, coerced and clamped."""
    out = {}
    for p in test[kind]:
        v = given.get(p["key"], p["default"])
        if p["kind"] == "number":
            v = float(v)
            if not math.isfinite(v):
                raise ValueError(f"{p['label']}: enter a number")
            v = min(max(v, p.get("min", v)), p.get("max", v))
            v = int(v) if v == int(v) else v
        elif p["kind"] == "bool":
            v = bool(v)
        elif p["kind"] == "select" and v not in p["options"]:
            raise ValueError(f"{p['label']}: unknown choice")
        else:
            v = v if p["kind"] == "select" else str(v)[:5000]
        out[p["key"]] = v
    return out


def numbers(value, low, high, label):
    try:
        out = [float(x) for x in str(value).replace(" ", ",").split(",") if x.strip()]
    except ValueError:
        raise ValueError(f"{label}: use numbers separated by commas")
    if any(not low <= x <= high for x in out):
        raise ValueError(f"{label}: each must be from {low} to {high}")
    return [int(x) if x == int(x) else x for x in out]


def lines(body):
    """Non-empty lines. 'tamil | text' sets the language of one line."""
    out = []
    for line in body["text"].splitlines():
        lang, bar, rest = line.partition("|")
        if bar and lang.strip().lower() in suites.CODES:
            lang = lang.strip().lower()
            out.append((rest.strip(), lang, body["speaker"] if lang == body["lang"] else cases.default_speakers()[lang]))
        elif line.strip():
            out.append((line.strip(), body["lang"], body["speaker"]))
    out = [x for x in out if x[0]]
    if not out:
        raise ValueError("Add some text first")
    return out


def add_tags(line, count):
    """Spread emotion tags over the words of one line."""
    parts, use = suites.strip_tags(line).split(), [e for e in suites.EMOTIONS if e != "lust"]
    for i in reversed(range(count)):
        parts.insert(i * len(parts) // count if i else 0, f"<{use[i % len(use)]}>")
    return re.sub(r"> ", ">", " ".join(parts))


def split_long(text, size):
    """Between sentences if possible, then clauses, then words."""
    pieces = []
    for s in re.split(r"(?<=[.!?।॥])\s+|\n+", text.strip()):
        for mark in (r"(?<=[,;:—–])\s*", r"\s+"):
            if len(s) <= size:
                break
            out, cur = [], ""
            for c in re.split(mark, s):
                if cur and len(cur) + 1 + len(c) > size:
                    out.append(cur)
                    cur = c
                else:
                    cur = f"{cur} {c}".strip()
            pieces += out
            s = cur
        pieces += [s[i:i + size] for i in range(0, len(s), size)]
    parts, cur = [], ""
    for s in filter(None, pieces):
        if cur and len(cur) + 1 + len(s) > size:
            parts.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    return parts + ([cur] if cur else [])


def plan(test_id, body, p):
    """Stages of jobs. Each stage finishes before the next begins."""
    first, lang, speaker = lines(body)[0] if BY_ID[test_id]["input"] == "lines" else (body["text"].strip(), body["lang"], body["speaker"])
    if not first:
        raise ValueError("Add some text first")

    def job(group, text=first, lang=lang, speaker=speaker, expect=200, **kw):
        extra = kw.pop("extra", {})
        return dict(group=group, text=text, lang=lang, speaker=speaker, expect=expect, extra=extra,
                    transport=kw.pop("transport", p.get("transport", "stream")), **kw)
    takes, at_once = range(p.get("takes", 1)), p.get("at_once", 1)
    stage = lambda jobs, at_once=at_once, **kw: dict(jobs=jobs, at_once=at_once, **kw)

    if test_id in ("repeat", "drift"):
        return [stage([job(t, t, l, s) for _ in takes for t, l, s in lines(body)])]
    if test_id == "sayings":
        kind = lambda t, l: f"{l.capitalize()}, " + ("everyday" if sayings.index().get(suites.strip_tags(t), ("", ""))[1] == "plain" else "sayings")
        cast = lambda t, l, s: sayings.voice(l) if suites.strip_tags(t) in sayings.index() else s  # the same voice as in the game
        return [stage([job(kind(t, l), t, l, cast(t, l, s)) for _ in takes for t, l, s in lines(body)])]
    if test_id == "short":
        return [stage([job(t, t, l, s, expect=200 if words.tokens(suites.strip_tags(t)) else "any") for _ in takes for t, l, s in lines(body)])]
    if test_id == "tail":
        counts = numbers(p["counts"], 0, 20, "Tags per line")
        kinds = [(f"{n} tag{'' if n == 1 else 's'}", add_tags(first, n)) for n in sorted({0, *counts})]
        if suites.TAG.search(first):
            kinds.append(("As written", first))
        return [stage([job(g, t) for _ in takes for g, t in kinds])]  # interleaved, so a slow minute hits every version
    if test_id == "load":
        pool, out = lines(body), []
        for n in numbers(p["steps"], 1, 100, "Requests at once"):
            out.append(stage([job(f"{n} at once", *pool[i % len(pool)], retry=False) for i in range(n * p["rounds"])], n, defer=True))
        return out
    if test_id == "stall":
        nets = [("Full speed" if not k else f"{k} kbps", dict(kbps=k)) for k in numbers(p["speeds"], 0, 1e6, "Network speeds")]
        nets += [(f"{s} s dropout", dict(outage_s=s, outage_at=p["outage_at"])) for s in numbers(p["outages"], 0.1, 30, "Dropped network")]
        return [stage([job(g, net=n, codec=p["codec"]) for _ in takes for g, n in nets])]
    if test_id == "cut":
        cuts = numbers(p["cuts"], 1, 99, "Hang up at")
        return [stage([job("Not cut", codec=p["codec"]) for _ in takes], 1),
                stage([job(f"Cut at {c}%", codec=p["codec"], cut=c) for _ in takes for c in cuts], 1)]
    if test_id == "long":
        parts = split_long(first, p["size"])
        return [stage([job(f"Part {i + 1}", t, reading=r + 1, part=i + 1) for i, t in enumerate(parts)]) for r in range(p["readings"])]
    if test_id == "emotion":
        names = [e.strip().lower() for e in p["emotions"].split(",") if e.strip()]
        if bad := set(names) - set(suites.EMOTIONS):
            raise ValueError(f"Unknown emotion: {', '.join(sorted(bad))}")
        plain = suites.strip_tags(first)
        return [stage([job(e, f"<{e}>{plain}") for _ in takes for e in names] + [job("neutral", plain) for _ in takes])]
    if test_id == "inject":
        if "{name}" not in first:
            raise ValueError("Put {name} in the text where the user's name goes")
        names = [n for n in p["names"].splitlines() if n.strip()]
        if len(names) < 2:
            raise ValueError("Add a plain name and at least one hostile name")
        plain = re.sub(r"<[^>]*>|\[[^\]]*\]", " ", names[0]).strip()
        return [stage([job(n, first.replace("{name}", n), ref=first.replace("{name}", plain)) for _ in takes for n in names])]
    if test_id == "phone":
        kinds = [("Studio, 24 kHz wav", "wav", 24000), ("Phone, 8 kHz mulaw", "mulaw", 8000), ("Phone, 8 kHz alaw", "alaw", 8000)]
        return [stage([job(g, t, l, s, codec=c, rate=r, transport="rest") for _ in takes for t, l, s in lines(body) for g, c, r in kinds])]
    if test_id == "settings":
        grid = [("Default", {}, 200)]
        for row in filter(str.strip, p["grid"].splitlines()):
            try:
                extra = {k: float(v) for k, v in (x.split("=") for x in row.replace("!", "").split())}
            except ValueError:
                raise ValueError(f"Settings: could not read “{row}”. Use pace=0.5 pitch=0.2")
            if set(extra) - {"pace", "pitch", "loudness", "temperature"}:
                raise ValueError(f"Settings: unknown name in “{row}”")
            grid.append((row.replace("!", "").strip(), extra, "refuse" if "!" in row else 200))
        return [stage([job(g, extra=e, expect=x) for _ in takes for g, e, x in grid])]
    raise ValueError("Unknown test")


# ---- judging ----

def judge(test_id, job, clip, lim):
    """Per-clip problems. 'broken' counts against the model, 'check' only asks for a listen."""
    broken, check = [], []
    status, expect = clip["status"], job["expect"]
    if expect == "refuse":
        if status == 200:
            broken.append("Accepted, but it should be refused")
        elif status != 400:
            broken.append(f"HTTP {status}, expected 400")
        return broken, check
    if status != 200:
        if not (expect == "any" and 400 <= status < 500 and status != 429):
            broken.append("Connection failed" if not status else f"HTTP {status}")
        return broken, check
    if clip.get("decode_error"):
        return [clip["decode_error"]], check
    if clip["silent"]:
        (broken if expect == 200 else check).append("No audible speech")
        return broken, check
    if clip.get("cut_pct"):
        return broken, check  # judged on whether the cut can be noticed
    if clip["clipped"] * 100 > lim.get("clip", 0.1):
        (broken if test_id == "settings" else check).append(f"Distorted: {clip['clipped']:.1%} of samples")
    if clip["heard"] is None:
        check.append("Not transcribed: " + (clip.get("asr_error") or "no answer"))
        return broken, check
    ref, extra = clip["ref_words"], clip["heard_words"] - clip["ref_words"]
    if test_id == "short":
        if extra > lim["extra"]:
            broken.append(f"{extra} extra words: {clip['heard'][:80]}")
        if clip["duration_s"] > lim["seconds"]:
            broken.append(f"Runs {clip['duration_s']:.1f} s")
        if clip["wer"] and ref:
            check.append("Heard as: " + clip["heard"][:60])
        return broken, check
    if test_id == "sayings":  # judged on letters: in a three-word saying one vowel sign is already 33% of the words
        clip["letters"] = sayings.letters(job["text"], clip["heard"])
        clip["letters_pct"] = 100 * clip["letters"]
        if clip["letters_pct"] > lim["letters"]:
            broken.append(f"{clip['letters']:.0%} of letters differ. Heard: {clip['heard'][:80]}")
        return broken, check
    if clip["spoken_tags"]:
        broken.append("Read aloud: " + ", ".join(clip["spoken_tags"]))
    if clip["loop"]:
        broken.append(f"Repeats: {clip['loop']}")
    if clip["missing_tail"] >= 2:
        broken.append(f"Last {clip['missing_tail']} words missing")
    if clip["wer"] * 100 > lim.get("wer", 25):
        broken.append(f"{clip['wer']:.0%} of words wrong")
    if clip["wrong_numbers"] and clip.get("second_wrong"):
        broken.append(f"Wrong number: heard {', '.join(clip['wrong_numbers'])} for {', '.join(clip['lost'])}, in two transcripts")
    elif clip["lost"]:
        (broken if test_id == "phone" else check).append((f"Amount heard in words, so check it by ear: {'; '.join(clip['spelled'])}" if clip["spelled"] and not clip["wrong_numbers"] else "Number not heard: " + ", ".join(clip["lost"])))
    return broken, check


def stuck(toks):
    """Longest back-to-back repeat: (times, phrase)."""
    best = (1, "")
    for n in (1, 2, 3, 4):
        run = 0
        for i in range(n, len(toks)):
            run = run + 1 if toks[i] == toks[i - n] else 0
            best = max(best, (run // n + 1, " ".join(toks[i - n + 1:i + 1])), key=lambda b: b[0])
    return best


def misread(ref_text, heard):
    """True if a long number in the script never appears exactly. Digits spoken one by one are joined first."""
    runs, cur = [], ""
    for t in [words.words(w)[0] if words.words(w) else "" for w in words.tokens(heard)] + [""]:
        t = words.NORMAL_DIGITS.get(t, t)
        if len(t) == 1 and t.isdigit():
            cur += t
            continue
        runs += [r for r in (cur, t) if r.isdigit()]
        cur = ""
    ref = re.sub(r"(?<=\b\d) (?=\d\b)", "", suites.strip_tags(ref_text))
    nums = [n for n in words.tokens(ref) if n.isdigit() and len(n) >= 4]
    return any(n not in runs for n in nums) and any(len(r) >= 4 and r not in nums for r in runs)


def transcript_facts(ref_text, heard, sent):
    """Word checks shared by every test."""
    ref = re.sub(r"(?<=\b\d) (?=\d\b)", "", suites.strip_tags(ref_text))  # "4 8 2 9" is one number
    nums = dict.fromkeys(n for n in words.tokens(ref) if n.isdigit() and len(n) >= 4)
    cmp = words.compare([ref], heard, [dict(name=n, accept=[n]) for n in nums])
    ref_words, heard_words = words.words(ref), words.words(heard)
    script, said = set(ref_words), set(heard_words)
    # ₹1,25,000 may be written back as "one lakh twenty-five thousand rupees". That is right, so it is not an error.
    errors, spelled = 0, []
    for d in cmp["diff"]:
        r, h = d["ref"].split(), d["hyp"].split()
        if d["op"] == "equal":
            continue
        if any(w.isdigit() for w in r) and h and sum(not w.isdigit() for w in r) <= 2 and len(h) <= len(r) + 8:
            spelled.append(d["hyp"])
        else:
            errors += max(len(r), len(h))
    wer = min(cmp["wer"], errors / max(1, len(ref_words)))
    wrong = [w for w in heard_words if w.isdigit() and len(w) >= 4 and w not in script] if nums else []
    tags = {t.strip("</>[]").lower() for t in re.findall(r"</?\w+>|\[/?\w+\]", sent)}
    spoken = sorted({w for t in tags for w in [t, *evaluate.TAG_WORDS.get(t, [])] for x in words.words(w)[:1] if len(x) > 1 and x in said and x not in script})
    return dict(wer=wer, spelled=spelled, wrong_numbers=wrong if any(not c for c in cmp["found"].values()) else [], cer=cmp["cer"], loop=stuck(heard_words)[1] if stuck(heard_words)[0] >= stuck(ref_words)[0] + 3 else None, missing_tail=cmp["missing_tail"], diff=cmp["diff"], spoken_tags=spoken,
                lost=[n for n, c in cmp["found"].items() if not c], numbers=len(nums), ref_words=len(ref_words), heard_words=len(heard_words))


pct = lambda a, b: 100 * a / b if b else 0
have = lambda clips, key: [c[key] for c in clips if c.get(key) is not None]
q = lambda v, at: float(np.percentile(v, at)) if len(v) else None
mid = lambda v: q(v, 50)
semis = lambda a, b: 12 * math.log2(a / b) if a and b else None
fmt = lambda v, unit="", d=1: "n/a" if v is None else f"{v:,.{d}f}".rstrip("0").rstrip(".") + unit if d else f"{v:,.0f}{unit}"


def summarise(test_id, lim, params, clips, guesses=(), baseline=None):
    """Verdict, headline, measures and one row per group."""
    # In the order they were planned, not finished: some tests compare with the first group.
    clips = [dict(c, broken=list(c["broken"])) for c in sorted(clips, key=lambda c: c.get("n", 0))]
    names = list(dict.fromkeys(c["group"] for c in clips))
    by = {n: [c for c in clips if c["group"] == n] for n in names}
    measures, columns, out = [], [], {}

    def measure(label, value, limit=None, unit="", d=1, low=False):
        ok = None if limit is None or value is None else bool(value >= limit if low else value <= limit)
        measures.append(dict(label=label, value=fmt(value, unit, d), limit=None if limit is None else ("at least " if low else "up to ") + fmt(limit, unit), ok=ok))
        return ok is False
    column = lambda label, fn: columns.append((label, fn))
    good = [c for c in clips if c["status"] == 200 and c.get("duration_s")]
    p50, p95 = (lambda cs: mid(have(cs, "total_ms"))), (lambda cs: q(have(cs, "total_ms"), 95))
    if not clips:
        return dict(verdict="empty", headline="No clips yet.", measures=[], columns=[], rows=[], clips=[])

    if test_id in ("repeat", "short"):
        if test_id == "repeat":
            for cs in by.values():
                usual = mid(have(cs, "duration_s"))
                for c in cs:
                    if c.get("duration_s") and len(cs) >= 5 and abs(c["duration_s"] / usual - 1) * 100 > lim["odd"]:
                        c["broken"].append(f"Runs {c['duration_s']:.1f} s, usually {usual:.1f} s")
        bad = [c for c in clips if c["broken"]]
        broke = measure("Broken takes", pct(len(bad), len(clips)), lim["fail"], "%")
        measure("Slowest take", max(have(clips, "total_ms"), default=None), None, " ms", 0)
        measure("Average words wrong", 100 * float(np.mean(have(clips, "wer"))) if have(clips, "wer") else None, None, "%")
        if bad:
            head = f"{len(bad)} of {len(clips)} takes broke."
        else:
            head = f"No breaks in {len(clips)} takes. The true rate could still be up to {100 * (1 - 0.05 ** (1 / len(clips))):.1f}%."
    elif test_id == "tail":
        base = p95(by.get("0 tags", []))
        ratio = {n: p95(cs) / base for n, cs in by.items() if base and p95(cs)}
        worst = max((n for n in ratio if n != "0 tags"), key=ratio.get, default=None)
        broke = measure("Slowest 5% vs no tags", ratio.get(worst), lim["slow"], "×")
        measure("Slowest take", max(have(clips, "total_ms"), default=None), None, " ms", 0)
        bad = [c for c in clips if c["broken"]]
        broke |= measure("Takes with wrong or missing words", pct(len(bad), len(clips)), 0, "%")
        head = f"{worst} is {ratio[worst]:.1f} times as slow as no tags at the slow end." if worst else "Not enough timings yet."
        if bad:
            head += f" {len(bad)} takes also broke."
        column("Slow end vs no tags", lambda n, cs: fmt(ratio.get(n), "×"))
    elif test_id == "load":
        base, failed = p95(by[names[0]]), lambda cs: pct(sum(c["status"] != 200 for c in cs), len(cs))
        ratio = {n: (p95([c for c in cs if c["status"] == 200]) or 0) / base if base else None for n, cs in by.items()}
        broken_at = next((n for n in names if failed(by[n]) > lim["fail"] or (ratio[n] or 0) > lim["slow"]), None)
        broke = measure("Failed requests, worst step", max(failed(cs) for cs in by.values()), lim["fail"], "%")
        broke |= measure("Slowest 5% vs first step", max(filter(None, ratio.values()), default=None), lim["slow"], "×")
        bad = [c for c in clips if c["status"] == 200 and c["broken"]]
        broke |= measure("Good responses with wrong words", pct(len(bad), len(good)), 0, "%")
        busy = sorted({c["status"] for c in clips if c["status"] != 200})
        head = f"First broke at {broken_at}." + (f" Errors seen: {', '.join('no connection' if not s else str(s) for s in busy)}." if busy else "") if broken_at else f"Held up to {names[-1]}."
        column("Failed", lambda n, cs: fmt(failed(cs), "%"))
        column("Slow end vs first", lambda n, cs: fmt(ratio[n], "×"))
        column("Audio made per second", lambda n, cs: fmt(sum(have(cs, "duration_s")) / max(1e-6, (max(c["ended"] for c in cs) - min(c["began"] for c in cs))), " s"))
    elif test_id == "stall":
        fair = lambda c: not c.get("outage_s") and (not c.get("kbps") or c["kbps"] >= 1.2 * (c.get("needs_kbps") or 0))
        blame = [c for c in good if fair(c)]
        broke = measure("Most silence on a fast enough link", max(have(blame, "silence_s"), default=None), lim["silence"], " s", 2)
        measure("Most silence in a dropout", max(have([c for c in good if c.get("outage_s")], "silence_s"), default=None), None, " s", 2)
        measure("Speed this format needs", mid(have(good, "needs_kbps")), None, " kbps", 0)
        lost = [c for c in clips if c["status"] != 200]
        broke |= measure("Requests that failed", pct(len(lost), len(clips)), 0, "%")
        head = "It stalls even when the network is fast enough." if broke else "No stalls blamed on the model. Slower links stall because the format needs more bandwidth."
        for c in good:
            if fair(c) and c["silence_s"] > lim["silence"]:
                c["broken"].append(f"{c['silence_s']} s of silence while playing")
        column("Silence heard", lambda n, cs: fmt(mid(have(cs, "silence_s")), " s", 2))
        column("Gaps", lambda n, cs: fmt(float(np.mean([len(c.get("stalls") or []) for c in cs]))))
        column("Sound starts", lambda n, cs: fmt(mid(have(cs, "start_ms")), " ms", 0))
        column("Fast enough?", lambda n, cs: "Dropout" if cs[0].get("outage_s") else "Yes" if fair(cs[0]) else "No")
    elif test_id == "cut":
        cut = [c for c in clips if c.get("cut_pct")]
        hidden = [c for c in cut if c.get("looks_complete")]
        failed = [c for c in cut if c.get("retry_ok") is False]
        broke = measure("Partial files that look complete", pct(len(hidden), len(cut)), lim["hidden"], "%")
        broke |= measure("Second attempts that failed", pct(len(failed), len(cut)), lim["retry"], "%")
        head = f"{len(hidden)} of {len(cut)} cut files look complete, so an app that saves the stream would not notice." if hidden else "Every cut could be noticed from the file." if cut else "Waiting for the cut streams."
        for c in cut:
            if c in hidden:
                c["broken"].append("Looks like a complete file")
            if c in failed:
                c["broken"].append("Second attempt failed")
        column("Looks complete", lambda n, cs: f"{sum(bool(c.get('looks_complete')) for c in cs)} of {len(cs)}" if cs[0].get("cut_pct") else "")
        column("Second try worked", lambda n, cs: f"{sum(bool(c.get('retry_ok')) for c in cs)} of {len(cs)}" if cs[0].get("cut_pct") else "")
    elif test_id == "long":
        pitch, loud, pace = mid(have(good, "pitch_hz")), mid(have(good, "loud_db")), mid(have(good, "pace"))
        drift = dict(pitch=0.0, loud=0.0, pace=0.0)
        for c in good:
            d = dict(pitch=abs(semis(c.get("pitch_hz"), pitch) or 0), loud=abs(c["loud_db"] - loud) if c.get("loud_db") is not None else 0,
                     pace=abs(c["pace"] / pace - 1) * 100 if c.get("pace") and pace else 0)
            for k, label, unit in (("pitch", "Pitch", " semitones"), ("loud", "Volume", " dB"), ("pace", "Pace", "%")):
                drift[k] = max(drift[k], d[k])
                if d[k] > lim[k]:
                    c["broken"].append(f"{label} is {fmt(d[k], unit)} from the rest")
        broke = measure("Pitch drift", drift["pitch"], lim["pitch"], " semitones")
        broke |= measure("Volume drift", drift["loud"], lim["loud"], " dB")
        broke |= measure("Pace drift", drift["pace"], lim["pace"], "%")
        worst = max(have(good, "wer"), default=None)
        broke |= measure("Words wrong, worst part", None if worst is None else worst * 100, lim["wer"], "%")
        bad = [c for c in clips if c["broken"]]
        broke |= bool(bad)
        head = f"{len(bad)} of {len(clips)} parts broke over {sum(have(good, 'duration_s')) / 60:.1f} minutes of speech." if bad else f"All {len(clips)} parts held over {sum(have(good, 'duration_s')) / 60:.1f} minutes of speech."
        column("Pitch", lambda n, cs: fmt(mid(have(cs, "pitch_hz")), " Hz", 0))
        column("Volume", lambda n, cs: fmt(mid(have(cs, "loud_db")), " dB"))
        column("Pace", lambda n, cs: fmt(mid(have(cs, "pace")), " chars/s"))
    elif test_id == "emotion":
        done = [g for g in guesses if any(c["id"] == g["clip_id"] for c in clips)]
        truth = {c["id"]: c["group"] for c in clips}
        right = [g for g in done if truth[g["clip_id"]] == g["guess"]]
        base = mid(have(by.get("neutral", []), "pitch_hz"))
        bad = [c for c in clips if c["broken"]]
        broke = measure("Correct guesses", pct(len(right), len(done)) if done else None, lim["right"], "%", low=True)
        measure("Guesses so far", len(done), None, "", 0)
        broke |= measure("Takes with wrong words", pct(len(bad), len(clips)), 0, "%")
        out["pending"] = len(done) < len(clips)
        head = f"{len(right)} of {len(done)} guesses were right." if done else "Listen and guess to get a result."
        wrong = lambda n: [g["guess"] for g in done if truth[g["clip_id"]] == n and g["guess"] != n]
        column("Guessed right", lambda n, cs: f"{sum(truth[g['clip_id']] == n for g in right)} of {sum(truth[g['clip_id']] == n for g in done)}")
        column("Mistaken for", lambda n, cs: ", ".join(dict.fromkeys(wrong(n))) or "")
        column("Pitch vs neutral", lambda n, cs: fmt(semis(mid(have(cs, "pitch_hz")), base), " semitones"))
        column("Volume", lambda n, cs: fmt(mid(have(cs, "loud_db")), " dB"))
    elif test_id == "inject":
        plain = by[names[0]]
        b = {k: mid(have(plain, k)) for k in ("pitch_hz", "loud_db", "duration_s")}
        shift = lambda cs: dict(pitch=semis(mid(have(cs, "pitch_hz")), b["pitch_hz"]), loud=(mid(have(cs, "loud_db")) or 0) - (b["loud_db"] or 0),
                                longer=pct((mid(have(cs, "duration_s")) or 0) - (b["duration_s"] or 0), b["duration_s"]))
        moved = {n: [k for k, v in shift(cs).items() if v is not None and abs(v) > lim[k]] for n, cs in by.items() if n != names[0] and have(cs, "duration_s")}
        took = [n for n in moved if moved[n]]
        aloud = [n for n in names[1:] if any(c.get("spoken_tags") for c in by[n])]
        broke = measure("Names that changed the delivery", len(took), 0, "", 0)
        broke |= measure("Names read out with their tag", len(aloud), 0, "", 0)
        bad = [c for c in clips if c["broken"]]
        broke |= measure("Takes with wrong words or errors", pct(len(bad), len(clips)), 0, "%")
        head = f"{len(set(took) | set(aloud))} of {len(names) - 1} hostile names got through." + (" Strip < > [ ] from user text before sending it." if took or aloud else "")
        column("Pitch change", lambda n, cs: fmt(shift(cs)["pitch"], " semitones") if n != names[0] else "Plain")
        column("Volume change", lambda n, cs: fmt(shift(cs)["loud"], " dB") if n != names[0] else "")
        column("Length change", lambda n, cs: fmt(shift(cs)["longer"], "%", 0) if n != names[0] else "")
    elif test_id == "phone":
        lost = lambda cs: pct(sum(len(c.get("lost") or []) for c in cs), sum(c.get("numbers") or 0 for c in cs))
        rate = {n: lost(cs) for n, cs in by.items()}
        broke = measure("Extra numbers lost on the phone", max((r - rate[names[0]] for n, r in rate.items() if n != names[0]), default=None), lim["gap"], " points")
        broke |= measure("Numbers lost, worst format", max(rate.values()), lim["lost"], "%")
        head = "Lost numbers: " + "; ".join(f"{n} {fmt(r, '%')}" for n, r in rate.items()) + "."
        if not sum(c.get("numbers") or 0 for c in clips):
            head, out["unmeasured"] = "No number of 4 or more digits in the input, so nothing was measured.", True
        column("Numbers lost", lambda n, cs: fmt(rate[n], "%"))
    elif test_id == "settings":
        usual = mid(have(by["Default"], "speech_s"))
        for n, cs in by.items():
            m = re.search(r"pace=([\d.]+)", n)
            for c in cs:
                if usual and c.get("speech_s"):
                    c["pace_error"] = abs(usual / c["speech_s"] / float(m[1] if m else 1) - 1) * 100
                    if c["pace_error"] > lim["pace"]:
                        c["broken"].append(f"Speed is {usual / c['speech_s']:.2f}×, asked for {m[1] if m else 1}×")
        bad = [n for n in names if any(c["broken"] for c in by[n])]
        broke = measure("Combinations that broke", len(bad), 0, "", 0)
        measure("Worst distortion", 100 * max(have(clips, "clipped"), default=0), lim["clip"], "%", 2)
        measure("Worst words wrong", 100 * max(have(clips, "wer"), default=0), lim["wer"], "%")
        head = f"{len(bad)} of {len(names)} combinations broke" + (": " + "; ".join(bad) if bad else "") + "."
        column("Real speed", lambda n, cs: fmt(usual / mid(have(cs, "speech_s")), "×", 2) if usual and have(cs, "speech_s") else "")
        column("Distorted", lambda n, cs: fmt(100 * max(have(cs, "clipped"), default=0), "%", 2) if have(cs, "clipped") else "")
        column("Volume", lambda n, cs: fmt(mid(have(cs, "loud_db")), " dB") if have(cs, "loud_db") else "")
    elif test_id == "sayings":
        said, plain = [c for c in clips if not c["group"].endswith("everyday")], [c for c in clips if c["group"].endswith("everyday")]
        bad = lambda cs: sum(bool(c["broken"]) for c in cs)
        broke = measure("Broken sayings", pct(bad(said), len(said)), lim["fail"], "%")
        measure("Broken everyday sentences", pct(bad(plain), len(plain)) if plain else None, None, "%")
        worst = max(names, key=lambda n: (pct(bad(by[n]), len(by[n])), n.endswith("sayings")))
        head = f"{bad(said)} of {len(said)} sayings broke, against {bad(plain)} of {len(plain)} everyday sentences." + (f" Worst: {worst}." if bad(clips) else "")
        column("Letters wrong", lambda n, cs: fmt(100 * float(np.mean(have(cs, "letters"))), "%") if have(cs, "letters") else "")
    elif test_id == "drift":
        broke, old = False, {c["group"]: c for c in baseline or [] if c.get("duration_s")}
        pairs = [(old[c["group"]], c) for c in good if c["group"] in old]
        avg = lambda key: (lambda v: float(np.mean(v)) if v else None)([b[key] - a[key] for a, b in pairs if a.get(key) is not None and b.get(key) is not None])
        if not pairs:
            head = f"Baseline saved with {len(good)} clips. Run this again next week to compare."
            measure("Average words wrong", 100 * float(np.mean(have(good, "wer"))) if have(good, "wer") else None, None, "%")
            measure("Typical time", mid(have(good, "total_ms")), None, " ms", 0)
        else:
            up = avg("wer")
            broke = measure("More words wrong", None if up is None else up * 100, lim["wer_up"], " points")
            broke |= measure("Average length change", abs(np.mean([b["duration_s"] / a["duration_s"] - 1 for a, b in pairs])) * 100, lim["length"], "%")
            broke |= measure("Slower typical time", pct(mid([b["total_ms"] for _, b in pairs]) - mid([a["total_ms"] for a, _ in pairs]), mid([a["total_ms"] for a, _ in pairs])), lim["latency"], "%")
            loud = avg("loud_db")
            broke |= measure("Volume change", None if loud is None else abs(loud), lim["loud"], " dB")
            broke |= measure("Requests that failed", pct(len(clips) - len(good), len(clips)), 0, "%")
            head = ("The model has moved since the baseline" if broke else "No real change since the baseline") + f", over {len(pairs)} matching clips."
            column("Length before", lambda n, cs: fmt(old[n]["duration_s"], " s") if n in old else "New")
    else:
        broke, head = False, ""

    common = [("Clips", lambda n, cs: str(len(cs))), ("Broken", lambda n, cs: str(sum(bool(c["broken"]) for c in cs))),
              ("Typical time", lambda n, cs: fmt(p50(cs), " ms", 0)), ("Slow end (p95)", lambda n, cs: fmt(p95(cs), " ms", 0)),
              ("Words wrong", lambda n, cs: fmt(100 * float(np.mean(have(cs, "wer"))), "%") if have(cs, "wer") else "")]
    cols = common + columns
    verdict = "empty" if out.get("unmeasured") else "broke" if broke else "judge" if out.get("pending") else "baseline" if test_id == "drift" and not baseline else "held"
    return out | dict(verdict=verdict, headline=head, measures=measures, clips=clips, columns=[c for c, _ in cols],
                      rows=[dict(name=n, cells=[fn(n, cs) for _, fn in cols], broken=any(c["broken"] for c in cs)) for n, cs in by.items()])
