import re

import numpy as np
import pytest
from fastapi.testclient import TestClient

import config
from app import live
from app.main import app
from db import store
from runner import cases, suites
from runner.clients import Synth, to_wav

WAV = to_wav(np.sin(np.arange(22050 * 2) / 9) * 0.3)


class FakeTTS:
    def __init__(self):
        self.sent, self.reply = [], lambda p: Synth(200, WAV, 100, [50, 90], request_id="r")

    async def synthesize(self, payload, transport, take):
        self.sent.append(payload)
        return self.reply(payload)


class Ears:
    name, paid, text = "fake", True, "नमस्ते दुनिया"

    async def transcribe(self, *_):
        return self.text


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("TTS_CREDITS_PER_10K_CHARS", "10")
    monkeypatch.setenv("ASR_CREDITS_PER_HOUR", "29.4")
    c = TestClient(app)
    c.tts, c.ears = FakeTTS(), Ears()
    monkeypatch.setattr(live, "_clients", {"tts": c.tts, "asr": c.ears, "verbatim": c.ears})
    return c


def send(api, **kw):
    return api.post("/api/live/send", json=dict(text="नमस्ते दुनिया", lang="hindi", speaker="x") | kw)


def test_every_comparison_case_is_included():
    pages = list(config.ROOT.glob("*comparison.html"))
    if not pages:
        pytest.skip("the comparison page is kept out of the repo")
    html = pages[0].read_text()
    names = re.findall(r'^\["([^"]+)",[WUR],', html, re.M)
    items = [c for c in cases.load(store.connect())[1] if c["id"].startswith("cmp-")]
    assert len(names) == 32
    renamed = {"Exactly 500 and 501 characters": "Exactly 500 characters"}
    names = [re.sub(r"^\w+-only voice$", "Other-model-only voice", re.sub(r"^Calling \w+ over", "Calling it over", n)) for n in names]
    missing = [n for n in names if not any(c["name"].startswith(renamed.get(n, n)) for c in items)]
    assert missing == []


def test_comparison_cases_have_the_right_lengths():
    items = [c for c in cases.load(store.connect())[1] if c["id"].startswith("cmp-")]
    by_id = {c["id"]: c for c in items}
    assert (len(by_id["cmp-limit-500"]["text"]), len(by_id["cmp-limit-501"]["text"]), len(by_id["cmp-indic-count"]["text"])) == (500, 501, 504)
    parts = live.split_script(by_id["cmp-joined-clips"]["text"])
    assert len(parts) >= 3 and all(p.startswith("<sad>") and len(p) <= 500 for p in parts)


def test_dashboard_voices_are_documented(voice_docs):
    assert all(f"`{v}`" in voice_docs for v in [*cases.default_speakers().values(), *cases.voices()])


def test_record_send_pass(api):
    r = api.post("/api/live/transcribe?lang=hindi", content=WAV)
    assert r.status_code == 200 and r.json()["text"] == "नमस्ते दुनिया"
    row = send(api, recording_id=r.json()["recording_id"]).json()
    assert row["outcome"] == "listen" and row["verbatim"] == "नमस्ते दुनिया"
    assert api.get(f"/api/results/{row['id']}/recording").content == WAV
    assert api.get(f"/api/results/{row['id']}/audio").content == WAV
    done = api.post(f"/api/results/{row['id']}/final", json={"passed": True}).json()
    assert (done["outcome"], done["severity"]) == ("pass", None)


def test_fail_is_final_and_exported(api):
    row = send(api).json()
    url = f"/api/results/{row['id']}/final"
    assert "Free test" not in api.get(f"/api/runs/{row['run_id']}/export.md").text
    assert api.post(url, json={"passed": False, "severity": "P0", "note": "wrong amount"}).json()["outcome"] == "fail"
    assert api.post(url, json={"passed": True}).status_code == 409
    assert api.post(f"/api/results/{row['id']}/verdict", json={"verdict": "rejected"}).status_code == 409
    report = api.get(f"/api/runs/{row['run_id']}/export.md").text
    assert "wrong amount" in report and "SIMULATED" not in report


def test_automatic_checks_only_advise(api):
    api.ears.text = "कुछ और"
    row = send(api, text="आपका OTP 482915 है").json()
    assert row["outcome"] == "listen" and row["severity"] is None
    assert "entity_missing" in [f["code"] for f in row["findings"]]


def test_status_cases(api):
    api.tts.reply = lambda p: Synth(400, error="too long")
    case = next(c for c in cases.load(store.connect())[1] if c["id"] == "cmp-limit-501")
    assert send(api, case_id=case["id"], text=case["text"]).json()["outcome"] == "pass"
    assert send(api, case_id="cmp-sound-only", text="[LAUGH]").json()["outcome"] == "listen"
    api.tts.reply = lambda p: Synth(500, error="x")
    assert send(api, case_id="cmp-sound-only", text="[LAUGH]").json()["severity"] == "P0"
    api.tts.reply = lambda p: Synth(200, WAV, 100)
    assert send(api, case_id="cmp-limit-501", text=case["text"]).json()["severity"] == "P1"


def test_split_joins_every_part(api):
    case = next(c for c in cases.load(store.connect())[1] if c.get("split"))
    row = send(api, case_id=case["id"], text=case["text"]).json()
    assert len(api.tts.sent) == len(row["payload"]["requests"]) >= 3
    assert row["duration_s"] == pytest.approx(2 * len(api.tts.sent))


def test_missing_speaker_is_really_omitted(api):
    row = send(api, speaker="").json()
    assert "speaker" not in api.tts.sent[0] and "speaker" not in row["payload"]


def test_guards(api, monkeypatch):
    assert send(api, text="<lust>hi", speaker="nupur_en_kids").status_code == 422
    assert send(api, recording_id="../../../../etc/passwd").status_code == 422
    assert send(api, case_id="cmp-dictionary", text="x").status_code == 422
    assert api.post("/api/live/transcribe?lang=hindi", content=b"junk").status_code == 422
    assert api.post("/api/live/transcribe?lang=hindi", content=to_wav(np.zeros(9000))).status_code == 422
    assert api.post("/api/live/send", json=dict(text="a", lang="hindi"), headers={"origin": "https://evil.example"}).status_code == 403
    assert api.get("/api/runs", headers={"host": "evil.example"}).status_code == 400
    monkeypatch.setattr(config, "TOTAL_BUDGET", 0.0001)
    assert send(api).status_code == 402
    assert api.tts.sent == []


def test_add_case(api):
    new = dict(name="My case", basis="undocumented", text="नमस्ते", docs="d", look="l", lang="hindi", category="custom")
    case = api.post("/api/live/cases", json=new).json()
    assert case["id"] in [c["id"] for c in api.get("/api/live/cases").json()["cases"]]
    assert send(api, case_id=case["id"], text="नमस्ते").json()["prompt"]["name"] == "My case"
    assert api.post("/api/live/cases", json=new | {"look": "  "}).status_code == 422
    assert api.post("/api/live/cases", json=new | {"category": "nope"}).status_code == 422
