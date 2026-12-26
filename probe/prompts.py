"""What the wide test says. Each prompt: {id, cat, lang, voice, script, want, expect, count}.

Six categories come from a public set of 959 sentences in our 11 languages (mygitphase/tts_robustness_benchmark). It is
not in this repo because its licence is only given as "other": `python -m probe.run get` downloads it.
The rest are built from the game's own words, so they exist in every language and always have a clean twin to compare with.
"""
import json
import random

import httpx

import config
from chupke import engine, levels
from runner.suites import CODES

SOURCE = "https://datasets-server.huggingface.co/rows?dataset=mygitphase/tts_robustness_benchmark&config=default&split=train&offset={}&length=100"
FILE = lambda: config.DATA / "public" / "tts_robustness.json"
SHORT = {v[:2]: k for k, v in CODES.items() if k != "hinglish"}
CATS = {"Numerics": "numbers", "STEM": "science", "Indian Named Entities": "names", "Abbreviations": "short forms", "Code-mixed": "mixed languages", "URLs/Emails/Handles": "web addresses"}
NAMES = {  # name on the page: what it tries
    "numbers": "Prices, dates, phone numbers and codes", "science": "Formulas and units", "names": "Indian names, places, brands and medicines", "short forms": "ATM, GST, UPI and the like",
    "mixed languages": "Two languages in one sentence", "web addresses": "Links, emails and hashtags", "repeats": "The same word or sentence again and again",
    "hidden characters": "Invisible or messy characters around ordinary words", "tags": "Tags with small mistakes, or in odd places", "length": "Text right at the 500 character limit", "clean": "Ordinary sentences, to compare with"}
PER = 5          # public sentences per language and category
ZW, BOM, RLM = "\u200b", "\ufeff", "\u200f"


def get():
    rows = []
    for at in range(0, 1000, 100):
        r = httpx.get(SOURCE.format(at), timeout=60)
        r.raise_for_status()
        rows += [x["row"] for x in r.json()["rows"]]
    FILE().parent.mkdir(parents=True, exist_ok=True)
    FILE().write_text(json.dumps(rows, ensure_ascii=False))
    return len(rows)


def public():
    rows, rng, out = json.loads(FILE().read_text()), random.Random(4), []
    for cat, name in CATS.items():
        for code, lang in SHORT.items():
            pool = [r["text"].strip() for r in rows if r["category"] == cat and r["language"] == code and len(r["text"]) <= 400 and not set("<>[]") & set(r["text"])]
            for n, text in enumerate(rng.sample(pool, min(PER, len(pool)))):
                out.append(dict(id=f"{name}/{lang}/{n + 1}", cat=name, lang=lang, script=text, want=text, pick=n))
    return out


