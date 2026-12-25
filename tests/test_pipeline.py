import asyncio

import pytest
from fastapi.testclient import TestClient

import config
from app.main import app
from db import store
from evaluator import asr, evaluate
from runner import engine, suites
from runner.budget import Budget, BudgetExceeded
from runner.clients import MockTTS, Synth


def run(client=None, ids=None, cap=1000, mode="mock", **kw):
    prompts = suites.load(ids=ids)
    client = client or MockTTS(prompts, fault_rate=0, speed=0)
    run_id, _ = asyncio.run(engine.execute(client, asr.get("mock"), engine.make_jobs(prompts, **kw), mode, cap, log=lambda *_: None))
    return run_id, store.results(store.connect(), run_id)


def test_clean_audio_raises_no_failures():
    _, rows = run(transport="stream")
    assert [(r["prompt_id"], r["findings"]) for r in rows if r["outcome"] == "fail"] == []
    assert {r["outcome"] for r in rows if r["prompt"].get("listen")} == {"listen"}


@pytest.mark.parametrize("fault,code,level", [
    ("drop_entity", "entity_missing", "P0"), ("http_500", "http_status", "P0"), ("truncate", "truncated", None),
    ("babble", "babble", None), ("speak_tag", "markup_spoken", "P1"), ("silence", "silence", "P2"), ("clip", "clipping", "P2")])
def test_each_fault_is_caught(fault, code, level):
    pid = "llm-bold-hi" if fault == "speak_tag" else "fin-currency-hi"
    _, [r] = run(MockTTS(suites.load(), force=fault, speed=0), [pid])
    assert code in [f["code"] for f in r["findings"]]
    assert level in (None, r["severity"])


class Fixed:
    def __init__(self, *results):
        self.results, self.sent = list(results), 0

    async def synthesize(self, *_):
        self.sent += 1
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


def test_cap_refuses_before_sending():
    client = Fixed(Synth(200))
    with pytest.raises(BudgetExceeded):
        run(client, cap=0.01)
    assert client.sent == 0


def test_retries_are_charged_and_cannot_break_the_cap():
    client = Fixed(Synth(429, retry_after=0))
    jobs = engine.make_jobs(suites.load(ids=["fin-otp-enhi"]))
    need = engine.estimate(jobs, Budget(store.connect(), "x", "mock", 1))
    run_id, rows = run(client, ["fin-otp-enhi"], cap=need)
    con = store.connect()
    assert client.sent == 1 and rows == []
    assert con.execute("SELECT status FROM runs").fetchone()[0] == "stopped"
    assert con.execute("SELECT SUM(credits) FROM credit_ledger").fetchone()[0] <= need


def test_busy_server_is_not_reported_as_a_bug():
    client = Fixed(Synth(429, retry_after=0))
    _, [r] = run(client, ["fin-otp-enhi"])
    assert (r["outcome"], r["attempts"], client.sent) == ("unscored", 3, 3)


def test_live_needs_rates_and_respects_lifetime_budget(monkeypatch):
    con = store.connect()
    with pytest.raises(SystemExit):
        Budget(con, "a", "live", 100)
    monkeypatch.setenv("TTS_CREDITS_PER_10K_CHARS", "10")
    monkeypatch.setenv("ASR_CREDITS_PER_HOUR", "10")
    monkeypatch.setattr(config, "TOTAL_BUDGET", 5)
    Budget(con, "a", "live", 100).reserve("tts", 4000)
    with pytest.raises(BudgetExceeded):
        Budget(con, "b", "live", 100).reserve("tts", 2000)


def test_ids_are_deterministic_and_failed_asr_is_not_a_pass():
    ids = lambda: [j["clip_id"] for j in engine.make_jobs(suites.load(), takes=2)]
    assert ids() == ids() and len(set(ids())) == len(ids())

    class Broken:
        name, paid = "broken", False
        async def transcribe(self, *_):
            raise RuntimeError("down")
    run_id, _ = run(ids=["mix-order-native"])
    asyncio.run(evaluate.evaluate_run(store.connect(), run_id, Broken()))
    [r] = store.results(store.connect(), run_id)
    assert r["outcome"] == "unscored"


def test_api_audio_verdict_and_export():
    run_id, [r] = run(MockTTS(suites.load(), force="drop_entity", speed=0), ["fin-currency-hi"])
    api, url = TestClient(app), f"/api/runs/{run_id}/export.md"
    assert api.get(f"/api/runs/{run_id}").json()["results"][0]["severity"] == "P0"
    assert api.get(f"/api/results/{r['id']}/audio").content[:4] == b"RIFF"
    report = api.get(url).text
    assert "SIMULATED DATA" in report and "₹1,25,000" in report and r["clip_id"] in report
    assert api.post(f"/api/results/{r['id']}/verdict", json={"verdict": "rejected"}).status_code == 200
    assert "fin-currency-hi" not in api.get(url).text
    assert api.get("/api/runs/nope").status_code == 404
