"""Plays a turn: make the audio, listen to it, judge it, save it, and test possible bugs again in the background."""
import asyncio
import hashlib
import json
import random
import uuid

import httpx

import config
from chupke import act, brain, levels, listen, practice, sounds, studies
from db import store
from evaluator import audio
from runner.budget import Budget, BudgetExceeded
from runner.clients import SarvamTTS, retry_after
from runner.suites import CODES

RETESTS = 5
FIX_TAKES = 3
FIXES = dict(each="a tag on every sentence", slow="a slower voice", alone="that part sent on its own")
CAST = {
    "sarvam": {
        "hindi": {"roopa_hi_narration": "Roopa, storyteller", "simran_hi_latenight": "Simran, late-night radio", "ratan_hi_latenight": "Ratan, late-night radio",
                  "ratan_hi_latenight_warm": "Ratan, warm", "sanchita_enhi_companion": "Sanchita, companion", "ashok_hi_news": "Ashok, news reader"},
        "english": {"neha_en_latenight": "Neha, late-night radio", "chandrika_en_stories": "Chandrika, storyteller", "aparna_en_companion": "Aparna, companion",
                    "shubh_en_narration_gentle": "Shubh, gentle narrator"},
        "marathi": {"mrunal_mr_narration": "Mrunal", "mukul_mr_stories": "Mukul"}, "bengali": {"bimal_bn_suspense": "Bimal"}, "punjabi": {"harpreet_pa_narration": "Harpreet"},
        "tamil": {"gokul_ta_narration": "Gokul"}, "telugu": {"kavitha_te_narration": "Kavitha", "tarun_te_narration": "Tarun"}, "kannada": {"suchitra_kn_narration": "Suchitra"},
        # The new model has no voices of its own for these three, so they borrow Hindi ones, as the docs allow.
        **{x: {"roopa_hi_narration": "Roopa", "ratan_hi_latenight": "Ratan"} for x in ("gujarati", "odia", "malayalam")},
    },
    "practice": {"hindi": {"lekha_hi": "Lekha, this Mac"}, "english": {"rishi_en": "Rishi, this Mac"}},
}
# What each voice sounds like when nothing is asked of it.
NORMAL = {
    "hindi": "आज सुबह बाज़ार में बहुत भीड़ थी। मैंने दो किलो आलू और थोड़ी सी मिठाई खरीदी। शाम को हम सब साथ बैठकर खाना खाएँगे।",
    "english": "The market was very crowded this morning. I bought two kilos of potatoes and some sweets. In the evening we will all sit down and eat together.",
    **{x: d["normal"] for x, d in levels.LINES.items() if "normal" in d},
}
TESTED = ("hindi", "english")  # the fixed test and the studies have their lines in these two
FIXED = [
    dict(level="sleeping", name="One whispered sentence", hindi="<whisper>मीरा, बाएँ दरवाज़े से जाओ।", english="<whisper>Meera, take the left door."),
    dict(level="corridor", name="Five whispered sentences, one tag",
         hindi="<whisper>धीरे चलो, मीरा। तीनों पहरेदार सो रहे हैं। चाबी दीये के नीचे रखी है। दीया सीढ़ियों के पास है। वहीं मेरा इंतज़ार करना।",
         english="<whisper>Walk slowly, Meera. All three guards are asleep. The key is under the lamp. The lamp is near the stairs. Wait for me right there."),
    dict(level="corridor", name="Five whispered sentences, a tag on each",
         hindi="<whisper>धीरे चलो, मीरा। <whisper>तीनों पहरेदार सो रहे हैं। <whisper>चाबी दीये के नीचे रखी है। <whisper>दीया सीढ़ियों के पास है। <whisper>वहीं मेरा इंतज़ार करना।",
         english="<whisper>Walk slowly, Meera. <whisper>All three guards are asleep. <whisper>The key is under the lamp. <whisper>The lamp is near the stairs. <whisper>Wait for me right there."),
    dict(level="distraction", name="A shout, then a whisper", hindi="<shout>अरे, उधर कौन है! <whisper>मीरा, दरवाज़ा खाली है।", english="<shout>Hey, who is over there! <whisper>Meera, the gate is clear."),
    dict(level="code", name="A whispered code", code="4715", hindi="<whisper>मीरा, कोड है 4 7 1 5।", english="<whisper>Meera, the code is 4 7 1 5."),
    dict(level="signal", name="A cough between two sentences", hindi="भाई, ज़रा चाँद तो देखो। [COUGH] आज कितनी सुंदर रात है।", english="Brother, look at the moon. [COUGH] What a beautiful night it is."),
    dict(level="party", name="A laugh, then normal speech", hindi="[LAUGH] महाराज, क्या मज़ेदार कहानी है। मैं अभी मिठाई लेकर आता हूँ।", english="[LAUGH] My lord, what a funny story. I will bring some sweets."),
    dict(level="ghost", name="A cry, a whisper and a sigh", hindi="[CRY] <whisper>यहाँ से चले जाओ। [SIGH] यह मेरी हवेली है।", english="[CRY] <whisper>Leave this place. [SIGH] This house is mine."),
]


