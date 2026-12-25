CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('mock','live')),
  model TEXT NOT NULL,
  asr_provider TEXT NOT NULL,
  status TEXT NOT NULL,              -- running | done | stopped
  max_credits REAL NOT NULL,
  config_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id),
  clip_id TEXT NOT NULL,             -- deterministic: hash of payload, transport, take
  prompt_id TEXT NOT NULL,
  category TEXT NOT NULL,
  lang TEXT NOT NULL,
  speaker TEXT NOT NULL,
  language_code TEXT NOT NULL,
  transport TEXT NOT NULL,
  take INTEGER NOT NULL,
  pace REAL, temperature REAL,
  prompt_json TEXT NOT NULL,         -- prompt as it was at run time
  payload_json TEXT NOT NULL,        -- exact request body, never the key
  http_status INTEGER, attempts INTEGER, request_id TEXT, error TEXT,
  warnings_json TEXT,
  ttfa_ms REAL, total_ms REAL, rtf REAL, jitter_ms REAL, max_gap_ms REAL,
  audio_path TEXT, duration_s REAL, audio_json TEXT,
  mock_spoken TEXT,
  transcript TEXT, asr_error TEXT,
  wer REAL, cer REAL, diff_json TEXT,
  outcome TEXT,                      -- pass | fail | listen | unscored
  severity TEXT,                     -- P0 | P1 | P2
  findings_json TEXT,
  verdict TEXT NOT NULL DEFAULT 'unreviewed', -- confirmed | rejected
  source TEXT NOT NULL DEFAULT 'batch',       -- batch | dashboard
  recording_path TEXT,               -- the tester's own voice
  verbatim TEXT,                     -- word-for-word second transcript
  UNIQUE (run_id, clip_id)
);
CREATE INDEX IF NOT EXISTS results_run ON results(run_id, category, outcome);
CREATE TABLE IF NOT EXISTS cases (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  case_json TEXT NOT NULL
);
-- Written BEFORE each request, so a crash can never under-count spending.
CREATE TABLE IF NOT EXISTS credit_ledger (
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL,
  mode TEXT NOT NULL,
  kind TEXT NOT NULL,                -- tts | asr
  units REAL NOT NULL,
  credits REAL NOT NULL,
  at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
