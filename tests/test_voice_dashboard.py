"""The dashboard: every number comes from saved clips, every clip can be played, and nothing private is shown."""
import json

import pytest
from fastapi.testclient import TestClient

import config
from app import main
from chupke import dashboard, play
from lab import engine as lab


@pytest.fixture
def api():
    with TestClient(main.app) as c:
        yield c


def test_the_dashboard_opens_without_any_saved_clips(api):
    assert api.get("/dashboard").status_code == 200
    d = api.get("/api/dashboard").json()
    assert d["tests"] == [] and d["clips"] == 0 and len(d["langs"]) == 11
    assert config.MODEL not in json.dumps(d) and "request_id" not in json.dumps(d)


def test_every_clip_it_shows_can_be_played(api):
    for cid in dashboard.used(dashboard.build()):
        assert api.get(f"/api/dashboard/clip/{cid}").status_code == 200, cid


@pytest.mark.parametrize("cid", ["nope", "lab-nope", "hard-nope", "..%2F..%2F.env"])
def test_an_unknown_clip_is_not_found(api, cid):
    assert api.get(f"/api/dashboard/clip/{cid}").status_code == 404


def test_the_start_page_and_the_replies_exist_in_every_language():
    want = play.HOWTO["english"].keys()
    for lang, x in play.shown().items():
        assert play.HOWTO[lang].keys() == want and all(x["ui"][k] for k in want), lang


def test_a_saved_stress_test_is_shown_with_its_clip(api):
    (config.DATA / "x.wav").write_bytes(b"RIFF")
    con = lab.connect()
    with con:
        con.execute("INSERT INTO lab_runs (id, test, created_at, model, status, body_json, verdict, headline) VALUES ('r', 'load', '2026-12-27T10:00:00', ?, 'done', ?, 'broke', 'It said no.')", [config.MODEL, json.dumps(dict(text="Hello", lang="english"))])
        for status in (200, 429):
            con.execute("INSERT INTO lab_clips (run_id, clip_json) VALUES ('r', ?)", [json.dumps(dict(group="2 at once", status=status, text="Hello", audio="x.wav" if status == 200 else None, first_ms=100, total_ms=900, broken=[], heard="Hello", request_id="private"))])
    con.close()
    d = dashboard.build()
    assert [t["verdict"] for t in d["tests"]] == ["broke"] and d["speed"]["load"] == [dict(at=2, ok=1, refused=1)] and "private" not in json.dumps(d)
    assert [api.get(f"/api/dashboard/clip/{cid}").status_code for cid in dashboard.used(d)] == [200]
