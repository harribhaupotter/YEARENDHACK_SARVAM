import json
import sqlite3

import config


def connect():
    config.DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript((config.ROOT / "db" / "schema.sql").read_text())
    have = {r["name"] for r in con.execute("PRAGMA table_info(results)")}
    for name, kind in (("source", "TEXT NOT NULL DEFAULT 'batch'"), ("recording_path", "TEXT"), ("verbatim", "TEXT")):
        if name not in have:  # databases made before live testing
            con.execute(f"ALTER TABLE results ADD COLUMN {name} {kind}")
    con.commit()
    return con


def insert(con, table, row):
    cols = ", ".join(row)
    marks = ", ".join("?" * len(row))
    cur = con.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(row.values()))
    con.commit()
    return cur.lastrowid


def update(con, table, row_id, row):
    sets = ", ".join(f"{k}=?" for k in row)
    con.execute(f"UPDATE {table} SET {sets} WHERE id=?", [*row.values(), row_id])
    con.commit()


def results(con, run_id):
    return [decode(r) for r in con.execute("SELECT * FROM results WHERE run_id=? ORDER BY id", [run_id])]


def decode(row):
    row = dict(row)
    for key in [k for k in row if k.endswith("_json")]:
        row[key[:-5]] = json.loads(row.pop(key) or "null")
    return row


def dumps(value):
    return json.dumps(value, ensure_ascii=False)