def db():
    con = store.connect()
    con.executescript((config.ROOT / "chupke" / "schema.sql").read_text())
    return con


class Problem(Exception):
    """Something the player should read."""


class Studio:
    def __init__(self, run="chupke", cap=None):
        self.run, self.cap = run, cap  # whose credits are spent, and the most it may spend. None: the game's own limit
        self.tts = self.http = None
        self.player, self.quiet = asyncio.Semaphore(3), asyncio.Semaphore(1)  # retests never use the player's places
        self.locks, self.bases, self.jobs, self.checking = {}, {}, set(), set()
        self.fixed = dict(running=False, done=0, total=0, error=None)
        self.brain = brain.Brain(self.budget)
        self.cast = brain.Brain(lambda con: Budget(con, "chupke-voices", "live", config.CHUPKE_VOICE_CREDITS))  # the other people in the story. They cannot use up the credits for Mithu

    def _open(self):
        if self.tts is None:
            self.tts = SarvamTTS()
            self.http = httpx.AsyncClient(base_url=config.BASE_URL, timeout=60, headers={"api-subscription-key": config.api_key()})

    async def close(self):
        for j in list(self.jobs):
            j.cancel()
        await asyncio.gather(*self.jobs, return_exceptions=True)
        await self.brain.close()
        await self.cast.close()
        if self.tts:
            await self.tts.close()
            await self.http.aclose()
        self.tts = self.http = None

    def budget(self, con):
        try:
            return Budget(con, self.run, "live", self.cap or config.CHUPKE_CREDITS)
        except SystemExit as e:  # meant for the command line. Here it would stop the whole server
            raise Problem(str(e)) from None

    async def speak(self, con, mode, payload, parts, take, slip=practice.SLIP):
        if mode == "practice":
            return await practice.PracticeTTS().synthesize(payload, parts, take, slip)
        self._open()
        for attempt in range(1, 4):
            self.budget(con).reserve("tts", len(payload["text"]))
            r = await self.tts.synthesize(payload, "stream", take)
            if r.status not in (429, 503, 504) or attempt == 3:
                return r
            await asyncio.sleep(min(6, r.retry_after or 2 ** attempt))

    async def transcribe(self, con, mode, wav, seconds, lang, spoken, marks=None):
        """(transcript, [{text, start, end}]). No hint of the expected words is given: that would hide mistakes.
        codemix writes some native words in English letters in the other languages ("Pradip-এর"), so they are asked for in their own script."""
        if mode == "practice":
            return spoken, marks and marks["words"]  # the practice voice always says its words
        self._open()
        if seconds > 29:
            raise RuntimeError("The clip is longer than Saaras accepts in one request")
        for attempt in range(1, 4):
            self.budget(con).reserve("asr", seconds)
            r = await self.http.post("/speech-to-text", files={"file": ("clip.wav", wav, "audio/wav")},
                                     data=dict(model="saaras:v4", mode="codemix" if lang in TESTED else "transcribe", language_code=CODES[lang], timestamp_granularity="word"))
            if r.status_code == 200:
                body = r.json()
                words = [w for w in body.get("words") or [] if None not in (w.get("start"), w.get("end"))]
                return body["transcript"], words or None
            if r.status_code not in (429, 500, 503, 504) or attempt == 3:
                raise RuntimeError(f"Saaras answered HTTP {r.status_code}")
            await asyncio.sleep(min(6, retry_after(r.headers) or 2 ** attempt))

    async def base(self, con, mode, voice, lang):
        """This voice speaking normally. Made once per voice, then kept on disk."""
        model = config.MODEL if mode == "sarvam" else "practice"
        key = hashlib.sha256(f"{mode}|{model}|{voice}|{lang}|{NORMAL[lang]}".encode()).hexdigest()[:16]
        async with self.locks.setdefault(key, asyncio.Lock()):
            if key not in self.bases:
                path = config.DATA / "chupke" / "normal" / f"{key}.wav"
                if not path.exists():
                    payload = dict(text=NORMAL[lang], language_code=CODES[lang], model=model, speaker=voice, pace=1.0)
                    r = await self.speak(con, mode, payload, levels.read(NORMAL[lang])[0], 0, slip=0)
                    if r.status != 200 or not r.audio:
                        raise Problem(why(r))
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(r.audio)
                self.bases[key] = await asyncio.to_thread(lambda: listen.baseline([audio.read_wav(path.read_bytes())]))
            return self.bases[key]

    async def take(self, con, mode, level, script, code, voice, lang, pace, take, attempt=1, gate=None):
        """One clip, judged."""
        parts = levels.read(script)[0]
        payload = dict(text=script, language_code=CODES[lang], model=config.MODEL if mode == "sarvam" else "practice", speaker=voice, pace=pace)
        async with gate or self.player:
            base, r = await asyncio.gather(self.base(con, mode, voice, lang), self.speak(con, mode, payload, parts, take))
            if r.status != 200 or not r.audio:
                raise Problem(why(r))
            samples, rate = audio.read_wav(r.audio)
            seconds = len(samples) / rate
            moments, heard = await asyncio.gather(asyncio.to_thread(listen.listen, samples, rate, base),
                                                  self.transcribe(con, mode, r.audio, seconds, lang, r.mock_spoken, getattr(r, "marks", None)), return_exceptions=True)
        if isinstance(moments, Exception):
            raise moments
        if isinstance(heard, BudgetExceeded):
            raise heard
        note = None
        if isinstance(heard, Exception):  # judge the style anyway, and say the words were not checked
            heard, note = (None, None), f"The words were not checked: {heard}"
        found = None
        if level.get("sounds") or levels.sounds(script):
            if mode == "practice":
                found = r.marks["sounds"]  # the practice voice knows what it did: only real clips need a detector
            elif heard[1]:
                found = await asyncio.to_thread(sounds.find, samples, rate, heard[1])
        x = listen.resample(samples, rate)
        breath = None if mode == "practice" else lambda a, b: sounds.breath(x, a, b)
        result = await asyncio.to_thread(levels.judge, level, script, code, moments, seconds, heard[0], heard[1], attempt, found, breath)
        moments = levels.with_sounds(moments, found, show=True)
        result["note"] = note
        return dict(payload=payload, res=r, seconds=seconds, moments=moments, transcript=heard[0], result=result)

    async def keep(self, con, mode, level, script, code, voice, lang, pace, attempt, source, gate=None, name=None):
        """Make one clip, judge it and save it."""
        tid = uuid.uuid4().hex[:12]
        t = await self.take(con, mode, level, script, code, voice, lang, pace, tid, attempt, gate)
        path = config.DATA / "chupke" / "clips" / f"{tid}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(t["res"].audio)
        r = t["result"]
        store.insert(con, "chupke_turns", dict(
            id=tid, mode=mode, source=source, model=t["payload"]["model"], level=name or level["id"], lang=lang, voice=voice, code=code, attempt=attempt,
            payload_json=store.dumps(t["payload"]), request_id=t["res"].request_id, warnings_json=store.dumps(t["res"].warnings),
            audio_path=str(path.relative_to(config.DATA)), duration_s=t["seconds"], total_ms=t["res"].total_ms, transcript=t["transcript"],
            moments_json=store.dumps(t["moments"]), result_json=store.dumps(r), outcome=r["outcome"], fault=r["fault"], kind=r["kind"]))
        return tid, t

    async def perform(self, wav, base, lang, lines, wanted):
        """The player's own performance as cards. The recording is not saved."""
        samples, rate = audio.read_wav(wav)
        if base is None:
            return dict(base=await asyncio.to_thread(act.normal, samples, rate))
        con = db()
        try:
            transcript, words = await self.transcribe(con, "sarvam", wav, len(samples) / rate, lang, None)
        except RuntimeError as e:
            raise Problem(f"Your line could not be written down: {e}")
        finally:
            con.close()
        if not words:
            raise Problem("We could not hear any words. Move closer to the microphone and try again.")
        return dict(cards=await asyncio.to_thread(act.direction, samples, rate, base, lines, transcript, words, wanted), heard=transcript)

    async def turn(self, mode, level_id, script, code, voice, lang, pace, attempt, source="game", retest=True, gate=None):
        level, con = levels.BY_ID[level_id], db()
        try:
            tip, unknown = levels.preflight(level, script, code)
            for tag in sorted(set(unknown)):
                store.insert(con, "chupke_wishes", dict(mode=mode, tag=tag, lang=lang, level=level_id))
            if tip:
                return dict(outcome="edit", tips=tip)
            if mode == "sarvam" and source == "game" and not await self.brain.means(con, level, " ".join(p["text"] for p in levels.read(script)[0]), code):
                return dict(outcome="edit", tips=[f"Your line has the right words, but {level.get('listener', 'Meera')} would get the wrong message. It must say: {brain.said(level, code)}."])
            tid, t = await self.keep(con, mode, level, script, code, voice, lang, pace, attempt, source, gate)
            r = t["result"]
            if r["fault"] == "voice" and retest:
                self.checking.add(tid)
                self.background(self.again(tid))
            return r | dict(id=tid, duration=round(t["seconds"], 2), moments=levels.as_heard(r["parts"], t["moments"]), transcript=t["transcript"], warnings=t["res"].warnings,
                            retesting=RETESTS if r["fault"] == "voice" and retest else 0)
        finally:
            con.close()

    def background(self, work):
        job = asyncio.create_task(work)
        self.jobs.add(job)
        job.add_done_callback(lambda j: (self.jobs.discard(j), j.cancelled() or j.exception()))

    async def again(self, tid):
        """One bad clip proves little. Send the identical request again, and if words were lost, the same words with no tags."""
        con = db()
        try:
            row = store.decode(con.execute("SELECT * FROM chupke_turns WHERE id=?", [tid]).fetchone())
            level, script, pace = levels.BY_ID[row["level"]], row["payload"]["text"], row["payload"]["pace"]
            plan = [("same", script)] * RETESTS + ([("plain", levels.plain(script))] if row["kind"] == "words" else [])
            for n, (kind, text) in enumerate(plan, 1):
                try:
                    t = await self.take(con, row["mode"], level, text, row["code"], row["voice"], row["lang"], pace, f"{tid}-{n}", gate=self.quiet)
                except (Problem, ValueError) as e:
                    store.insert(con, "chupke_retests", dict(turn_id=tid, kind=kind, failed=None, detail=str(e)))
                    continue
                r = t["result"]
                path = config.DATA / "chupke" / "clips" / f"{tid}-{n}.wav"
                path.write_bytes(t["res"].audio)
                if row["kind"] == "words":
                    failed = None if t["transcript"] is None else any(f["heard"] is False for f in r["facts"])
                elif row["kind"] == "sound":
                    failed = None if not r["sounds"] or any(s["status"] == "unclear" for s in r["sounds"]) else any(s["status"] != "ok" for s in r["sounds"])
                else:  # a style slip must be a style slip again, not some other problem
                    failed = None if any(p["ok"] is None for p in r["parts"]) else any(p["ok"] is False for p in r["parts"])
                store.insert(con, "chupke_retests", dict(turn_id=tid, kind=kind, failed=None if failed is None else int(failed), detail=r["detail"],
                                                        request_id=t["res"].request_id, audio_path=str(path.relative_to(config.DATA)), transcript=t["transcript"]))
            await self.find_fix(con, tid, row, level)
        except BudgetExceeded:
            pass  # the report shows how many retests were done
        finally:
            self.checking.discard(tid)
            con.close()

    async def find_fix(self, con, tid, row, level):
        """The problem repeats. Change one thing at a time and see what makes it go away."""
        bad = con.execute("SELECT COALESCE(SUM(failed),0) FROM chupke_retests WHERE turn_id=? AND kind='same'", [tid]).fetchone()[0]
        if bad < 2 or row["kind"] not in ("style", "sound"):
            return
        for fix, (script, pace) in fixes(row).items():
            for n in range(FIX_TAKES):
                try:
                    t = await self.take(con, row["mode"], studies.LEVEL, script, None, row["voice"], row["lang"], pace, f"{tid}-{fix}-{n}", gate=self.quiet)
                except (Problem, ValueError) as e:
                    store.insert(con, "chupke_retests", dict(turn_id=tid, kind=f"fix:{fix}", failed=None, detail=str(e)))
                    continue
                path = config.DATA / "chupke" / "clips" / f"{tid}-{fix}-{n}.wav"
                path.write_bytes(t["res"].audio)
                r = t["result"]
                ok = [p["ok"] for p in r["parts"]] if row["kind"] == "style" else [{"ok": True, "unclear": None}.get(s["status"], False) for s in r["sounds"]]
                failed = 1 if False in ok else None if None in ok or not ok else 0
                store.insert(con, "chupke_retests", dict(turn_id=tid, kind=f"fix:{fix}", failed=failed, detail=script, request_id=t["res"].request_id, audio_path=str(path.relative_to(config.DATA)), transcript=t["transcript"]))

    def study_jobs(self, mode, takes, arms=None):
        """What is still missing for `takes` clips of every arm on every voice. A second run only fills the gaps."""
        con = db()
        try:
            have = {tuple(r)[:3]: r[3] for r in con.execute(
                "SELECT level, lang, voice, COUNT(*) FROM chupke_turns WHERE source='study' AND mode=? GROUP BY 1,2,3", [mode])}
        finally:
            con.close()
        return [(arm, lang, v) for arm in arms or studies.ARMS for lang in TESTED for v in CAST[mode][lang] for _ in range(takes - have.get((arm, lang, v), 0))]

    async def run_studies(self, mode, takes, arms=None):
        """Arms are mixed, so a slow minute at Sarvam cannot favour one of them."""
        jobs = self.study_jobs(mode, takes, arms)
        random.shuffle(jobs)
        await self.many(jobs, lambda con, arm, lang, v: self.keep(con, mode, studies.LEVEL, studies.ARMS[arm][lang], None, v, lang, 1.0, 1, "study", name=arm))

    def study_cost(self, mode, takes):
        """(clips, credits)"""
        jobs = self.study_jobs(mode, takes)
        if mode == "practice":
            return len(jobs), 0.0
        con = db()
        try:
            b = self.budget(con)
            return len(jobs), round(sum(b.tts_cost(n := len(studies.ARMS[arm][lang])) + b.asr_cost(n / 9) for arm, lang, _ in jobs), 2)
        finally:
            con.close()

    def fixed_cost(self, mode, langs, takes):
        """Credits for the fixed test: speech, transcripts and a first recording of each voice. Retries are not included."""
        if mode == "practice":
            return 0.0
        con = db()
        try:
            b, total = self.budget(con), 0.0
            for lang in langs:
                chars = sum(len(f[lang]) for f in FIXED) * takes
                total += len(CAST[mode][lang]) * (b.tts_cost(chars + len(NORMAL[lang])) + b.asr_cost(chars / 9))
            return round(total, 2)
        finally:
            con.close()

    async def run_fixed(self, mode, langs, takes):
        jobs = [(lang, v, f) for _ in range(takes) for lang in langs for v in CAST[mode][lang] for f in FIXED]
        await self.many(jobs, lambda con, lang, v, f: self.keep(con, mode, levels.BY_ID[f["level"]], f[lang], f.get("code"), v, lang, 1.0, 1, "fixed"))

    async def many(self, jobs, work):
        """Runs many clips and stops at the first problem that would hit them all."""
        self.fixed = dict(running=True, done=0, total=len(jobs), error=None)

        async def one(job):
            if self.fixed["error"]:
                return
            con = db()
            try:
                await work(con, *job)
            except BudgetExceeded as e:
                self.fixed["error"] = f"Stopped by the credit limit: {e}"
            except (Problem, ValueError) as e:
                self.fixed["error"] = str(e)
            finally:
                con.close()
            self.fixed["done"] += 1
        try:
            await asyncio.gather(*(one(j) for j in jobs))
        finally:
            self.fixed["running"] = False


