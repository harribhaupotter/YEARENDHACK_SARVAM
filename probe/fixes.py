"""Can a user repair a word that the new model gets wrong? Two ways: Sarvam's pronunciation dictionary, and writing the word another way.

    python -m probe.fixes 25        at most 25 credits. A second run only does the words that are missing

The model's guide recommends the dictionary, but the dictionary's own page only names v3 and v4 Flash. So a dictionary that says
"Elephant" for "Zebra" shows without any doubt whether the model uses it. (On 27 December 2026 it did, 5 times out of 5.)
"""
import asyncio
import json
import sys
import uuid

import httpx

import config
from chupke import engine
from db import store
from evaluator import audio, text as T
from probe.run import db
from runner.clients import to_wav
from runner.suites import CODES

ZEBRA = "Please open the Zebra door and wait there."
WORDS = {"en-IN": {"Zebra": "Elephant", "Hydroxychloroquine": "Hydroxy chloro queen"}, "hi-IN": {"Workshop": "वर्कशॉप"}, "kn-IN": {"₹10,450": "ಹತ್ತು ಸಾವಿರದ ನಾಲ್ಕು ನೂರ ಐವತ್ತು ರೂಪಾಯಿ"}}
# (name, prompt of the wide test, word, the same word written another way, what must be heard)
FIX = [("Workshop", "mixed languages/hindi/1", "Workshop", "वर्कशॉप", ("workshop", "वर्कशॉप", "वर्कशाप")), ("Hydroxychloroquine", "names/english/5", "Hydroxychloroquine", "Hydroxy chloro queen", ("hydroxychloroquine", "hydroxychloroqueen")),
       ("₹10,450 in Kannada", "mixed languages/kannada/3", "₹10,450", "ಹತ್ತು ಸಾವಿರದ ನಾಲ್ಕು ನೂರ ಐವತ್ತು ರೂಪಾಯಿ", ("10450", "ಹತ್ತು ಸಾವಿರದ ನಾಲ್ಕು ನೂರ ಐವತ್ತು", "ಹತ್ತು ಸಾವಿರದ ನಾನೂರ ಐವತ್ತು"))]


def heard(transcript, accept):
    """The word is there, also when the transcriber splits it."""
    flat = "".join(T.words(transcript or ""))
    return any("".join(T.words(a)) in flat for a in accept)


async def main(cap):
    con, studio = db(), engine.Studio("fixes", cap)
    head = {"api-subscription-key": config.api_key()}
    f = config.DATA / "probe-clips" / "fixes.json"
    out, gate = json.loads(f.read_text()) if f.exists() else [], asyncio.Semaphore(3)
    done = {r["test"] for r in out}
    async with httpx.AsyncClient(base_url=config.BASE_URL, headers=head, timeout=60) as h:
        url = "/text-to-speech/pronunciation-dictionary"
        r = await h.post(url, files={"file": ("dict.json", json.dumps(dict(pronunciations=WORDS), ensure_ascii=False).encode(), "application/json")})
        r.raise_for_status()
        made = r.json()["dictionary_id"]
        try:
            async def one(test, arm, model, voice, lang, script, accept, extra):
                async with gate:
                    payload = dict(text=script, language_code=CODES[lang], model=model, speaker=voice, pace=1.0) | extra
                    r = await studio.speak(con, "sarvam", payload, None, uuid.uuid4().hex)
                    row = dict(test=test, arm=arm, model=model, status=r.status, request_id=r.request_id, warnings=r.warnings, error=r.error)
                    if r.status == 200 and r.audio:
                        x, rate = audio.read_wav(r.audio)
                        said, _ = await studio.transcribe(con, "sarvam", to_wav(x, rate), len(x) / rate, lang, None)
                        row |= dict(heard=said, ok=heard(said, accept))
                        path = config.DATA / "probe-clips" / f"fix-{r.request_id}.wav"
                        path.write_bytes(to_wav(x, rate))
                    out.append(row)
            voice = next(iter(engine.CAST["sarvam"]["english"]))
            jobs = [one("swap", "dictionary", config.MODEL, voice, "english", ZEBRA, ("elephant",), dict(dict_id=made)) for _ in range(5) if "swap" not in done]
            for name, pid, word, other, accept in FIX:
                if name in done:
                    continue
                p = con.execute("SELECT script, voice, lang FROM probe_clips WHERE prompt=? LIMIT 1", [pid]).fetchone()
                for _ in range(10):
                    jobs.append(one(name, "as it is", config.MODEL, p["voice"], p["lang"], p["script"], accept, {}))
                    jobs.append(one(name, "dictionary", config.MODEL, p["voice"], p["lang"], p["script"], accept, dict(dict_id=made)))
                    jobs.append(one(name, "written another way", config.MODEL, p["voice"], p["lang"], p["script"].replace(word, other), accept, {}))
            for e in await asyncio.gather(*jobs, return_exceptions=True):
                if isinstance(e, Exception):
                    print(type(e).__name__, e)
        finally:
            gone = await h.delete(url, params=dict(dict_id=made))
            print("dictionary deleted:", gone.status_code)
            await studio.close()
    f.write_text(store.dumps(out))
    show(out)


def show(out):
    groups = {}
    for r in out:
        groups.setdefault((r["test"], r["arm"], r["model"]), []).append(r)
    for k, rs in sorted(groups.items()):
        print(*k, f"{sum(bool(r.get('ok')) for r in rs)} of {len(rs)}", {r["status"] for r in rs}, (rs[0].get("heard") or rs[0]["error"] or "")[:130], rs[0]["warnings"])


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1])))
