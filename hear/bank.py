"""Makes the clips people judge by ear. They are made once and then never change, so many listeners hear the same thing.

    python -m hear.bank plan                what is missing, and the price
    python -m hear.bank make 120            make it, spending at most 120 credits

code     Mithu says a four-digit code. Control: the same line in a full voice.
fade     Four whispered sentences in a mixed order, so the last place is not always the same sentence.
         Control: single sentences put together, whispered up to a known place and spoken after it.
sound    A laugh, cry, sigh or cough between two everyday sentences. Control: no sound at all.
emotion  An everyday sentence in five feelings and in none, so the words give nothing away.
join     A piece of the story in one request, and the same piece in two requests put together.
         Control: the second half is another voice.
"""
import asyncio
import random
import sys
import uuid

import numpy as np

import config
from chupke import engine, levels, studies
from db import store
from evaluator import audio
from runner.budget import BudgetExceeded
from runner.clients import to_wav
from runner.suites import CODES

FEELINGS = ("happy", "sad", "angry", "fear", "confused")
SOUNDS = ("laugh", "cry", "sigh", "cough")
DEEP = ("hindi", "tamil")  # the emotion test is large in these two
SECOND = dict(hindi="ratan_hi_latenight", tamil="aravind_ta_suspense")
# Plain sentences with no feeling in the words. The other languages use the three in engine.NORMAL.
PLAIN = dict(
    hindi=["किताब मेज़ पर रखी है।", "बस दस बजे यहाँ से जाती है।", "उसने खिड़की बंद कर दी।", "दुकान सड़क के उस पार है।", "मैंने कल उसे फ़ोन किया था।", "चाय रसोई में बनी हुई है।", "वे लोग अगले हफ़्ते आएँगे।"],
    tamil=["புத்தகம் மேசையில் இருக்கிறது.", "பேருந்து பத்து மணிக்கு இங்கிருந்து கிளம்பும்.", "அவள் ஜன்னலை மூடினாள்.", "கடை சாலையின் அந்தப் பக்கம் இருக்கிறது.", "நான் நேற்று அவனுக்கு போன் செய்தேன்.", "தேநீர் சமையலறையில் இருக்கிறது.", "அவர்கள் அடுத்த வாரம் வருவார்கள்."],
)
GAP_S = 0.4  # used between joined parts when the unbroken reading has no clear pause there


def db():
    con = store.connect()
    con.executescript((config.ROOT / "hear" / "schema.sql").read_text())
    return con


def sentences(text):
    return [p["text"] for p in levels.read(text)[0]]


