import asyncio
import struct
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

import config
from app.main import app
from lab import arena, engine, net, tests
from runner.clients import to_wav

TONE = lambda s=2, hz=200, vol=0.3: np.sin(2 * np.pi * hz * np.arange(int(22050 * s)) / 22050) * vol


class FakeNet:
    def __init__(self):
        self.delay = lambda body: 0.005
        self.sent, self.live, self.peak, self.reply = [], 0, 0, lambda body: (200, TONE())

    async def fetch(self, payload, transport="stream", kbps=0, outage_at=None, outage_s=0, cut_bytes=None):
        self.sent.append(payload)
        self.live += 1
        self.peak = max(self.peak, self.live)
        await asyncio.sleep(self.delay(payload))
        self.live -= 1
        status, samples = self.reply(payload)
        out = dict(status=status, data=b"", chunks=[], total_ms=100, error=None if status == 200 else "no", warnings=[], request_id="r", retry_after=0.001)
        if status != 200:
            return out
        if payload["output_audio_codec"] in net.RAW:
            data = b"\x00\x80" * 8000
        else:
            data = to_wav(samples)
            if transport == "stream":
                data = data[:4] + b"\xff" * 4 + data[8:40] + b"\xff" * 4 + data[44:]
        data = data[:cut_bytes] if cut_bytes else data
        return out | dict(data=data, chunks=[(50 + i / 100, len(data[i:i + 1024])) for i in range(0, len(data), 1024)])

    async def close(self):
        pass


class FakeEars:
    def __init__(self):
        self.answer = None

    async def transcribe(self, path, code, _):
        return self.answer or "आज मौसम अच्छा है"

    async def close(self):
        pass


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("TTS_CREDITS_PER_10K_CHARS", "10")
    monkeypatch.setenv("ASR_CREDITS_PER_HOUR", "29.4")
    fake, ears = FakeNet(), FakeEars()
    monkeypatch.setattr(engine, "tools", lambda: (fake, ears, ears))
    with TestClient(app) as c:
        c.net, c.ears = fake, ears
        yield c


def go(api, test, text="आज मौसम अच्छा है", **kw):
    params, limits = kw.pop("params", {}), kw.pop("limits", {})
    r = api.post(f"/api/lab/tests/{test}/run", json=dict(text=text, lang="hindi", speaker="x", params=params, limits=limits) | kw)
    assert r.status_code == 200, r.text
    for _ in range(600):
        d = api.get("/api/lab/runs/" + r.json()["id"]).json()
        if d["status"] in ("done", "stopped"):
            return d
        time.sleep(0.02)
    raise AssertionError("run did not finish")


def test_every_test_runs_with_its_starter_input(api):
    ids = api.post("/api/lab/run-all").json()["ids"]
    assert len(ids) == 12
    for _ in range(1500):
        if not api.get("/api/lab").json()["active"]:
            break
        time.sleep(0.02)
    for i in ids:
        d = api.get("/api/lab/runs/" + i).json()
        assert d["status"] == "done", (i, d["note"])
        assert d["summary"]["clips"] and d["verdict"] in ("broke", "held", "judge", "baseline")


def test_repeat_counts_breaks_and_can_stop_early(api):
    assert go(api, "repeat", params=dict(takes=10))["verdict"] == "held"
    api.ears.answer = "कुछ और ही बात"
    d = go(api, "repeat", params=dict(takes=10))
    assert d["verdict"] == "broke" and d["headline"].startswith("10 of 10")
    d = go(api, "repeat", params=dict(takes=50, at_once=1, until_break=True))
    assert d["status"] == "done" and len(d["summary"]["clips"]) < 5


def test_load_really_overlaps_and_reports_the_step(api):
    def reply(body):
        return (429, None) if api.net.live >= 4 else (200, TONE())
    api.net.reply = reply
    d = go(api, "load", params=dict(steps="1,2,8,20", rounds=2))
    assert "First broke at 8 at once" in d["headline"] and "429" in d["headline"]
    assert api.net.peak == 8  # stopped before 20, and nothing was retried
    assert all(c["attempts"] == 1 for c in d["summary"]["clips"])


def test_retries_are_part_of_the_wait(api):
    n = iter([429] + [200] * 50)
    api.net.reply = lambda body: (next(n), TONE())
    d = go(api, "repeat", params=dict(takes=1))
    assert d["summary"]["clips"][0]["attempts"] == 2 and d["verdict"] == "held"


def test_access_errors_stop_the_run(api):
    api.net.reply = lambda body: (403, None)
    d = go(api, "repeat", params=dict(takes=40, at_once=1))
    assert d["status"] == "stopped" and "403" in d["note"] and len(d["summary"]["clips"]) < 5


def test_cut_streams_that_look_complete(api):
    d = go(api, "cut", params=dict(takes=1, cuts="50"))
    cut = [c for c in d["summary"]["clips"] if c["cut_pct"]]
    assert cut[0]["looks_complete"] and cut[0]["retry_ok"] and cut[0]["duration_s"] < 1.2
    assert d["verdict"] == "broke"


