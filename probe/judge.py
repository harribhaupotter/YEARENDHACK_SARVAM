"""Decides which clips of the wide test are suspects. A suspect is not a bug until somebody has listened to it."""
import json
import re

import httpx

import config
from db import store
from evaluator import audio, text as T
from runner.clients import retry_after

GAP_S = 2.0      # seconds without a word inside a clip
TAIL_S = 1.5     # and after the last word
ODD = 1.8        # this many times longer or shorter than the usual pace of the same voice
READERS = {"sarvam-105b": dict(price=(10, 25), extra=dict(reasoning_effort="low")), "gemma4": dict(price=(35, 90), extra={})}  # rupees per million tokens in and out
ASK = """A computer voice was given SCRIPT. A transcriber wrote down what it heard as HEARD. Find words of the SCRIPT that were skipped, words that were added, and words, numbers or names that were said as a clearly different one.

These are NOT mistakes: different spelling or script for the same sound, English words written in Indian letters or the other way round, numbers as digits or as words, symbols, units, formulas, links and short forms written as they are spoken ("H2SO4" as "H two S O four", "@" as "at the rate", "₹" as "rupees", "10 AM" as "ten a m"), numbers read digit by digit, punctuation, spaces, small endings joined or split, filler sounds such as "uh" or "umm" left out, emoji, invisible characters and Markdown marks left out.

SCRIPT: {script}
HEARD: {heard}

Answer with JSON only: {{"problems": [{{"kind": "missing" | "added" | "different", "script": "...", "heard": "..."}}]}}. Use an empty list when the message came through."""


class Reader:
    """Two language models from different companies compare the script with the transcript. Both must see a problem."""

    def __init__(self, con, budget):
        self.con, self.budget = con, budget
        self.http = httpx.AsyncClient(base_url=config.BASE_URL, timeout=120, headers={"api-subscription-key": config.api_key()})

    async def close(self):
        await self.http.aclose()

    async def ask(self, model, script, heard, extra=None):
        """[{kind, script, heard}], or None when the answer cannot be used."""
        import asyncio
        m = READERS[model]
        body = dict(model=model, temperature=0, max_tokens=9000, messages=[dict(role="user", content=ASK.format(script=script, heard=heard))]) | (extra or m["extra"])
        for attempt in range(1, 5):
            self.budget.check(0.05)
            try:
                r = await self.http.post("/v2/chat/completions", json=body)
            except httpx.HTTPError:
                r = None
            if r is not None and r.status_code == 200:
                break
            if r is not None and r.status_code not in (429, 500, 502, 503, 504) or attempt == 4:
                return None
            await asyncio.sleep((r is not None and retry_after(r.headers)) or 3 * 2 ** attempt)
        d = r.json()
        used = d.get("usage") or {}
        cost = (used.get("prompt_tokens", 0) * m["price"][0] + used.get("completion_tokens", 0) * m["price"][1]) / 1e6
        store.insert(self.con, "credit_ledger", dict(run_id=self.budget.run_id, mode="live", kind="llm", units=used.get("total_tokens", 0), credits=cost))
        said = d["choices"][0]["message"].get("content") or ""
        found = re.search(r"\{.*\}", said, re.S)
        try:
            out = json.loads(found[0])["problems"]
            return [dict(kind=str(p.get("kind")), script=str(p.get("script") or ""), heard=str(p.get("heard") or "")) for p in out if isinstance(p, dict)]
        except (TypeError, ValueError, KeyError):
            return None

    async def compare(self, script, heard):
        """What both readers call a problem. Empty: fine. None: they could not say."""
        if T.words(script) == T.words(heard):
            return []
        first = await self.ask("gemma4", script, heard)  # quick and strict, so it goes first
        return first if not first else await self.ask("sarvam-105b", script, heard)


def signal(samples, rate, words):
    """Lengths of the places where nobody speaks. words: [{text, start, end}] from the transcriber."""
    info = audio.analyse(samples, rate)
    seconds = len(samples) / rate
    out = dict(silent=info["silent"], clipped=round(info["clipped"], 5), gap=0.0, gap_at=None, tail=0.0)
    if words:
        spans = sorted((w["start"], w["end"]) for w in words)
        last = spans[0][1]
        for a, b in spans[1:]:
            if a - last > out["gap"]:
                out |= dict(gap=round(a - last, 2), gap_at=round(last, 2))
            last = max(last, b)
        out["tail"] = round(seconds - last, 2)
        if spans[0][0] > out["gap"]:
            out |= dict(gap=round(spans[0][0], 2), gap_at=0.0)
    return out


def repeats(want, heard):
    """How often the counted word was heard. Spellings one letter off count, because the transcriber varies them."""
    word, n = want
    goal = T.words(word)[0]
    near = lambda w: w.startswith(goal) or T.distance(w, goal) <= max(1, len(goal) // 3)
    return sum(near(w) for w in T.words(heard)), n


def flags(p, status, facts, problems, usual):
    """[{kind, note}] for one clip."""
    out = []
    add = lambda kind, note: out.append(dict(kind=kind, note=note))
    if p["expect"] and status != p["expect"]:
        add("status", f"HTTP {status}, expected {p['expect']}")
    if status != 200 or p["expect"] == 400:
        return out
    if facts["silent"]:
        add("silent", "No sound")
        return out
    if facts.get("heard_times") is not None:
        got, want = facts["heard_times"], p["count"][1]
        if abs(got - want) >= 2:
            add("count", f"Said {got} times, the script has {want}")
    elif problems:
        add("words", "; ".join(f"{x['kind']}: {x['script'] or '–'} → {x['heard'] or '–'}" for x in problems[:4]))
    if facts["gap"] > GAP_S:
        add("gap", f"{facts['gap']:.1f} s without a word, at {facts['gap_at']:.1f} s")
    if facts["tail"] > TAIL_S:
        add("tail", f"{facts['tail']:.1f} s after the last word")
    if usual and facts["pace"] and not 1 / ODD < facts["pace"] / usual < ODD:
        add("length", f"{facts['pace'] / usual:.1f} times the usual length")
    if facts["clipped"] > 0.001:
        add("distorted", f"{facts['clipped']:.1%} of the clip is cut off")
    return out
