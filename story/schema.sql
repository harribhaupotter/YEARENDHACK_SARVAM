CREATE TABLE IF NOT EXISTS story_turns (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  model TEXT NOT NULL, lang TEXT NOT NULL, voice TEXT NOT NULL,
  scene TEXT NOT NULL, meaning TEXT NOT NULL, mood TEXT NOT NULL,
  fits INTEGER NOT NULL,             -- did the player pick the saying that fits the scene?
  payload_json TEXT NOT NULL,        -- exact request body, never the key
  request_id TEXT, warnings_json TEXT, audio_path TEXT, duration_s REAL, total_ms REAL,
  transcript TEXT, letters REAL,     -- share of letters that differ. NULL when it was not transcribed
  note TEXT,
  ear_words TEXT, ear_feeling TEXT   -- right | wrong, from the person who heard it
);
