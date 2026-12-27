CREATE TABLE IF NOT EXISTS chupke_turns (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  mode TEXT NOT NULL,                -- sarvam | practice. Never mixed in a report
  source TEXT NOT NULL,              -- game | fixed (the same lines for every voice) | sweep (sweep.py: the right line of every scene, many times) | study (level holds the arm, see studies.py) | demo (demo.py, not reported) | calibration (taught sounds.py, so never reported)
  model TEXT NOT NULL, level TEXT NOT NULL, lang TEXT NOT NULL, voice TEXT NOT NULL,
  code TEXT, attempt INTEGER NOT NULL,
  payload_json TEXT NOT NULL,        -- exact request body, never the key
  request_id TEXT, warnings_json TEXT, error TEXT,
  audio_path TEXT, duration_s REAL, total_ms REAL,
  transcript TEXT, moments_json TEXT, result_json TEXT,
  outcome TEXT, fault TEXT, kind TEXT
);
CREATE TABLE IF NOT EXISTS chupke_retests (
  id INTEGER PRIMARY KEY,
  turn_id TEXT NOT NULL REFERENCES chupke_turns(id),
  kind TEXT NOT NULL,                -- same (identical request) | plain (same words, no tags) | fix:each, fix:slow, fix:alone (one change)
  failed INTEGER,                    -- NULL when it could not be judged
  detail TEXT, request_id TEXT, audio_path TEXT, transcript TEXT
);
CREATE TABLE IF NOT EXISTS chupke_wishes (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  mode TEXT NOT NULL, tag TEXT NOT NULL, lang TEXT NOT NULL, level TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chupke_ears (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  turn_id TEXT NOT NULL REFERENCES chupke_turns(id), part INTEGER NOT NULL,
  person TEXT NOT NULL, machine TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chupke_texts (    -- translations of the scenes, made once
  source TEXT NOT NULL, lang TEXT NOT NULL, model TEXT NOT NULL, text TEXT NOT NULL,
  PRIMARY KEY (source, lang)
);
CREATE TABLE IF NOT EXISTS chupke_vectors (  -- one per line that was tested, for the search on the insights page
  text TEXT PRIMARY KEY, vector BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS chupke_felt (     -- what the player heard in the story, saved before the game said anything about it
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  turn_id TEXT NOT NULL REFERENCES chupke_turns(id),
  kind TEXT NOT NULL,                        -- feel (which feeling) | dial (which four numbers)
  asked TEXT NOT NULL, heard TEXT NOT NULL
);
