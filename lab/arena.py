"""Blind listening game: New TTS model against another model, same text, matched volume."""
import asyncio
import json
import math
import random
import re
import uuid
from collections import Counter
from datetime import datetime, timezone

import numpy as np

import config
from db import store
from lab import engine, net, tests
from runner import suites
from runner.budget import Budget
from runner.clients import to_wav

REASONS = ["Wrong or missing words", "Robotic", "Wrong accent", "Flat emotion", "Too fast or slow", "Noise or glitch"]
OLD_VOICES = {"english": "ratan ishita", "hindi": "shubh priya", "hinglish": "shubh priya", "telugu": "shubh neha", "kannada": "shubh neha", "bengali": "rehan roopa",
      "tamil": "ratan ishita", "odia": "shubh ritu", "malayalam": "shubh pooja", "marathi": "ratan priya", "punjabi": "mani roopa", "gujarati": "ratan priya"}
MALE = set("shubh ratan mukul anand ashok varun rustom aravind bimal kunal advait girish nachiket mani mahesh aryaman sunny rehan chirag vipul ojas mohit dev deven ashwin kalpit rohan tarun gokul".split())


def models():
    return [config.MODEL, *(m for m in config.OTHER_TTS_RATES if m != config.OLD_MODEL and m != config.MODEL)]


def opponents():
    return [m for m in config.OTHER_TTS_RATES if m != config.MODEL]


def voice(model, speaker, lang):
    """The older model has its own voice names, so pick its recommended voice of the same gender."""
    if model != config.OLD_MODEL:
        return speaker
    male, female = OLD_VOICES[lang].split()
    return male if speaker.split("_")[0] in MALE else female


def pool(lang, inputs, con):
    """Lines from every test's inputs in this language, one or two sentences each."""
    out = []
    for t in tests.TESTS:
        for x in inputs(con, t["id"]):
            for line in x["text"].splitlines():
                name, bar, rest = line.partition("|")
                own = name.strip().lower() if bar and name.strip().lower() in suites.CODES else x["lang"]
                line = suites.strip_tags(re.sub(r"\{name\}", "राज", rest if bar and own == name.strip().lower() else line))
                if own == lang and len(line) > 25:
                    out += [p for p in tests.split_long(line, 220) if len(p) > 25]
    return out or ["नमस्ते, आज आप कैसे हैं? आपका order कल तक पहुँच जाएगा।"]


async def create(con, lang, text, opponent, speaker):
    http = engine.tools()[0]
    round_id = uuid.uuid4().hex
    folder = config.AUDIO_DIR / "arena"
    folder.mkdir(parents=True, exist_ok=True)

    async def speak(model):
        budget = Budget(con, "arena", "live", config.TOTAL_BUDGET, model)
        body = dict(text=text, language_code=suites.CODES[lang], model=model, speaker=voice(model, speaker, lang), output_audio_codec="wav", speech_sample_rate=24000)
        for attempt in (1, 2, 3):
            budget.reserve("tts", len(text))
            res = await http.fetch(body, "rest")
            if res["status"] not in engine.RETRY:
                break
            await asyncio.sleep(res["retry_after"] or attempt)
        if res["status"] != 200:
            raise RuntimeError(f"{config.label(model)} failed: HTTP {res['status']} {res['error'] or ''}")
        samples, rate = net.decode(res["data"])
        # Louder usually wins a blind test, so both sides are set to the same level.
        level = net.sound(samples, rate)["loud_db"]
        gain = min(10 ** ((-20 - level) / 20), 0.98 / max(1e-6, float(np.abs(samples).max()))) if level is not None else 1
        path = folder / f"{uuid.uuid4().hex}.wav"
        path.write_bytes(to_wav(samples * gain, rate))
        return dict(model=model, speaker=body["speaker"], audio=str(path.relative_to(config.DATA)), total_ms=res["total_ms"])
    pair = list(await asyncio.gather(speak(config.MODEL), speak(opponent)))
    random.shuffle(pair)
    store.insert(con, "arena_rounds", dict(id=round_id, created_at=datetime.now(timezone.utc).isoformat(),
                                           round_json=store.dumps(dict(text=text, lang=lang, opponent=opponent, left=pair[0], right=pair[1]))))
    return dict(id=round_id, text=text, lang=lang)


def board(con):
    """Wins by opponent and by language, with a 95% range so a few votes are not over-read."""
    groups, why, recent = {}, Counter(), []
    for r in con.execute("SELECT * FROM arena_rounds WHERE choice IS NOT NULL ORDER BY created_at"):
        d = json.loads(r["round_json"])
        result = r["choice"] if r["choice"] in ("tie", "both_bad") else "win" if d[r["choice"]]["model"] == config.MODEL else "loss"
        for key in (("Opponent", d["opponent"]), ("Language", d["lang"].capitalize())):
            groups.setdefault(key, Counter())[result] += 1
        if result == "loss":
            why.update(json.loads(r["reasons_json"] or "[]"))
        recent.append(dict(result=result, text=d["text"], opponent=d["opponent"], lang=d["lang"], voter=r["voter"]))
    rows = []
    for (kind, name), c in groups.items():
        n = c["win"] + c["loss"]
        low = high = None
        if n:
            p, z = c["win"] / n, 1.96
            middle, half = (p + z * z / 2 / n) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
            low, high = 100 * (middle - half), 100 * (middle + half)
        rows.append(dict(kind=kind, name=name, wins=c["win"], losses=c["loss"], ties=c["tie"], both_bad=c["both_bad"], rate=100 * c["win"] / n if n else None, low=low, high=high))
    streak = 0
    for r in reversed(recent):
        if r["result"] != "win":
            break
        streak += 1
    return dict(rows=rows, why=why.most_common(), recent=recent[-10:][::-1], rounds=len(recent), streak=streak)
