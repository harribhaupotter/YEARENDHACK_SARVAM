-- Clips that never change, so many people can judge the same one.
CREATE TABLE IF NOT EXISTS hear_clips (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  kind TEXT NOT NULL,                -- code | fade | sound | emotion | join
  lang TEXT NOT NULL, voice TEXT NOT NULL,
  arm TEXT NOT NULL,                 -- what was asked for, see bank.py
  item TEXT NOT NULL,                -- which sentence. Clips of one sentence are not independent
  model TEXT NOT NULL,
  control INTEGER NOT NULL,          -- 1: the answer is known, so it checks the listener and not the voice
  truth TEXT,                        -- the answer that was asked for. NULL when only a listener can say (fade)
  machine TEXT,                      -- what the computer heard, in the same words as an answer
  said TEXT NOT NULL,                -- shown only after the answer
  detail_json TEXT NOT NULL,         -- timings, and the exact requests with their request IDs
  audio_path TEXT NOT NULL, audio_b TEXT, -- audio_b: the second clip of a pair
  duration_s REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS hear_answers (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  clip_id TEXT NOT NULL REFERENCES hear_clips(id),
  player TEXT NOT NULL,              -- a random name the browser makes up. No personal details
  native INTEGER,                    -- is it their mother tongue?
  answer TEXT NOT NULL,
  ms INTEGER, replays INTEGER, place INTEGER NOT NULL, -- place: how many clips this person had judged before
  origin TEXT NOT NULL,              -- game | listen
  UNIQUE (clip_id, player)
);
