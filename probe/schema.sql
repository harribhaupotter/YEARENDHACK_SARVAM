-- One row per clip of the wide test. A clip is flagged by a computer and is only a suspect until somebody has listened.
CREATE TABLE IF NOT EXISTS probe_clips (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  stage TEXT NOT NULL,               -- screen | confirm | chapter
  prompt TEXT NOT NULL, cat TEXT NOT NULL, lang TEXT NOT NULL, voice TEXT NOT NULL,
  model TEXT NOT NULL,
  script TEXT NOT NULL,              -- the text as sent
  want TEXT NOT NULL,                -- the words that should be heard
  status INTEGER NOT NULL, error TEXT, request_id TEXT, warnings_json TEXT,
  audio_path TEXT, duration_s REAL, total_ms REAL,
  transcript TEXT, second TEXT,      -- second: another company's transcriber, only for suspects
  facts_json TEXT,                   -- gap, tail, repeats and so on
  flags_json TEXT,                   -- [{kind, note}]
  ear TEXT                           -- right | wrong | unsure, from a person
);
CREATE INDEX IF NOT EXISTS probe_prompt ON probe_clips(prompt, stage);