def test_injection_and_emotion(api):
    api.net.reply = lambda body: (200, TONE(3, 330) if "<" in body["text"] else TONE())
    d = go(api, "inject", text="नमस्ते {name}", params=dict(names="राज\n<angry>राज", takes=2))
    assert "1 of 1 hostile names got through" in d["headline"]
    assert api.post("/api/lab/tests/inject/run", json=dict(text="no slot", lang="hindi", speaker="x")).status_code == 422
    d = go(api, "emotion", params=dict(emotions="happy,sad", takes=1))
    assert d["verdict"] == "judge"
    for c in d["summary"]["clips"]:
        assert api.post(f"/api/lab/clips/{c['id']}/guess", json=dict(guess="happy")).json()["answer"] == c["group"]
    assert api.post(f"/api/lab/clips/{c['id']}/guess", json=dict(guess="sad")).status_code == 409
    assert api.get("/api/lab/runs/" + d["id"]).json()["verdict"] == "broke"


def test_drift_compares_with_the_first_run(api):
    assert go(api, "drift")["verdict"] == "baseline"
    assert go(api, "drift")["verdict"] == "held"
    api.net.reply = lambda body: (200, TONE(3))
    assert go(api, "drift")["verdict"] == "broke"


def test_long_script_is_joined(api):
    d = go(api, "long", text="आज मौसम अच्छा है। " * 60, params=dict(size=200))
    assert all(len(c["text"]) <= 200 for c in d["summary"]["clips"]) and len(d["summary"]["clips"]) >= 5
    assert d["joined"] == ["1"] and api.get(f"/api/lab/runs/{d['id']}/joined/1").status_code == 200


def test_settings_refusal(api):
    api.net.reply = lambda b: (400, None) if b.get("pace", 1) > 2 else (200, TONE(2 / b.get("pace", 1)))
    assert go(api, "settings", params=dict(grid="pace=2.0\npace=3 !", takes=1))["verdict"] == "held"
    assert go(api, "settings", params=dict(grid="pace=1.5 !", takes=1))["verdict"] == "broke"


def test_settings_can_be_read_before_the_default_clip_is_done():
    test = tests.BY_ID["settings"]
    clip = dict(group="pace=1.5", broken=[], speech_s=1.0, status=200, clipped=0, wer=0)
    params, limits = tests.settings(test, {}, "params"), tests.settings(test, {}, "limits")
    assert tests.summarise("settings", limits, params, [clip])["headline"]


def test_splitting_keeps_every_word():
    text = "एक दो, तीन चार। " * 30 + "शब्द " * 200
    parts = tests.split_long(text, 100)
    assert max(map(len, parts)) <= 100 and " ".join(parts).split() == text.split()


def test_tags_added_to_a_line():
    line = tests.add_tags("एक दो तीन चार पाँच छह", 3)
    assert line.startswith("<happy>एक") and len(tests.suites.TAG.findall(line)) == 3
    assert tests.suites.strip_tags(line) == "एक दो तीन चार पाँच छह"


def test_playback_simulation():
    smooth = net.playback([(i * 10, 1000) for i in range(100)], 10, 0, 0.2)
    assert smooth["silence_s"] == 0
    # 1 s of audio, then nothing for 3 s: about 2 s of silence reach the listener.
    gap = net.playback([(0, 1000), (3000, 1000), (3001, 1000)], 3, 0, 0.2)
    assert gap["silence_s"] == pytest.approx(2, abs=0.01) and len(gap["stalls"]) == 1
    slow = net.playback([(i * 200, 1000) for i in range(100)], 10, 0, 0.2)
    assert slow["silence_s"] == pytest.approx(10, abs=0.6)


def test_pitch_and_volume():
    low, high = net.sound(TONE(hz=120), 22050), net.sound(TONE(hz=240, vol=0.6), 22050)
    assert low["pitch_hz"] == pytest.approx(120, rel=0.03) and high["pitch_hz"] == pytest.approx(240, rel=0.03)
    assert high["loud_db"] - low["loud_db"] == pytest.approx(6, abs=0.2)


def test_real_client_throttles_and_cuts(monkeypatch):
    async def main():
        async def handle(reader, writer):
            await reader.readuntil(b"\r\n\r\n")
            writer.write(b"HTTP/1.1 200 OK\r\ncontent-type: audio/wav\r\ncontent-length: 20000\r\n\r\n" + b"x" * 20000)
            try:
                await writer.drain()
            except ConnectionError:
                pass
            writer.close()
        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        monkeypatch.setattr(config, "BASE_URL", f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}")
        monkeypatch.setattr(config, "api_key", lambda: "k")
        n = net.Net()
        fast, slow, cut, dark = [await n.fetch({}, **kw) for kw in ({}, dict(kbps=400), dict(cut_bytes=5000), dict(outage_s=0.3, outage_at=0))]
        await n.close()
        server.close()
        return fast, slow, cut, dark
    fast, slow, cut, dark = asyncio.run(main())
    assert fast["total_ms"] < 200 and 380 < slow["total_ms"] < 700 and dark["total_ms"] > 290
    assert len(fast["data"]) == len(slow["data"]) == 20000 and cut["cut"] and len(cut["data"]) < 20000


