"""A page of a book, read aloud and checked. Every step is a Sarvam service:
Document AI finds the text, language detection picks the voice, transliteration rewrites English words that the voice often gets wrong,
Bulbul reads, Saaras listens, and two language models compare the two."""
import asyncio
import html
import re
import uuid

import httpx

import config
from chupke import engine
from db import store
from evaluator import audio
from lab.tests import split_long
from probe import judge
from probe.run import db
from runner.clients import to_wav
from runner.suites import CODES

CAP = 60         # credits for this page in total
SIZE = 480       # the model takes 500 characters
MOST = 6000      # characters of one page
TYPES = {b"%PDF": ("page.pdf", "application/pdf"), b"\x89PNG": ("page.png", "image/png"), b"\xff\xd8\xff": ("page.jpg", "image/jpeg")}
SKIP = {"page-number", "header", "footer", "image", "image-caption"}
PRICE = dict(translate=20 / 10_000, transliterate=20 / 10_000, lid=3.5 / 10_000)  # credits per character
LANG = {code: lang for lang, code in CODES.items() if lang in engine.CAST["sarvam"]}
EXTRA = "credit card"  # a word that is sent alone comes back translated ("Workshop" as "कार्यशाला"), so there is always a second one
LATIN = re.compile(r"[A-Za-z][A-Za-z'’-]*(?: [A-Za-z][A-Za-z'’-]*)*")


class Trouble(Exception):
    """Something to tell the person at the page."""


def tidy(text):
    """Only words and punctuation: the model reads HTML and Markdown marks aloud."""
    text = html.unescape(html.unescape(text))
    text = re.sub(r"</t[dh]>|</tr>|<br\s*/?>", ", ", text)
    text = re.sub(r"<[^>\n]{1,200}>|!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_#`|~\[\]<>]+|[\u200b\u2060\ufeff\u00ad]|[\U0001F000-\U0001FAFF\u2600-\u27BF\ufe0f]", " ", text)
    text = re.sub(r"(\s*,){2,}", ",", re.sub(r"[ \t\u00a0]+", " ", text))
    return re.sub(r"\s*\n\s*", "\n", text).strip(" ,\n")


def blocks(result):
    """The text of a Document AI answer in reading order."""
    out = []
    for doc in result.get("documents") or []:
        for page in doc.get("pages") or []:
            for b in sorted(page.get("blocks") or [], key=lambda b: b.get("reading_order") or 0):
                if b.get("layout_tag") not in SKIP and (t := tidy(b.get("text") or "")):
                    out.append(t)
    return "\n".join(out)