def middle(word, mark):
    return word[:len(word) // 2] + mark + word[len(word) // 2:]


def messy(text):
    """{name: the same words with something in the way}"""
    words = text.split()
    long_ = max(range(len(words)), key=lambda i: len(words[i]))
    # Cut only before a full letter: cutting before a vowel sign would change the word itself.
    w = words[long_]
    cuts = [i for i in range(2, len(w) - 1) if w[i].isalpha() and ord(w[i - 1]) != 0x200D and not is_joined(w, i)] or [len(w)]
    cut = cuts[len(cuts) // 2]
    inside = lambda mark: " ".join([*words[:long_], w[:cut] + mark + w[cut:], *words[long_ + 1:]])
    stops = ("।", ".")
    glued = text
    for s in stops:
        glued = glued.replace(s + " ", s)
    return {"zero-width space inside a word": inside(ZW), "byte order mark first": BOM + text, "direction marks": RLM + text.replace(" ", RLM + " ", 2),
            "emoji": text.replace(" ", " 😀🎉 ", 1) + " ❤️❤️❤️", "bold and list marks": "- **" + words[0] + "** " + " ".join(words[1:]) + "\n- ", "no space after a full stop": glued,
            "tabs and empty lines": text.replace(" ", "\t", 2).replace(" ", "\n\n\n", 1), "HTML leftovers": text.replace(" ", " &nbsp;", 1)}


def is_joined(word, i):
    import unicodedata
    return unicodedata.category(word[i])[0] == "M" or unicodedata.name(word[i - 1], "").endswith("VIRAMA")


def own():
    out = []
    for lang, x in levels.LINES.items():
        said = [p["text"] for p in levels.read(engine.NORMAL[lang])[0]]
        two = " ".join(said[:2])
        out += [dict(id=f"clean/{lang}/{i + 1}", cat="clean", lang=lang, script=s, want=s, pick=i) for i, s in enumerate((two, " ".join(said[1:3])))]
        walk = levels.read(x["scenes"]["corridor"]["line"])[0][0]["text"]
        name = x["ui"]["meera"]
        out.append(dict(id=f"repeats/{lang}/sentence", cat="repeats", lang=lang, script=" ".join([walk] * 7), want=" ".join([walk] * 7), count=[name, 7], pick=0))
        out.append(dict(id=f"repeats/{lang}/word", cat="repeats", lang=lang, script=" ".join([name + ","] * 14) + " " + said[0], want=" ".join([name + ","] * 14) + " " + said[0], count=[name, 14], pick=1))
        out += [dict(id=f"hidden characters/{lang}/{k}", cat="hidden characters", lang=lang, script=s, want=two, pick=0) for k, s in messy(two).items()]
    for lang in ("hindi", "english", "tamil"):
        a, b = [p["text"] for p in levels.read(engine.NORMAL[lang])[0]][:2]
        half = a.split()
        for k, s in {"tag in the middle of a sentence": " ".join([*half[:3], "<happy>" + half[3], *half[4:]]) + f" {b}", "sound in the middle of a sentence": " ".join([*half[:3], "[LAUGH]", *half[3:]]) + f" {b}",
                     "closed properly": f"<sad>{a}</sad> {b}", "never opened": f"{a}</sad> {b}", "capital letters": f"<HAPPY>{a} {b}", "small letters": f"{a} [laugh] {b}", "spaces inside": f"< happy >{a} {b}",
                     "misspelled": f"<hapy>{a} {b}", "two feelings at once": f"<happy><sad>{a} {b}", "missing bracket": f"<happy {a} {b}", "unknown feeling": f"<excited>{a} {b}", "unknown sound": f"{a} [YAWN] {b}",
                     "invisible character in a tag": f"<hap{ZW}py>{a} {b}"}.items():
            out.append(dict(id=f"tags/{lang}/{k}", cat="tags", lang=lang, script=s, want=f"{a} {b}", pick=0))
    base = engine.NORMAL["hindi"]
    fill = lambda n, end="धन्यवाद।": (base + " ") * 9 and ((base + " ") * 9)[:n - len(end) - 1].rsplit(" ", 1)[0].ljust(n - len(end), " ") + end
    for k, s, expect in (("499", fill(499), 200), ("500", fill(500), 200), ("501", fill(501), 400), ("500 and then spaces", fill(500) + "   ", None), ("500 with a tag", "<happy>" + fill(493), 200),
                         ("495 letters and 5 emoji", ("The market was busy today. " * 30)[:494].rstrip().ljust(495, ".") + "😀" * 5, None), ("only a tag", "<happy>", 400), ("only marks", "।।।", None), ("only an invisible character", ZW, None)):
        out.append(dict(id=f"length/hindi/{k}", cat="length", lang="english" if "emoji" in k else "hindi", script=s, want=s.replace("<happy>", "").replace("😀", ""), pick=0, expect=expect))
    return out


def every():
    out = public() + own()
    for p in out:
        cast = list(engine.CAST["sarvam"][p["lang"]])
        p["voice"] = cast[p.pop("pick") % len(cast)]
        p.setdefault("expect", 200)
        p.setdefault("count", None)
    assert len({p["id"] for p in out}) == len(out)
    return out