def test_inputs_and_pages(api):
    new = dict(name="Mine", lang="tamil", speaker="v", text="வணக்கம்")
    x = api.post("/api/lab/tests/repeat/inputs", json=new).json()
    assert x in api.get("/api/lab/tests/repeat").json()["inputs"]
    api.delete("/api/lab/inputs/" + x["id"])
    assert x not in api.get("/api/lab/tests/repeat").json()["inputs"]
    for page in ("/lab", "/lab/tail", "/arena", "/static/app.css", "/", "/goal", "/tests", "/chupke", "/chupke/free", "/voice-tests"):
        assert api.get(page).status_code == 200
    assert api.post("/api/lab/tests/nope/run", json=new).status_code == 404


def test_arena_is_blind_until_the_vote(api, monkeypatch):
    monkeypatch.setattr(config, "OLD_MODEL", "tts:old")
    monkeypatch.setitem(config.OTHER_TTS_RATES, "tts:old", 30.0)
    r = api.post("/api/arena/rounds", json=dict(lang="hindi", opponent="tts:old", text="<happy>नमस्ते"))
    assert r.status_code == 200 and "tts:" not in r.text and r.json()["text"] == "नमस्ते"
    assert {b["speaker"] for b in api.net.sent} == {"simran_hi_assistant", "priya"}
    url = f"/api/arena/rounds/{r.json()['id']}"
    assert api.get(url + "/left").status_code == 200
    v = api.post(url + "/vote", json=dict(choice="left", reasons=["Robotic", "made up"])).json()
    assert {v["left"], v["right"]} == {config.MODEL, "tts:old"} and v["board"]["rounds"] == 1
    assert api.post(url + "/vote", json=dict(choice="left")).status_code == 409


def test_arena_has_lines_in_every_language(api):
    from app.lab import inputs
    for lang in tests.suites.CODES:
        assert all(len(t) <= 500 for t in arena.pool(lang, inputs, engine.connect()))


def test_amounts_in_words_are_right_but_wrong_digits_are_not(api):
    line = "आपके खाते से ₹1,25,000 कट गए हैं"
    facts = tests.transcript_facts(line, "आपके खाते से एक लाख पच्चीस हज़ार रुपये कट गए हैं", line)
    assert facts["wer"] == 0 and not facts["wrong_numbers"]
    api.ears.answer = "आपका OTP 4829157 है"
    d = go(api, "repeat", text="आपका OTP 482915 है", params=dict(takes=2))
    assert d["verdict"] == "broke" and "heard 4829157 for 482915" in d["summary"]["clips"][0]["broken"][0]


def test_plain_name_is_the_baseline_even_if_it_finishes_last(api):
    api.net.delay = lambda body: 0.005 if "<" in body["text"] else 0.15
    d = go(api, "inject", text="नमस्ते {name}", params=dict(names="राज\n<angry>राज", takes=2, at_once=4))
    assert d["summary"]["rows"][0]["name"] == "राज"


def test_phone_counts_spaced_digits(api):
    api.ears.answer = "आपका OTP 482915 है"
    d = go(api, "phone", text="आपका OTP 4 8 2 9 1 5 है", params=dict(takes=1))
    assert d["verdict"] == "held" and all(c["numbers"] == 1 for c in d["summary"]["clips"])
    api.ears.answer = "आपका OTP 48215 है"
    assert go(api, "phone", text="आपका OTP 4 8 2 9 1 5 है", params=dict(takes=1))["verdict"] == "broke"
    assert go(api, "phone", text="कोई नंबर नहीं", params=dict(takes=1))["verdict"] == "empty"


def test_only_back_to_back_repeats_are_loops():
    story = "गाय आई। फिर गाय गई। गाय ने खाया। गाय सो गई।"
    assert tests.transcript_facts(story.replace("गाय", "गऊ"), story, "")["loop"] is None
    assert tests.transcript_facts("मैं घर गया", "मैं घर गया घर गया घर गया घर गया", "")["loop"] in ("घर गया", "गया घर")


def test_an_extra_spoken_digit_is_a_misread():
    line = "आपका OTP 482915 है"
    assert tests.misread(line, "आपका ओ टी पी चार आठ दो नौ एक पाँच छह है")
    assert not tests.misread(line, "आपका ओ टी पी चार आठ दो नौ एक पाँच है")
    assert not tests.misread("₹1,25,000 कट गए", "एक लाख पच्चीस हज़ार रुपये कट गए")
