"""Transcribe, measure and triage every clip in a run."""
import statistics

import config
from db import store
from evaluator import audio, text
from runner.suites import TAG

WER_LIMIT = 0.25
SILENCE_S = 1.0
CLIP_LIMIT = 0.001
CPS_RANGE = (5, 28)       # characters per second, used until a run has enough clips
MEDIAN_RANGE = (0.55, 1.8)
MAX_GAP_MS = 500
TAG_WORDS = {
    "happy": ["हैप्पी"], "sad": ["सैड"], "angry": ["एंग्री"], "fear": ["फियर"], "confused": ["कन्फ्यूज्ड"],
    "lust": ["लस्ट"], "whisper": ["व्हिस्पर", "विस्पर"], "shout": ["शाउट"],
    "laugh": ["लाफ"], "cry": ["क्राई"], "sigh": ["साई"], "cough": ["कफ"],
}


def transcript_problems(prompt, cmp, transcript):
    out = []
    for e in prompt["entities"]:
        need, got = e.get("count", 1), cmp["found"][e["name"]]
        if got < need:
            out.append(("P0", "entity_missing", f"{e['name']}: heard {got} of {need}, expected {e['accept'][0]}"))
    said = set(text.words(transcript))
    script = {w for r in prompt["references"] for w in text.words(r)}
    used = [t.strip("</>[]").lower() for t in TAG.findall(prompt["text"])]
    banned = [w for t in used for w in [t, *TAG_WORDS[t]]] + prompt["forbidden"]
    spoken = sorted({b for b in banned for w in text.words(b) if w in said and w not in script})
    if spoken:
        out.append(("P1", "markup_spoken", "Read aloud: " + ", ".join(spoken)))
    if cmp["loop"]:
        out.append(("P1", "babble", f"Repeats: {cmp['loop']}"))
    if cmp["missing_tail"] >= 2:
        out.append(("P1", "truncated", f"Last {cmp['missing_tail']} words not heard"))
    if cmp["wer"] > WER_LIMIT and any(prompt["references"]):
        out.append(("P1", "high_wer", f"WER {cmp['wer']:.0%}"))
    return out


def audio_problems(row, info, cps, median):
    out = []
    if info["silent"]:
        return [("P0", "silent", "Clip has no audible speech")]
    low, high = (median * MEDIAN_RANGE[0], median * MEDIAN_RANGE[1]) if median else CPS_RANGE
    if cps is None:
        pass
    elif cps < low:
        out.append(("P1", "too_long", f"{cps:.1f} characters/s, normal range from {low:.1f}: possible babbling"))
    elif cps > high:
        out.append(("P1", "too_short", f"{cps:.1f} characters/s, normal range to {high:.1f}: possible truncation"))
    for key, label in (("lead_s", "leading"), ("trail_s", "trailing")):
        if info[key] > SILENCE_S:
            out.append(("P2", "silence", f"{info[key]:.1f} s of {label} silence"))
    if info["clipped"] > CLIP_LIMIT:
        out.append(("P2", "clipping", f"{info['clipped']:.1%} of samples at full scale"))
    if (row["max_gap_ms"] or 0) > MAX_GAP_MS:
        out.append(("P2", "stream_gap", f"{row['max_gap_ms']:.0f} ms between chunks"))
    return out


def status_problem(row):
    """Return (finding, outcome) when the HTTP result settles the case, else None."""
    want, got = row["prompt"]["expect_status"], row["http_status"]
    if want is None and got not in (0, 200, 401, 402, 403, 429, 503, 504) and got < 500:
        return None, "listen"  # undocumented: a person records what happened
    if got in (0, 401, 402, 403, 422, 429, 503, 504):
        return None, "unscored"  # access, load or network: says nothing about speech
    if got != (want or 200):
        level = "P0" if got >= 500 or want == 200 else "P1"
        return (level, "http_status", f"Expected {want or "200 or 4xx"}, got {got}: {row['error'] or 'no message'}"), "fail"
    if want not in (None, 200):
        return None, "pass"
    if not row["duration_s"]:
        return ("P0", "no_audio", row["error"] or "200 with no audio"), "fail"
    return None


async def evaluate_run(con, run_id, asr=None, budget=None, only=None):
    """With no asr, re-score using stored transcripts."""
    rows = [r for r in store.results(con, run_id) if only in (None, r["id"])]
    todo = []
    for row in rows:
        settled = status_problem(row)
        if settled:
            finding, outcome = settled
            _save(con, row, [finding] if finding else [], outcome)
            continue
        samples, rate = audio.read_wav((config.DATA / row["audio_path"]).read_bytes())
        info = audio.analyse(samples, rate)
        store.update(con, "results", row["id"], dict(audio_json=store.dumps(info)))
        cps = len(" ".join(text.tokens(row["prompt"]["references"][0]))) / info["speech_s"] if info["speech_s"] else 0
        if not row["prompt"]["references"][0]:
            cps = None  # a script with only sound tags has no expected length
        todo.append((row, info, cps))

    speeds = [cps for _, _, cps in todo if cps]
    median = statistics.median(speeds) if len(speeds) >= 8 else None
    for row, info, cps in todo:
        if asr:
            if asr.paid:
                budget.reserve("asr", row["duration_s"])
            try:
                row["transcript"] = await asr.transcribe(config.DATA / row["audio_path"], row["language_code"], row["mock_spoken"])
                row["asr_error"] = None
            except Exception as e:  # one bad transcription must not lose the run
                row["transcript"], row["asr_error"] = None, f"{type(e).__name__}: {e}"
            store.update(con, "results", row["id"], dict(transcript=row["transcript"], asr_error=row["asr_error"]))
        problems = audio_problems(row, info, cps, median)
        extra = {}
        if row["transcript"] is not None:
            cmp = text.compare(row["prompt"]["references"], row["transcript"], row["prompt"]["entities"])
            problems += transcript_problems(row["prompt"], cmp, row["transcript"])
            extra = dict(wer=cmp["wer"], cer=cmp["cer"], diff_json=store.dumps(cmp["diff"]))
        if row["prompt"].get("expect_warning") and not row["warnings"]:
            problems.append(("P1", "no_warning", "The docs promise a warning for this tag"))
        if problems:
            outcome = "fail"
        elif row["transcript"] is None:
            outcome = "unscored"
        else:
            outcome = "listen" if row["prompt"].get("listen") else "pass"
        _save(con, row, problems, outcome, extra)


def _save(con, row, problems, outcome, extra=None):
    problems = sorted(problems)
    if row["source"] == "dashboard" and row["verdict"] != "unreviewed":
        if extra:
            store.update(con, "results", row["id"], extra)
        return  # a person's verdict is final
    if row["source"] == "dashboard" and extra is not None:
        # Checks only advise here: the tester decides after comparing the two voices.
        store.update(con, "results", row["id"], dict(outcome="listen", severity=None, findings_json=store.dumps(
            [dict(severity=s, code=c, detail=d) for s, c, d in problems]), **(extra or {})))
        return
    store.update(con, "results", row["id"], dict(
        outcome=outcome, severity=problems[0][0] if problems else None,
        findings_json=store.dumps([dict(severity=s, code=c, detail=d) for s, c, d in problems]), **(extra or {})))
