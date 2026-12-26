"""Everything Sarvam's team needs to hear and repeat a finding, in one zip."""
import io
import json
import zipfile

import config
from chupke import engine, report
from db import store


def build(mode):
    r, con, out, asked = report.build(mode), engine.db(), io.BytesIO(), []

    def add(z, table, key, name):
        row = con.execute(f"SELECT * FROM {table} WHERE id=?", [key]).fetchone()
        path = row and row["audio_path"] and config.DATA / row["audio_path"]
        if not path or not path.is_file():
            return
        z.write(path, f"clips/{name}.wav")
        if table == "chupke_turns":
            t = store.decode(row)
            asked.append(dict(clip=f"clips/{name}.wav", request_id=t["request_id"], sent=t["payload"], heard=t["transcript"], warnings=t["warnings"]))

    try:
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for a in r["answers"]:
                if a["verdict"] in ("clear", "hint"):
                    for x in a["listen"]:
                        for side in ("bad", "good"):
                            if x[side]:
                                add(z, "chupke_turns", x[side], f"{a['id']}-{x['voice'] or 'any'}-{side}")
            for i, b in enumerate(r["bugs"][:10], 1):
                add(z, "chupke_turns", b["id"], f"line{i}-{b['voice']}-first")
                for n, rid in enumerate(b["clips"], 1):
                    add(z, "chupke_retests", rid, f"line{i}-{b['voice']}-again{n}")
            z.writestr("findings.md", report.markdown(r) + "\n## In this pack\n\n`clips/` holds the clips, named after the question or the line. `requests.jsonl` has the exact request body and the request ID of each one.\n")
            z.writestr("requests.jsonl", "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in asked))
    finally:
        con.close()
    return out.getvalue()
