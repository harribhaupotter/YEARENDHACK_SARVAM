"""Script-aware normalisation, WER/CER, entity checks and loop detection."""
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path

import yaml

DIGITS = {}
for n, words in enumerate([
    "शून्य ज़ीरो zero", "एक वन one", "दो दोन टू two", "तीन थ्री three", "चार फोर four",
    "पाँच पांच पाच फाइव five", "छह छः छे सहा सिक्स six", "सात सेवन seven", "आठ एट eight", "नौ नऊ नाइन nine",
]):
    for word in words.split():
        DIGITS[word] = str(n)


# Older Malayalam text writes a final consonant as letter + virama + joiner. It is the same letter as the newer single character.
CHILLU = {"ന്\u200d": "ൻ", "ര്\u200d": "ർ", "ല്\u200d": "ൽ", "ള്\u200d": "ൾ", "ണ്\u200d": "ൺ", "ക്\u200d": "ൿ"}


def tokens(text):
    """Lowercase words. Keeps Indic vowel signs, which \\w would strip. A missing nukta is not counted here: ज़ or ज is for a listener to judge."""
    for old, new in CHILLU.items():
        text = text.replace(old, new)
    text = re.sub("[\ufe00-\ufe0f]", "", text)  # says how an emoji is drawn, and is not a word
    text = unicodedata.normalize("NFD", text).replace("\u093c", "")  # nukta: ज़ = ज
    text = unicodedata.normalize("NFC", text).replace("ँ", "ं").lower()
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    out = []
    for ch in text:
        kind = unicodedata.category(ch)
        if kind == "Nd":
            out.append(str(unicodedata.digit(ch)))
        elif kind[0] in "LMN":
            out.append(ch)
        elif kind != "Cf":  # drop joiners without splitting the word
            out.append(" ")
    return "".join(out).split()


for line in (  # zero to nine in the other languages, for codes read out digit by digit
        "শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয়", "શૂન્ય એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ", "ਸਿਫ਼ਰ ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ", "ਜ਼ੀਰੋ ਇਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌ",
        "ଶୂନ ଏକ ଦୁଇ ତିନି ଚାରି ପାଞ୍ଚ ଛଅ ସାତ ଆଠ ନଅ", "ଶୂନ୍ୟ ଏକ ଦୁଇ ତିନି ଚାରି ପାଞ୍ଚ ଛଅ ସାତ ଆଠ ନଅ", "பூஜ்யம் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது",
        "பூஜ்ஜியம் ஒண்ணு ரெண்டு மூணு நாலு அஞ்சு ஆறு ஏழு எட்டு ஒம்பது", "సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది", "ಸೊನ್ನೆ ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು",
        "പൂജ്യം ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത്", "പൂജ്യം ഒന്നു രണ്ടു മൂന്നു നാലു അഞ്ചു ആറു ഏഴു എട്ടു ഒൻപത്"):
    DIGITS |= {word: str(n) for n, word in enumerate(line.split())}
NORMAL_DIGITS = {tokens(k)[0]: v for k, v in DIGITS.items()}


@cache
def _aliases():
    data = yaml.safe_load((Path(__file__).parent / "aliases.yaml").read_text())
    return {tokens(v)[0]: tokens(k)[0] for k, variants in data.items() for v in variants}


def words(text):
    return [_aliases().get(t, t) for t in tokens(text)]


def _find(toks, form):
    """First (start, end) where form occurs. Digit strings may be split or spoken digit by digit."""
    want = words(form)
    if len(want) == 1 and want[0].isdigit():
        nums = [NORMAL_DIGITS.get(t, t) for t in toks]
        for i in range(len(nums)):
            joined = ""
            for j in range(i, len(nums)):
                if not nums[j].isdigit():
                    break
                joined += nums[j]
                if joined == want[0]:
                    if j + 1 < len(nums) and nums[j + 1].isdigit() and len(nums[j + 1]) == 1 and len(nums[j]) == 1:
                        break  # "4 7 1 5 6" is not 4715: one more digit was said
                    return i, j + 1
                if not want[0].startswith(joined):
                    break
        return None
    for i in range(len(toks) - len(want) + 1):
        if toks[i:i + len(want)] == want:
            return i, i + len(want)
    return None


def mend(script, heard):
    """Saaras can write the है after a number as one more digit, छह (6): "OTP 482915 है" comes back as "4829156".
    Six such clips were checked by ear on 26 December 2026 and the voice was right, so that 6 is taken off again."""
    said = "".join(NORMAL_DIGITS.get(t, t) if t in NORMAL_DIGITS or t.isdigit() else " " for t in tokens(heard)).split()
    for n in re.findall(r"(\d(?: ?\d){3,}) है", " ".join(tokens(script))):
        n = n.replace(" ", "")
        if n + "6" in said:
            heard = re.sub(r"\s*".join(n) + r"\s*(?:6|छह|छः|छे)(?!\d)(\s*है)?", n + " है", heard)
    return heard


def mask_entities(toks, entities):
    """Replace each accepted spelling with one placeholder, and count what was found."""
    toks, found = list(toks), {}
    for n, e in enumerate(entities):
        found[e["name"]] = 0
        for form in sorted(e["accept"], key=lambda f: -len(tokens(f))):
            while hit := _find(toks, form):
                toks[hit[0]:hit[1]] = [f"\ue000{n}"]  # private-use marker, never in real text
                found[e["name"]] += 1
    return toks, found


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def loops(ref, hyp):
    """Phrase repeated at least 3 more times than the script asks for."""
    for n in (4, 3, 2, 1):
        grams = lambda t: Counter(tuple(t[i:i + n]) for i in range(len(t) - n + 1))
        want = grams(ref)
        for gram, count in grams(hyp).most_common(5):
            if count >= want[gram] + 3:
                return " ".join(gram)
    return None


def compare(references, transcript, entities):
    """Score against the closest reference, with entities masked on both sides."""
    raw = words(transcript)
    hyp, found = mask_entities(raw, entities)
    best = None
    for reference in references:
        ref_raw = words(reference)
        ref, _ = mask_entities(ref_raw, entities)
        wer = distance(ref, hyp) / max(1, len(ref))
        if best is None or wer < best["wer"]:
            best = dict(wer=wer, ref=ref, ref_raw=ref_raw)
    ref = best["ref"]
    a, b = "".join(ref), "".join(hyp)
    ops = SequenceMatcher(None, best["ref_raw"], raw, autojunk=False).get_opcodes()
    tail = SequenceMatcher(None, ref, hyp, autojunk=False).get_opcodes()
    missing_tail = tail[-1][2] - tail[-1][1] if tail and tail[-1][0] == "delete" else 0
    return dict(
        wer=best["wer"], cer=distance(a, b) / max(1, len(a)), found=found, missing_tail=missing_tail,
        loop=loops(ref, hyp),
        diff=[dict(op=op, ref=" ".join(best["ref_raw"][i:j]), hyp=" ".join(raw[k:l])) for op, i, j, k, l in ops],
    )
