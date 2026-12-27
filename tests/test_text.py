import re

import config
from evaluator import text
from runner import suites

OTP = [{"name": "otp", "accept": ["482915"]}]


def found(transcript, entities=OTP):
    return text.mask_entities(text.words(transcript), entities)[1][entities[0]["name"]]


def test_normalisation_keeps_vowel_signs():
    assert text.tokens("ज़रूरी, ₹1,25,000 है।") == ["जरूरी", "125000", "है"]
    assert text.tokens("१२३") == ["123"]


def test_digits_match_however_they_are_split():
    for ok in ("OTP 482915 है", "चार आठ दो नौ एक पाँच", "48 29 15", "4-8-2-9-1-5", "एक 482915"):
        assert found(ok) == 1, ok
    for bad in ("OTP 48291 है", "4829155", "482951", "चार आठ दो नौ पाँच"):
        assert found(bad) == 0, bad


def test_every_reference_scores_clean_and_contains_its_entities():
    for p in suites.load():
        for ref in p["references"]:
            c = text.compare(p["references"], ref, p["entities"])
            assert c["wer"] == 0 and not c["loop"], p["id"]
            for e in p["entities"]:
                assert c["found"][e["name"]] >= e.get("count", 1), (p["id"], e["name"], ref)


def test_suite_voices_are_documented(voice_docs):
    for names in suites.speakers().values():
        assert all(f"`{n}`" in voice_docs for n in names)


def test_suites_fit_limits():
    for p in suites.load():
        rejected = len(p["text"]) > config.CHAR_LIMIT or not suites.strip_tags(p["text"])
        assert (p["expect_status"] == 400) == rejected, p["id"]
    assert {len(p["text"]) for p in suites.load(ids=["long-limit-500-hi", "long-limit-501-hi"])} == {500, 501}


def test_saaras_writes_hai_as_a_six():
    line = "आपका OTP 482915 है। इसे किसी के साथ share ना करें।"
    assert "482915 है" in text.mend(line, "आपका OTP 4829156 है। इसे") and "482915 है" in text.mend(line, "आपका OTP 4829156, इसे")
    assert text.mend(line, "आपका OTP 4829157 है") == "आपका OTP 4829157 है"  # any other digit is still a mistake
    assert text.mend("OTP 482915 भेजा", "OTP 4829156 भेजा") == "OTP 4829156 भेजा"


def test_old_and_new_malayalam_letters_are_the_same_word():
    assert text.tokens("അവന്\u200d") == text.tokens("അവൻ") != text.tokens("അവന്")
