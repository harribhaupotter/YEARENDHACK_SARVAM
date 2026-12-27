"""The page of what breaks: only settled clips are counted, and only fresh takes prove anything."""
import pytest
from fastapi.testclient import TestClient

from app import main
from db import store
from probe import report, run


@pytest.fixture
def api():
    with TestClient(main.app) as c:
        yield c


def put(cid, stage="screen", prompt="names/hindi/1", flags="[]", facts='{"problems": []}', **kw):
    con = run.db()
    store.insert(con, "probe_clips", dict(id=cid, stage=stage, prompt=prompt, cat="names", lang="hindi", voice="v", model="m", script="नमस्ते", want="नमस्ते", status=200, transcript="नमस्ते", request_id="req-" + cid,
                 facts_json=facts, flags_json=flags, duration_s=1, warnings_json="[]") | kw)
    con.close()


BAD = '[{"kind": "words", "note": "missing: x"}]'


def test_an_empty_page_works(api):
    d = api.get("/api/breaks").json()
    assert d["clips"] == 0 and d["table"] == [] and d["chapters"] is None and api.get("/breaks").status_code == 200


def test_clips_without_a_verdict_are_not_called_fine():
    put("a")
    put("b", flags=BAD, facts='{"problems": [1]}')
    put("c", facts='{"problems": null}')  # the readers could not agree
    put("d", flags=None)                  # not marked yet
    d = report.build()
    assert (d["clips"], d["unread"]) == (4, 2) and (d["table"][0]["all"]["k"], d["table"][0]["all"]["n"]) == (1, 2)


def test_only_fresh_takes_decide(api):
    for i in range(4):
        put(f"s{i}", flags=BAD)
        put(f"t{i}", flags=BAD, prompt="names/hindi/2")
    for i in range(30):
        put(f"x{i}", "confirm", flags=BAD if i < 12 else "[]")
        put(f"y{i}", "confirm", prompt="names/hindi/2")
    got = {r["id"]: r for r in report.build()["repeats"]}
    assert (got["names/hindi/1"]["rate"]["k"], got["names/hindi/1"]["rate"]["n"], got["names/hindi/1"]["breaks"]) == (12, 30, True)
    assert not got["names/hindi/2"]["breaks"]
    md = api.get("/api/breaks/report.md").text
    assert "names/hindi/1: 12 of 30" in md and "names/hindi/2" not in md and "req-x0" in md


def test_a_person_can_judge_a_clip(api):
    put("a", "confirm", flags=BAD)
    assert api.post("/api/breaks/ear", json=dict(clip="a", ear="wrong")).status_code == 200
    assert report.build()["repeats"][0]["ear"] == dict(wrong=1)
    assert api.post("/api/breaks/ear", json=dict(clip="zz", ear="wrong")).status_code == 404 and api.post("/api/breaks/ear", json=dict(clip="a", ear="bad")).status_code == 422
