import asyncio
import base64
import json

import httpx
import numpy as np
import pytest

import config
from db import store
from evaluator import asr
from runner import engine, suites
from runner.budget import Budget
from runner.clients import SarvamTTS, to_wav

KEY = "secret-test-key"
WAV = to_wav(np.sin(np.arange(22050) / 9) * 0.3)
BODY = dict(text="नमस्ते", language_code="hi-IN", model="tts:test", speaker="x")


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", KEY)


def call(handler, transport="rest"):
    return asyncio.run(SarvamTTS(httpx.MockTransport(handler)).synthesize(BODY, transport, 1))


def test_rest_and_stream():
    def handler(req):
        assert req.headers["api-subscription-key"] == KEY
        sent = json.loads(req.content)
        if req.url.path.endswith("/stream"):
            assert sent == BODY | {"output_audio_codec": "wav"}
            return httpx.Response(200, content=WAV, headers={"x-tts-warnings": '["w"]', "x-request-id": "r2"})
        assert sent == BODY
        return httpx.Response(200, json=dict(request_id="r1", audios=[base64.b64encode(WAV).decode()], warnings=None))
    rest, stream = call(handler), call(handler, "stream")
    assert (rest.audio, rest.request_id, rest.warnings) == (WAV, "r1", [])
    assert (stream.audio, stream.request_id, stream.warnings) == (WAV, "r2", ["w"]) and stream.chunk_ms


def test_errors_never_leak_the_key():
    res = call(lambda r: httpx.Response(429, text=f"slow down {KEY}", headers={"retry-after": "7"}))
    assert (res.status, res.retry_after) == (429, 7) and KEY not in res.error

    def broken(req):
        raise httpx.ConnectError(f"no route {KEY}")
    assert call(broken).status == 0 and KEY not in call(broken).error


def test_access_errors_stop_the_run():
    sent = []
    client = SarvamTTS(httpx.MockTransport(lambda r: sent.append(1) or httpx.Response(402, text="no credits")))
    asyncio.run(engine.execute(client, asr.get("mock"), engine.make_jobs(suites.load()), "mock", 100, 1, log=lambda *_: None))
    assert len(sent) == 1
    con = store.connect()
    assert con.execute("SELECT status FROM runs").fetchone()[0] == "stopped"
    assert con.execute("SELECT outcome FROM results").fetchone()[0] == "unscored"


def test_long_audio_is_split_in_a_pause_and_loses_nothing():
    rate = 8000
    x = np.random.default_rng(0).normal(0, 0.1, 70 * rate)
    x[25 * rate:26 * rate] = 0
    parts = asr.split(x, rate)
    assert all(len(p) <= 28 * rate for p in parts) and np.array_equal(np.concatenate(parts), x)
    assert 25 * rate <= len(parts[0]) <= 26 * rate


def test_saaras_request(tmp_path):
    path = tmp_path / "a.wav"
    path.write_bytes(WAV)

    def handler(req):
        body = req.content
        assert req.url.path == "/speech-to-text" and b"saaras:v4" in body and b"codemix" in body and b"keyterms" not in body
        return httpx.Response(200, json=dict(transcript="नमस्ते"))
    ears = asr.SaarasASR(transport=httpx.MockTransport(handler))
    assert asyncio.run(ears.transcribe(path, "hi-IN", None)) == "नमस्ते"


def test_control_model_is_charged_at_its_own_rate(monkeypatch):
    monkeypatch.setenv("TTS_CREDITS_PER_10K_CHARS", "10")
    monkeypatch.setenv("ASR_CREDITS_PER_HOUR", "29.4")
    con = store.connect()
    assert Budget(con, "a", "live", 9).tts_cost(1000) == 1
    monkeypatch.setitem(config.OTHER_TTS_RATES, "tts:control", 20.0)
    assert Budget(con, "a", "live", 9, "tts:control").tts_cost(1000) == 2
