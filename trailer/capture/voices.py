"""Copies the recorded lines the trailer uses out of the game's data, with their timings. Sends nothing to Sarvam."""
import json, shutil, sqlite3, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
from chupke import levels  # noqa: E402

ROOT, OUT = Path(__file__).parents[2], Path(__file__).parents[1] / "public" / "voice"
LANGS = "hindi bengali tamil telugu marathi gujarati kannada malayalam punjabi odia english".split()
con = sqlite3.connect(f"file:{ROOT}/data/bulbulfuzz.db?mode=ro", uri=True); con.row_factory = sqlite3.Row
OUT.mkdir(parents=True, exist_ok=True)
out = {}
for level in "sleeping distraction code party ghost signal time corridor".split():
    for lang in LANGS:
        r = con.execute("SELECT * FROM chupke_turns WHERE mode='sarvam' AND outcome='success' AND level=? AND lang=? AND audio_path IS NOT NULL ORDER BY source='calibration', duration_s LIMIT 1", [level, lang]).fetchone()
        if not r: continue
        res, key = json.loads(r["result_json"]), f"{level}-{lang}"
        shutil.copy(ROOT / "data" / r["audio_path"], OUT / f"{key}.wav")
        out[key] = dict(id=r["id"], voice=r["voice"], duration=r["duration_s"], text=json.loads(r["payload_json"])["text"], events=res["events"], parts=res["parts"], sounds=res["sounds"], words=res["words"],
                        moments=[dict(state=m["state"], level=m["level"]) for m in levels.as_heard(res["parts"], json.loads(r["moments_json"]))])
(OUT / "voices.json").write_text(json.dumps(out, ensure_ascii=False))
print(len(out), "lines")
