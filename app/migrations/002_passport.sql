CREATE TABLE IF NOT EXISTS passport_country (
 experience_id TEXT PRIMARY KEY REFERENCES journey_stop(experience_id) ON DELETE CASCADE,
 country TEXT NOT NULL
);