def plan():
    """Every clip the bank should hold. The list is always the same, so a second run only fills the gaps."""
    rng, out = random.Random(26), []

    def add(kind, lang, voice, arm, item, control=False, **kw):
        out.append(dict(kind=kind, lang=lang, voice=voice, arm=arm, item=str(item), control=control) | kw)
    for lang, x in levels.LINES.items():
        cast = list(engine.CAST["sarvam"][lang])
        voice = lambda n: cast[n % len(cast)]
        for n in range(8):
            code = "".join(rng.sample("0123456789", 4))
            add("code", lang, voice(n), "whisper" if n < 6 else "normal", n, n >= 6, code=code)
        said = sentences(x["scenes"]["corridor"]["line"])
        for n in range(8):
            order = rng.sample(range(4), 4)
            arm = "once" if n < 4 else "each" if n < 6 else "built"
            add("fade", lang, voice(n), arm, "".join(map(str, order)), arm == "built", parts=[said[i] for i in order], stop=(2, 3)[n % 2] if arm == "built" else None)
        a, b, c = sentences(engine.NORMAL[lang])[:3]
        for n, kind in enumerate((*SOUNDS, "none") * 2):
            add("sound", lang, voice(n // 5), kind, n // 5, kind == "none", parts=[(a, b), (b, c)][n // 5])
        lines = [a, b, c, *PLAIN.get(lang, [])]
        for v in ([cast[0], SECOND[lang]] if lang in DEEP else [cast[0]]):
            for take in range(3 if lang in DEEP else 1):
                for i, line in enumerate(lines):
                    for f in (*FEELINGS, "neutral"):
                        add("emotion", lang, v, f, f"{i}", False, line=line, take=take)
        beats = [t for t in levels.STORY[lang]["beats"].values() if len(sentences(t)) >= 2]
        for n in range(5):
            text = beats[n % len(beats)]
            add("join", lang, voice(n), "other voice" if n == 4 else "two requests", n, n == 4, parts=sentences(text), swap=rng.random() < 0.5)
    return out


def key(c):
    return (c["kind"], c["lang"], c["voice"], c["arm"], c["item"], c.get("take", 0))


def missing():
    con = db()
    try:
        have = {(r["kind"], r["lang"], r["voice"], r["arm"], r["item"], store.decode(r)["detail"].get("take", 0)) for r in con.execute("SELECT * FROM hear_clips")}
    finally:
        con.close()
    return [c for c in plan() if key(c) not in have]


def trim(x, rate, floor=-45):
    """Cuts the silence at both ends, keeping 30 ms."""
    info = audio.analyse(x, rate)
    if info["silent"]:
        return x
    pad = int(0.03 * rate)
    a, b = int(info["lead_s"] * rate), len(x) - int(info["trail_s"] * rate)
    return x[max(0, a - pad):b + pad]


def pause_near(x, rate, share):
    """(start, end) in seconds of the clearest pause around this share of the clip, or None."""
    step = rate // 100
    f = x[:len(x) // step * step].reshape(-1, step)
    quiet = np.sqrt((f ** 2).mean(axis=1)) < 10 ** (-42 / 20)
    runs, start = [], None
    for i, q in enumerate([*quiet, False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            runs.append((start / 100, i / 100))
            start = None
    total = len(x) / rate
    near = [r for r in runs if r[1] - r[0] >= 0.15 and abs((r[0] + r[1]) / 2 / total - share) < 0.18 and r[0] > 0.2 and r[1] < total - 0.2]
    return max(near, key=lambda r: r[1] - r[0], default=None)


def join(pieces, rate, gaps):
    out = [pieces[0]]
    for p, g in zip(pieces[1:], gaps):
        out += [np.zeros(int(g * rate)), p]
    return np.concatenate(out)


def fade_answer(parts):
    """The first whispered sentence that did not stay a whisper: "1" to "4", "never", or None when the computer is not sure."""
    for i, p in enumerate(parts, 1):
        if p["heard"] == "unclear":
            return None
        if p["heard"] != "whisper":
            return str(i)
    return "never"


class Maker:
    def __init__(self, cap):
        self.studio, self.gate, self.con = engine.Studio("hear", cap), asyncio.Semaphore(3), db()
        self.done, self.failed = 0, []

    async def say(self, text, lang, voice, take):
        payload = dict(text=text, language_code=CODES[lang], model=config.MODEL, speaker=voice, pace=1.0)
        r = await self.studio.speak(self.con, "sarvam", payload, None, take)
        if r.status != 200 or not r.audio:
            raise engine.Problem(engine.why(r))
        x, rate = audio.read_wav(r.audio)
        return x, rate, dict(payload=payload, request_id=r.request_id, warnings=r.warnings)

    async def judged(self, level, script, code, lang, voice):
        """A clip with the game's own judge."""
        t = await self.studio.take(self.con, "sarvam", level, script, code, voice, lang, 1.0, uuid.uuid4().hex, gate=asyncio.Semaphore(1))
        x, rate = audio.read_wav(t["res"].audio)
        return x, rate, t["result"], dict(payload=t["payload"], request_id=t["res"].request_id, warnings=t["res"].warnings, transcript=t["transcript"])

    async def make(self, c):
        lang, voice, b = c["lang"], c["voice"], None
        detail = dict(take=c.get("take", 0))
        if c["kind"] == "code":
            line = levels.LINES[lang]["scenes"]["code"]["line"].replace("{code}", " ".join(c["code"]))
            x, rate, r, req = await self.judged(levels.BY_ID["code"], ("<whisper>" if c["arm"] == "whisper" else "") + line, c["code"], lang, voice)
            truth, machine, said = c["code"], r["digits"] or None, line
        elif c["kind"] == "fade":
            said = " ".join(c["parts"])
            truth = None
            if c["arm"] == "built":
                got = await asyncio.gather(*(self.say(("<whisper>" if i < c["stop"] - 1 else "") + p, lang, voice, uuid.uuid4().hex) for i, p in enumerate(c["parts"])))
                rate, pieces = got[0][1], [trim(g[0], g[1]) for g in got]
                x, at, spans = join(pieces, rate, [0.3] * 3), 0.0, []
                for p in pieces:
                    spans.append([round(at, 2), round(at + len(p) / rate, 2)])
                    at += len(p) / rate + 0.3
                req, truth, machine = [g[2] for g in got], str(c["stop"]), None
            else:
                script = "<whisper>" + (" <whisper>" if c["arm"] == "each" else " ").join(c["parts"])
                x, rate, r, req = await self.judged(levels.BY_ID["corridor"], script, None, lang, voice)
                if len(r["parts"]) != 4:
                    raise engine.Problem("The clip is silent")
                machine, spans = fade_answer(r["parts"]), [[p["start"], p["end"]] for p in r["parts"]]
            detail["spans"] = spans
        elif c["kind"] == "sound":
            p, q = c["parts"]
            script = f"{p} {q}" if c["arm"] == "none" else f"{p} [{c['arm'].upper()}] {q}"
            x, rate, r, req = await self.judged(studies.LEVEL, script, None, lang, voice)
            s = (r["sounds"] or [None])[0]
            truth, said = c["arm"], script
            machine = "none" if s is None or s["status"] in ("missing", "moved") else None if s["status"] == "unclear" else s["heard"]
        elif c["kind"] == "emotion":
            said = c["line"] if c["arm"] == "neutral" else f"<{c['arm']}>{c['line']}"
            x, rate, req = await self.say(said, lang, voice, uuid.uuid4().hex)
            truth, machine = c["arm"], None
        else:
            half = (len(c["parts"]) + 1) // 2
            one, two = " ".join(c["parts"][:half]), " ".join(c["parts"][half:])
            cast = [v for v in engine.CAST["sarvam"][lang] if v != voice]
            # Where a language has one voice, the control borrows a very different one.
            other = (cast or [v for v in ("simran_hi_latenight", "ratan_hi_latenight") if v != voice])[-1]
            whole, first, last = await asyncio.gather(self.say(f"{one} {two}", lang, voice, 1), self.say(one, lang, voice, 2), self.say(two, lang, other if c["control"] else voice, 3))
            rate = whole[1]
            x, (p, q) = trim(whole[0], rate), (trim(first[0], rate), trim(last[0], rate))
            pause = pause_near(x, rate, len(p) / (len(p) + len(q)))
            gap = pause[1] - pause[0] if pause else GAP_S
            b = join([p, q], rate, [gap])
            b = b * min(1 / max(1e-6, np.abs(b).max()), np.sqrt((x ** 2).mean() / max(1e-9, (b ** 2).mean())))  # same loudness, so volume is no clue
            detail |= dict(gap=round(gap, 2), seam=round(len(p) / rate, 2), pause=pause)
            req, said, machine, truth = [whole[2], first[2], last[2]], " ".join(c["parts"]), None, "1" if c["swap"] else "2"
            if c["swap"]:
                x, b = b, x
        cid = uuid.uuid4().hex
        folder = config.DATA / "hear"
        folder.mkdir(parents=True, exist_ok=True)
        paths = []
        for name, wave in ((f"{cid}.wav", x), (f"{cid}-b.wav", b)):
            if wave is not None:
                (folder / name).write_bytes(to_wav(wave, rate))
                paths.append(f"hear/{name}")
        store.insert(self.con, "hear_clips", dict(id=cid, kind=c["kind"], lang=lang, voice=voice, arm=c["arm"], item=c["item"], model=config.MODEL, control=int(c["control"]), truth=truth,
                     machine=machine, said=said, detail_json=store.dumps(detail | dict(requests=req)), audio_path=paths[0], audio_b=paths[1] if b is not None else None, duration_s=len(x) / rate))

    async def run(self, todo):
        random.Random(1).shuffle(todo)  # a slow minute at Sarvam cannot favour one kind

        async def one(c):
            async with self.gate:
                if any(isinstance(e, BudgetExceeded) for e in self.failed):
                    return
                try:
                    await self.make(c)
                except (engine.Problem, BudgetExceeded, ValueError) as e:
                    self.failed.append(e)
                    print(*key(c), e, flush=True)
            self.done += 1
            if self.done % 50 == 0:
                print(f"{self.done} of {len(todo)}", flush=True)
        try:
            await asyncio.gather(*(one(c) for c in todo))
        finally:
            await self.studio.close()
        spent = self.con.execute("SELECT COALESCE(SUM(credits),0) FROM credit_ledger WHERE run_id='hear'").fetchone()[0]
        print(f"Finished. {self.done - len(self.failed)} clips, {len(self.failed)} not made. {spent:.1f} credits so far.")


if __name__ == "__main__":
    todo = missing()
    if sys.argv[1:2] == ["make"]:
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else None
        asyncio.run(Maker(float(sys.argv[2])).run(random.Random(2).sample(todo, limit) if limit else todo))
    else:
        kinds = [c["kind"] for c in todo]
        print({k: kinds.count(k) for k in dict.fromkeys(kinds)}, "clips are missing")
