CREATE TABLE comments (
    id TEXT PRIMARY KEY,
    score_id TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    nickname TEXT,
    kind TEXT CHECK (kind IN ('edition', 'experience', 'correction')),
    body TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'hidden', 'deleted')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX comments_public ON comments (score_id, status, created_at DESC, id DESC);
CREATE INDEX comments_queue ON comments (status, created_at DESC, id DESC);
CREATE TABLE comment_quotas (
    day TEXT NOT NULL,
    scope TEXT NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (day, scope)
);
