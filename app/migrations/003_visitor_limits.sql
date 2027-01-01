CREATE TABLE IF NOT EXISTS visitor_limit_config (
    id INTEGER PRIMARY KEY,
    salt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS visitor_limit (
    bucket TEXT PRIMARY KEY,
    used INTEGER NOT NULL,
    expires INTEGER NOT NULL
);
