"""Read a page: clean text goes to the voice, and every failure is a sentence."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from app import main, read
from book import page


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(read, "live", lambda: True)
    with TestClient(main.app) as c:
        yield c


class Fake(page.Desk):
    """Sarvam's answers without Sarvam."""

    def __init__(self, said=None):
        self.said, self.asked = said, []

    async def call(self, con, kind, path, credits, units, **kw):
        self.asked.append(kind)
        if kind == "lid":
            return dict(language_code="hi-IN" if "में" in kw["json"]["input"] else "ur-IN")
        words = kw["json"]["input"].split(", ")
        return dict(transliterated_text=", ".join(self.said or [{"Workshop": "वर्कशॉप", "vehicle handover": "व्हीकल हैंडओवर", page.EXTRA: "क्रेडिट कार्ड"}[w] for w in words]))


def test_only_words_are_left():
    assert page.tidy("## नमस्ते&nbsp;**मीरा** <b>आओ</b>\u200b 😀") == "नमस्ते मीरा आओ"
    assert page.tidy("[यहाँ](http://x.in) ![photo](a.png)") == "यहाँ" and page.tidy("<table><tr><td>एक</td><td>दो</td></tr></table>") == "एक, दो"
    assert page.tidy("5 < 7") == "5 7" and page.tidy(" <br> ") == ""


def test_blocks_come_in_reading_order_without_page_numbers():
    b = lambda n, t, tag="paragraph": dict(reading_order=n, text=t, layout_tag=tag)
    assert page.blocks(dict(documents=[dict(pages=[dict(blocks=[b(2, "दो"), b(1, "एक"), b(3, "17", "page-number")])])])) == "एक\nदो" and page.blocks({}) == ""


def test_english_words_are_rewritten_and_short_forms_are_not():
    go = lambda text, lang="hindi", said=None: asyncio.run(Fake(said).native(text, lang))
    assert go("Workshop में vehicle handover, GST ₹450") == "वर्कशॉप में व्हीकल हैंडओवर, GST ₹450"
    assert go("Workshop is open", "english") == "Workshop is open"
    assert go("Workshop में vehicle handover", said=["एक ही"]) == "Workshop में vehicle handover"  # two words went in with the extra one, and one came back


def test_the_plan(api, monkeypatch):
    monkeypatch.setattr(read, "desk", Fake())
    d = api.post("/api/read/plan", json=dict(text="**Workshop** में आओ।")).json()
    assert d == dict(lang="hindi", parts=[dict(want="Workshop में आओ।", send="वर्कशॉप में आओ।")])
    assert api.post("/api/read/plan", json=dict(text="Workshop में आओ।", fix=False)).json()["parts"][0]["send"] == "Workshop में आओ।"
    assert all(len(p["send"]) <= 500 for p in api.post("/api/read/plan", json=dict(text="घर में चलो। " * 200)).json()["parts"])
    r = api.post("/api/read/plan", json=dict(text="یہ"))
    assert r.status_code == 422 and "voice for this language" in r.json()["detail"]
    assert api.post("/api/read/plan", json=dict(text="**")).status_code == 422


def test_strange_files_are_refused(api, monkeypatch):
    monkeypatch.setattr(read, "desk", Fake())
    assert api.post("/api/read/scan", content=b"hello").status_code == 422 and api.post("/api/read/scan", content=b"%PDF" + b"0" * read.BIG).status_code == 413


def test_without_a_key_it_says_so(monkeypatch):
    monkeypatch.setattr(read, "live", lambda: False)
    with TestClient(main.app) as c:
        assert c.post("/api/read/plan", json=dict(text="घर")).status_code == 409
