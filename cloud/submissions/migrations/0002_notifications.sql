-- Admin email notifications. Additive only: existing submissions are untouched and get no
-- instant notification row, so enabling this never back-fills old submissions.
-- key: 'new:<submission id>' for instant notices, 'digest:<Beijing date>' for the daily reminder.
CREATE TABLE IF NOT EXISTS notifications (
  key TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('new','digest')),
  submission_id TEXT,
  status TEXT NOT NULL CHECK(status IN ('queued','sending','sent','failed','skipped')),
  attempts INTEGER NOT NULL DEFAULT 0,
  next_attempt_at TEXT NOT NULL,
  lease_until TEXT,
  sent_at TEXT,
  message_id TEXT,
  last_error TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notifications_due ON notifications(status, next_attempt_at);
CREATE INDEX IF NOT EXISTS idx_notifications_sent ON notifications(kind, sent_at);
