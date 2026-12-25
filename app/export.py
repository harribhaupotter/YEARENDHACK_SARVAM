"""Bug cards in Markdown, one per prompt, voice and transport."""
import json

LEVELS = ["P0", "P1", "P2"]
BASIS = {
    "documented_rule": "Documented rule: the docs promise a different result",
    "admitted_weakness": "Admitted weakness: the docs warn about this, so the failure rate is the finding",
    "undocumented": "Undocumented: the docs do not say what should happen",
}


def fence(body, lang=""):
    marks = "```"
    while marks in body:
        marks += "`"
    return f"{marks}{lang}\n{body}\n{marks}"


def markdown(run, rows, levels, limit=25):
    groups = {}
    for r in rows:
        groups.setdefault((r["prompt_id"], r["speaker"], r["transport"]), []).append(r)
    cards = []
    for takes in groups.values():
        bad = [r for r in takes if r["severity"] in levels and r["verdict"] != "rejected"]
        if bad:
            worst = min(bad, key=lambda r: (LEVELS.index(r["severity"]), -(r["wer"] or 0)))
            scored = [r for r in takes if r["outcome"] != "unscored"]
            cards.append((worst, len(bad), len(scored)))
    cards.sort(key=lambda c: (LEVELS.index(c[0]["severity"]), -c[1] / c[2]))

    out = [f"# New TTS model bug report: run {run['id']}", ""]
    if run["mode"] == "mock":
        out += ["> **SIMULATED DATA.** Made by the mock client to test this tool. These are not real bugs. Do not submit.", ""]
    out += [f"- Model: `{run['model']}`", f"- Transcriber: `{run['asr_provider']}`", f"- Date: {run['created_at']}",
            f"- Cards: {min(len(cards), limit)} of {len(cards)}", ""]
    for n, (r, failed, total) in enumerate(cards[:limit], 1):
        p = r["prompt"]
        out += [f"## {n}. [{r['severity']}] {p['id']}", "",
                f"- **Failed:** {failed} of {total} takes",
                f"- **Why it counts:** {BASIS[p['basis']]}",
                f"- **Human check:** {r['verdict']}",
                f"- **Request ID:** `{r['request_id'] or 'none'}`, HTTP {r['http_status']}, `{r['transport']}`",
                f"- **Audio:** `{r['audio_path'] or 'none'}`"]
        if p.get("note"):
            out.append(f"- **Note:** {p['note']}")
        out += ["", "**Findings**", ""] + [f"- {f['severity']} `{f['code']}`: {f['detail']}" for f in r["findings"]]
        expected = p["references"][0] if p["expect_status"] in (None, 200) else f"HTTP {p['expect_status']}"
        actual = r["transcript"] if r["transcript"] is not None else f"HTTP {r['http_status']}: {r['error'] or 'no transcript'}"
        out += ["", "**Payload**", "", fence(json.dumps(r["payload"], ensure_ascii=False, indent=2), "json"),
                "", "**Expected**", "", fence(expected), "", "**Actual (as transcribed)**", "", fence(actual), ""]
        if r["verbatim"]:
            out += ["**Word for word (second transcript)**", "", fence(r["verbatim"]), ""]
    return "\n".join(out)
