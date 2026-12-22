CREATE TABLE IF NOT EXISTS settings (
    name  TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS polls (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    question   TEXT NOT NULL,
    owner_id   TEXT NOT NULL,
    closed     INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS options (
    id      INTEGER PRIMARY KEY,
    poll_id INTEGER NOT NULL REFERENCES polls (id),
    text    TEXT NOT NULL,
    UNIQUE (poll_id, id)
);

-- The primary key allows one vote per person in each poll.
CREATE TABLE IF NOT EXISTS votes (
    poll_id   INTEGER NOT NULL,
    user_id   TEXT NOT NULL,
    option_id INTEGER NOT NULL,
    PRIMARY KEY (poll_id, user_id),
    FOREIGN KEY (poll_id, option_id) REFERENCES options (poll_id, id)
);

CREATE INDEX IF NOT EXISTS votes_by_option ON votes (option_id);
