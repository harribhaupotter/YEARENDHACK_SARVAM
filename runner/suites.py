"""Load and validate the YAML suites."""
import re

import yaml

import config

SUITES = config.ROOT / "suites"
CODES = {"hindi": "hi-IN", "marathi": "mr-IN", "hinglish": "hi-IN", "english": "en-IN",
         "bengali": "bn-IN", "tamil": "ta-IN", "telugu": "te-IN", "gujarati": "gu-IN", "kannada": "kn-IN",
         "malayalam": "ml-IN", "punjabi": "pa-IN", "odia": "od-IN"}
BASES = {"documented_rule", "admitted_weakness", "undocumented"}
EMOTIONS = "happy sad angry fear confused lust whisper shout".split()
SOUNDS = "LAUGH CRY SIGH COUGH".split()
TAG = re.compile(rf"</?(?:{'|'.join(EMOTIONS)})>|\[(?:{'|'.join(SOUNDS)})\]")


def strip_tags(text):
    return re.sub(r"\s+", " ", TAG.sub(" ", text)).strip()


def build(spec):
    """Repeat a unit to an exact code-point length, keeping the ending intact."""
    room = spec["length"] - len(spec["end"])
    text = spec["unit"] * (room // len(spec["unit"]))
    if spec["filler"]:
        text += spec["filler"] * ((room - len(text)) // len(spec["filler"]))
    text = text.rstrip()
    text += "!" * (room - len(text) - 1) + " " + spec["end"]
    assert len(text) == spec["length"]
    return text


def speakers():
    return yaml.safe_load((SUITES / "speakers.yaml").read_text())


def load(categories=None, ids=None):
    prompts, seen = [], set()
    for path in sorted(SUITES.glob("*.yaml")):
        if path.name == "speakers.yaml":
            continue
        suite = yaml.safe_load(path.read_text())
        for p in suite["prompts"]:
            if "build" in p:
                p["text"] = build(p["build"])
            if p["id"] in seen or p["lang"] not in CODES or p["basis"] not in BASES:
                raise ValueError(f"{path.name}: bad or duplicate prompt {p['id']}")
            seen.add(p["id"])
            p["category"] = suite["category"]
            p.setdefault("references", [strip_tags(p["text"])])
            p.setdefault("entities", [])
            p.setdefault("forbidden", [])
            p.setdefault("expect_status", 200)
            prompts.append(p)
    unknown = (set(categories or []) - {p["category"] for p in prompts}) | (set(ids or []) - seen)
    if unknown:
        raise ValueError(f"Unknown category or prompt: {', '.join(sorted(unknown))}")
    return [p for p in prompts
            if (not categories or p["category"] in categories) and (not ids or p["id"] in ids)]
