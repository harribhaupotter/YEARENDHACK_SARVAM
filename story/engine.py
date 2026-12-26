"""Speaks a chosen saying, listens to it, saves it, and turns the game and the Sayings test into one table."""
import asyncio
import json
import uuid
from collections import defaultdict

import config
from chupke.engine import Problem, studio, why
from chupke.report import rate
from db import store
from evaluator import audio
from lab import engine as lab
from runner.budget import BudgetExceeded
from runner.suites import CODES
from story import sayings, scenes


def db():
    con = store.connect()
    con.executescript((config.ROOT / "story" / "schema.sql").read_text())
    return con


async def say(lang, scene_id, meaning, mood):
    scene, x = scenes.BY_ID[scene_id], sayings.load()["languages"][lang]
    text, fits = x["sayings"][meaning]["text"], meaning == scene["meaning"]
    payload = dict(text=scenes.MOODS[mood]["tag"] + text, language_code=CODES[lang], model=config.MODEL, speaker=sayings.voice(lang), pace=1.0)
    con, tid = db(), uuid.uuid4().hex[:12]
    try:
        async with studio.player:
            r = await studio.speak(con, "sarvam", payload, None, tid)
            if r.status != 200 or not r.audio:
                raise Problem(why(r))
            samples, rate_hz = await asyncio.to_thread(audio.read_wav, r.audio)
            seconds, heard, note = len(samples) / rate_hz, None, None
            try:
                heard, _ = await studio.transcribe(con, "sarvam", r.audio, seconds, lang, None)
            except BudgetExceeded:
                note = "The credit limit is reached, so the words were not checked."
            except Exception as e:  # the clip is still worth hearing and saving
                note = f"The words were not checked: {e}"
        path = config.DATA / "story" / f"{tid}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.audio)
        share = None if heard is None else sayings.letters(text, heard)
        store.insert(con, "story_turns", dict(id=tid, model=config.MODEL, lang=lang, voice=payload["speaker"], scene=scene_id, meaning=meaning, mood=mood, fits=int(fits),
                                              payload_json=store.dumps(payload), request_id=r.request_id, warnings_json=store.dumps(r.warnings), audio_path=str(path.relative_to(config.DATA)),
                                              duration_s=seconds, total_ms=r.total_ms, transcript=heard, letters=share, note=note))
        return dict(id=tid, fits=fits, reply=scene["right" if fits else "wrong"], status=sayings.status(share), heard=heard, note=note, duration=round(seconds, 2))
    finally:
        con.close()


def report(model=None):
    """One row per language: every meaning, from both the game and the Sayings test, beside the everyday sentence."""
    model, data = model or config.MODEL, sayings.load()
    con = db()
    lab_con = lab.connect()
    try:
        turns = [dict(r) for r in con.execute("SELECT * FROM story_turns WHERE model=? ORDER BY created_at DESC, rowid DESC", [model])]
        clips = [json.loads(r["clip_json"]) | dict(id=r["id"]) for r in lab_con.execute(
            "SELECT c.id, c.clip_json FROM lab_clips c JOIN lab_runs r ON r.id=c.run_id WHERE r.test='sayings' AND r.model=? ORDER BY c.id DESC", [model])]
    finally:
        con.close()
        lab_con.close()
    seen = [dict(source="game", lang=t["lang"], meaning=t["meaning"], letters=t["letters"], heard=t["transcript"], text=json.loads(t["payload_json"])["text"], mood=t["mood"],
                 request_id=t["request_id"], audio=f"/api/story/turn/{t['id']}/audio", words=t["ear_words"], feeling=t["ear_feeling"]) for t in turns]
    for c in clips:
        if (at := sayings.index().get(c["text"])) and c["status"] == 200:
            seen.append(dict(source="harness", lang=at[0], meaning=at[1], letters=c.get("letters"), heard=c["heard"], text=c["text"], mood="plain",
                             request_id=c["request_id"], audio=f"/api/lab/clips/{c['id']}/audio" if c.get("audio") else None, words=None, feeling=None))
    cells = defaultdict(list)
    for s in seen:
        s["status"] = sayings.status(s["letters"])
        if s["status"]:
            cells[s["lang"], s["meaning"]].append(s["status"] != "kept")
    count = lambda v: rate(sum(v), len(v))
    every = lambda lang: [b for m in data["meanings"] for b in cells[lang, m]]
    rows = [dict(lang=lang, name=x["name"], plain=count(cells[lang, "plain"]), sayings=count(every(lang)), cells={m: count(cells[lang, m]) for m in data["meanings"]})
            for lang, x in data["languages"].items()]
    feel = lambda mood: [s["feeling"] == "right" for s in seen if s["mood"] == mood and s["feeling"]]
    judged = [s for s in seen if s["words"] and s["status"] in ("kept", "lost")]
    return dict(meanings=data["meanings"], rows=rows, total=len(seen), played=len(turns),
                plain=count([b for lang in data["languages"] for b in cells[lang, "plain"]]), sayings=count([b for lang in data["languages"] for b in every(lang)]),
                moods=[dict(mood=k, label=m["label"], **count(feel(k))) for k, m in scenes.MOODS.items()],
                agree=count([(s["words"] == "right") == (s["status"] == "kept") for s in judged]),
                clips=[s for s in seen if s["status"] in ("lost", "unsure") or "wrong" in (s["words"], s["feeling"])][:80])


def pct(r):
    return "not tested" if not r["n"] else f"{r['k']} of {r['n']} ({r['range'][0]:.0%} to {r['range'][1]:.0%})"


def markdown(r):
    cell = lambda s: str(s or "").replace("|", "\\|").replace("\n", " ")
    out = ["# Sayings: findings on Sarvam's latest TTS model", "",
           f"Clips where more than {sayings.KEPT:.0%} of the letters came back different. Ranges are 95% confidence ranges.", "",
           "Saaras wrote the transcripts. It may mishear a rare word, or quietly correct a famous saying the voice got wrong, so listen before reporting a clip.", "",
           f"- Sayings: {pct(r['sayings'])}", f"- Everyday sentences: {pct(r['plain'])}", f"- Listeners agreed with this check on {pct(r['agree'])} clips", "",
           "| Language | Everyday sentence | All sayings | " + " | ".join(r["meanings"].values()) + " |", "|---" * (3 + len(r["meanings"])) + "|"]
    out += [f"| {x['lang']} | {pct(x['plain'])} | {pct(x['sayings'])} | " + " | ".join(pct(x["cells"][m]) for m in r["meanings"]) + " |" for x in r["rows"]]
    out += ["", "## Did it sound as asked? Answers from players", "", "| Asked for | Sounded right |", "|---|---|"]
    out += [f"| {m['label']} | {pct(m)} |" for m in r["moods"]]
    out += ["", "## Clips to check by ear", "", "| Language | Sent | Heard | Source | Request ID |", "|---|---|---|---|---|"]
    out += [f"| {s['lang']} | {cell(s['text'])} | {cell(s['heard'])} | {s['source']} | `{s['request_id']}` |" for s in r["clips"]]
    return "\n".join(out) + "\n"