def fixes(row):
    """{fix: (script, pace)}, each one change away from the line that failed."""
    script, pace, parts = row["payload"]["text"], row["payload"]["pace"], row["result"]["parts"]
    out = {"slow": (script, round(max(0.5, pace * 0.8), 2))}
    if row["kind"] == "style":
        bad = next((p for p in parts if p["ok"] is False), None)
        tag = lambda p: p["text"] if p["asked"] == "normal" else f"<{p['asked']}>{p['text']}"
        if bad and len(parts) > 1:
            out["alone"] = (tag(bad), pace)
        if len(parts) > 1 and not levels.sounds(script) and len({p["asked"] for p in parts}) == 1 and parts[0]["asked"] != "normal":
            each = " ".join(map(tag, parts))
            if each != script:
                out["each"] = (each, pace)
    else:
        s = next((s for s in row["result"]["sounds"] if s["status"] not in ("ok", "unclear")), None)
        if s and len(parts) > 1:
            near = parts[min(s["pos"], len(parts) - 1)]
            out["alone"] = (f"[{s['kind'].upper()}] {near['text']}", pace)
    return out


def why(r):
    if r.status in (401, 403):
        return "Sarvam refused the key. Check SARVAM_API_KEY and TTS_MODEL in .env."
    if r.status == 402:
        return "The Sarvam account is out of credits. Practice mode still works."
    if r.status == 429:
        return "Sarvam is busy right now. Wait a few seconds and try again."
    if r.status == 0:
        return "Could not reach Sarvam. Check your internet connection, or switch to the practice voice."
    try:
        said = json.loads(r.error or "")["error"]["message"]
    except (ValueError, KeyError, TypeError):
        said = r.error or "no sound came back"
    return f"The voice service answered {r.status}: {said[:200]}"


studio = Studio()
