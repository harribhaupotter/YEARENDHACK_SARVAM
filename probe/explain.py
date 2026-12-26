"""What the worst texts mean, for people who do not read the language. The translations are rough. Sarvam's transliteration into
English letters is not used: it changed Kannada, Tamil and Malayalam words into Hindi ones ("indu" became "aaji").

    python -m probe.explain 15        at most 15 credits; a second run only does what is missing
"""
import asyncio
import json
import sys

import httpx

import config
from book.page import PRICE
from chupke import engine
from db import store
from probe import report
from probe.run import db
from runner.suites import CODES


def saved():
    f = config.DATA / "probe-clips" / "explain.json"
    return json.loads(f.read_text()) if f.exists() else {}


async def main(cap):
    con, studio, out = db(), engine.Studio("explain", cap), saved()
    async with httpx.AsyncClient(base_url=config.BASE_URL, timeout=40, headers={"api-subscription-key": config.api_key()}) as h:
        async def ask(kind, path, key, text, lang, **more):
            credits = len(text) * PRICE[kind]
            studio.budget(con).check(credits)
            store.insert(con, "credit_ledger", dict(run_id="explain", mode="live", kind=kind, units=len(text), credits=credits))
            r = await h.post(path, json=dict(input=text, source_language_code=CODES[lang], target_language_code="en-IN") | more)
            return r.json().get(key) if r.status_code == 200 else None
        for r in report.build()["repeats"]:
            if r["id"] in out or r["lang"] == "english" or r["cat"] == "repeats" or not r["breaks"]:
                continue
            out[r["id"]] = dict(means=await ask("translate", "/translate", "translated_text", r["script"], r["lang"], model="sarvam-translate:v1"))
            print(r["id"], out[r["id"]], flush=True)
    await studio.close()
    (config.DATA / "probe-clips" / "explain.json").write_text(store.dumps(out))


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1])))
