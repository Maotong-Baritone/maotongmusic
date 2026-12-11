CREATE TABLE IF NOT EXISTS submissions (
  id TEXT PRIMARY KEY,
  status TEXT NOT NULL CHECK(status IN ('awaiting_upload','uploading','pending','approved','rejected','expired')),
  metadata TEXT NOT NULL,
  original_filename TEXT NOT NULL,
  expected_size INTEGER NOT NULL,
  sha256 TEXT NOT NULL,
  token_hash TEXT NOT NULL,
  object_key TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  uploaded_at TEXT,
  imported_at TEXT,
  reviewed_at TEXT,
  review_note TEXT NOT NULL DEFAULT '',
  expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inbox ON submissions(status, imported_at, uploaded_at);
CREATE INDEX IF NOT EXISTS idx_expiry ON submissions(expires_at);
CREATE INDEX IF NOT EXISTS idx_hash ON submissions(sha256,status);
CREATE TABLE IF NOT EXISTS rate_limits (
  key TEXT PRIMARY KEY,
  count INTEGER NOT NULL,
  expires_at TEXT NOT NULL
);