class Desk:
    def __init__(self):
        self.studio = engine.Studio("read", CAP)
        self.http = httpx.AsyncClient(base_url=config.BASE_URL, timeout=60, headers={"api-subscription-key": config.api_key()})

    async def call(self, con, kind, path, credits, units, **kw):
        budget = self.studio.budget(con)
        budget.check(credits)
        store.insert(con, "credit_ledger", dict(run_id="read", mode="live", kind=kind, units=units, credits=credits))
        r = await self.http.post(path, **kw)
        if r.status_code != 200 and r.status_code != 202 and r.status_code != 201:
            raise Trouble({402: "There are no Sarvam credits left.", 429: "Sarvam is busy right now. Wait a few seconds and try again."}.get(r.status_code, f"Sarvam could not do this step (HTTP {r.status_code})."))
        return r.json()

    async def scan(self, data):
        """The words on a photo or in a PDF."""
        kind = next((v for k, v in TYPES.items() if data.startswith(k)), None)
        if not kind:
            raise Trouble("Use a PDF, PNG or JPG file.")
        con = db()
        try:
            job = (await self.call(con, "doc-ai", "/doc-ai/v1/job/parse", 0.5, 1, files={"file": (kind[0], data, kind[1])}, data=dict(output_format="md")))["job_id"]
        finally:
            con.close()
        for _ in range(45):
            await asyncio.sleep(2)
            state = (await self.http.get(f"/doc-ai/v1/job/{job}/status")).json().get("status")
            if state in ("completed", "partially_completed"):
                r = await self.http.get(f"/doc-ai/v1/job/{job}/results")
                text = blocks(r.json()) if r.status_code == 200 else ""
                if not text:
                    raise Trouble("No words were found on this page.")
                return text[:MOST]
            if state in ("failed", "rejected"):
                raise Trouble("Document AI could not read this file.")
        raise Trouble("Document AI is taking too long. Try again with a smaller file.")

    async def language(self, text):
        con = db()
        try:
            code = (await self.call(con, "lid", "/text-lid", len(text[:900]) * PRICE["lid"], len(text[:900]), json=dict(input=text[:900]))).get("language_code")
        finally:
            con.close()
        if code not in LANG:
            raise Trouble("The voice model does not have a voice for this language yet." if code else "The language could not be recognised.")
        return LANG[code]

    async def native(self, text, lang):
        """English words written in the script of the language: "Workshop में" becomes "वर्कशॉप में". Short forms in capitals stay as they are."""
        words = sorted({w for w in LATIN.findall(text) if not w.isupper()}, key=len, reverse=True)
        if lang == "english" or not words:
            return text
        con, got = db(), {}
        try:
            for i in range(0, len(words), 20):
                part = [*words[i:i + 20], EXTRA]
                said = (await self.call(con, "transliterate", "/transliterate", sum(map(len, part)) * PRICE["transliterate"], len(part),
                                        json=dict(input=", ".join(part), source_language_code="en-IN", target_language_code=CODES[lang])))["transliterated_text"].split(",")
                if len(said) == len(part):  # otherwise nobody knows which word is which, so the text stays as it is
                    got |= {a: b.strip() for a, b in zip(part, said) if b.strip()}
        finally:
            con.close()
        return LATIN.sub(lambda m: got.get(m[0], m[0]), text)

    async def say(self, text, lang, want=None):
        """One request to the model, checked like a clip of the wide test. want: the text as printed, when the sent text was changed."""
        con, cid, want = db(), uuid.uuid4().hex, want or text
        try:
            voice = next(iter(engine.CAST["sarvam"][lang]))
            r = await self.studio.speak(con, "sarvam", dict(text=text, language_code=CODES[lang], model=config.MODEL, speaker=voice, pace=1.0), None, cid)
            if r.status != 200 or not r.audio:
                raise Trouble(engine.why(r))
            x, rate = audio.read_wav(r.audio)
            wav, seconds, heard, problems, words = to_wav(x, rate), len(x) / rate, [], None, []
            for piece, at in cut(x, rate):
                t, w = await self.studio.transcribe(con, "sarvam", to_wav(piece, rate), len(piece) / rate, lang, None)
                heard.append(t)
                words += [y | dict(start=y["start"] + at, end=y["end"] + at) for y in w or []]
            heard = " ".join(heard)
            reader = judge.Reader(con, self.studio.budget(con))
            try:
                problems = await reader.compare(want, heard)
            finally:
                await reader.close()
            facts = judge.signal(x, rate, words) | dict(pace=None, problems=problems)
            flags = judge.flags(dict(expect=200, count=None), 200, facts, problems, None)
            path = config.DATA / "probe-clips" / f"{cid}.wav"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(wav)
            store.insert(con, "probe_clips", dict(id=cid, stage="read", prompt="read", cat="read", lang=lang, voice=voice, model=config.MODEL, script=text, want=want, status=200, request_id=r.request_id, warnings_json=store.dumps(r.warnings),
                         audio_path=str(path.relative_to(config.DATA)), duration_s=seconds, total_ms=r.total_ms, transcript=heard, facts_json=store.dumps(facts), flags_json=store.dumps(flags)))
            return dict(id=cid, voice=voice, request_id=r.request_id, seconds=round(seconds, 1), heard=heard, flags=flags, unread=problems is None, ear=None, second=None)
        finally:
            con.close()


def cut(x, rate):
    """[(samples, start in seconds)]: Saaras takes 30 seconds at most."""
    if len(x) / rate <= 29:
        return [(x, 0.0)]
    from evaluator.asr import split
    out, at = [], 0.0
    for piece in split(x, rate):
        out.append((piece, at))
        at += len(piece) / rate
    return out


def pieces(text):
    return split_long(text, SIZE)
