"""Test cases for the live dashboard: batch suites, comparison cases and ones added by users."""
import json

import yaml

import config
from runner import suites

DOCS = {
    "documented_rule": "The docs promise this works.",
    "admitted_weakness": "The docs warn that this can go wrong.",
    "undocumented": "The docs do not say what should happen.",
}


def _defaults(case):
    case.setdefault("references", [suites.strip_tags(case["text"])])
    case.setdefault("entities", [])
    case.setdefault("forbidden", [])
    case.setdefault("settings", {})
    case.setdefault("transport", "stream")
    case.setdefault("expect_status", 200)
    if case["expect_status"] == "any":
        case["expect_status"] = None
    case.setdefault("speaker", default_speakers()[case["lang"]])
    case["listen"] = True
    case["note"] = case["look"]
    return case


def default_speakers():
    """Documented voices. Languages without their own borrow one, as the docs allow."""
    own = {lang: names[0] for lang, names in suites.speakers().items()}
    own |= dict(english="aparna_en_companion", bengali="bimal_bn_suspense", tamil="gokul_ta_narration",
                telugu="kavitha_te_narration", kannada="suchitra_kn_narration", punjabi="harpreet_pa_narration")
    return {lang: own.get(lang, "aparna_en_companion") for lang in suites.CODES}


def load(con):
    data = yaml.safe_load((config.ROOT / "cases" / "comparison.yaml").read_text())
    groups, out = dict(data["groups"]), []
    for c in data["cases"]:
        if "build" in c:
            c["text"] = suites.build(c["build"])
        out.append(_defaults(c))
    for path in sorted(suites.SUITES.glob("*.yaml")):
        if path.name != "speakers.yaml":
            suite = yaml.safe_load(path.read_text())
            groups[suite["category"]] = suite["title"]
    for p in suites.load():
        look = p.get("note") or ("Listen for: " + ", ".join(e["name"] for e in p["entities"]) if p["entities"]
                                 else "Compare the words and the delivery.")
        out.append(_defaults(p | dict(name=p["id"], docs=DOCS[p["basis"]], look=look)))
    groups["custom"] = "Added by you"
    for row in con.execute("SELECT id, case_json FROM cases ORDER BY created_at, id"):
        out.append(_defaults(json.loads(row["case_json"]) | dict(id=row["id"])))
    return groups, out


def voices():
    return yaml.safe_load((config.ROOT / "cases" / "voices.yaml").read_text())
