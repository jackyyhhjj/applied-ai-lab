PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS votes (
  id TEXT PRIMARY KEY,
  share_token TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  description TEXT,
  expected_participants INTEGER NOT NULL DEFAULT 0,
  max_participants INTEGER,
  start_time TEXT NOT NULL,
  end_time TEXT NOT NULL,
  vote_type TEXT NOT NULL CHECK (vote_type IN ('single', 'multiple')),
  max_select INTEGER NOT NULL DEFAULT 1,
  is_anonymous INTEGER NOT NULL DEFAULT 1,
  allow_live_result INTEGER NOT NULL DEFAULT 1,
  allow_revisit INTEGER NOT NULL DEFAULT 1,
  need_passcode INTEGER NOT NULL DEFAULT 0,
  passcode_hash TEXT,
  limit_by_device INTEGER NOT NULL DEFAULT 1,
  limit_by_ip INTEGER NOT NULL DEFAULT 0,
  result_visible_after_end INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL CHECK (status IN ('upcoming', 'active', 'ended', 'forced_ended')) DEFAULT 'upcoming',
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS vote_options (
  id TEXT PRIMARY KEY,
  vote_id TEXT NOT NULL,
  content TEXT NOT NULL,
  sort_order INTEGER NOT NULL,
  image_url TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  FOREIGN KEY (vote_id) REFERENCES votes(id) ON DELETE CASCADE,
  UNIQUE (vote_id, sort_order)
);

CREATE TABLE IF NOT EXISTS vote_records (
  id TEXT PRIMARY KEY,
  vote_id TEXT NOT NULL,
  user_identifier TEXT NOT NULL,
  device_fingerprint TEXT,
  ip TEXT,
  user_agent TEXT,
  selected_option_ids TEXT NOT NULL,
  is_valid INTEGER NOT NULL DEFAULT 1,
  voted_at TEXT NOT NULL DEFAULT (datetime('now')),
  FOREIGN KEY (vote_id) REFERENCES votes(id) ON DELETE CASCADE,
  UNIQUE (vote_id, user_identifier)
);

CREATE TABLE IF NOT EXISTS vote_record_items (
  id TEXT PRIMARY KEY,
  record_id TEXT NOT NULL,
  vote_id TEXT NOT NULL,
  option_id TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  FOREIGN KEY (record_id) REFERENCES vote_records(id) ON DELETE CASCADE,
  FOREIGN KEY (vote_id) REFERENCES votes(id) ON DELETE CASCADE,
  FOREIGN KEY (option_id) REFERENCES vote_options(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_votes_status_end ON votes(status, end_time);
CREATE INDEX IF NOT EXISTS idx_vote_options_vote ON vote_options(vote_id);
CREATE INDEX IF NOT EXISTS idx_vote_records_vote ON vote_records(vote_id);
CREATE INDEX IF NOT EXISTS idx_vote_records_ip_time ON vote_records(ip, voted_at);
CREATE INDEX IF NOT EXISTS idx_vote_records_device_vote ON vote_records(device_fingerprint, vote_id);
CREATE INDEX IF NOT EXISTS idx_vote_record_items_vote_option ON vote_record_items(vote_id, option_id);
