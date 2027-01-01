-- Initial writable application schema. Applied transactionally once per database.
CREATE TABLE experience (
 id TEXT PRIMARY KEY, parent_id TEXT REFERENCES experience(id),
 payload TEXT NOT NULL, change_note TEXT, status TEXT NOT NULL CHECK(status IN ('editorial','pending')),
 created_at TEXT NOT NULL DEFAULT (to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')),
 CHECK ((parent_id IS NULL AND change_note IS NULL) OR (parent_id IS NOT NULL AND change_note IS NOT NULL))
);
CREATE INDEX experience_parent ON experience(parent_id);
CREATE TABLE saved (experience_id TEXT PRIMARY KEY REFERENCES experience(id));
CREATE TABLE completed (experience_id TEXT PRIMARY KEY REFERENCES experience(id));
CREATE TABLE submission_trial (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 focus TEXT, reported_at TEXT NOT NULL DEFAULT (to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'))
);
CREATE TABLE review (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 state TEXT NOT NULL CHECK(state IN ('pending','approved','needs_changes','rejected','unpublished')),
 version INTEGER NOT NULL DEFAULT 0 CHECK(version>=0),
 reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE review_event (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 actor TEXT NOT NULL CHECK(actor IN ('admin','creator')),
 action TEXT NOT NULL, reason TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT (to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'))
);
CREATE TABLE review_operator (
 event_id BIGINT PRIMARY KEY REFERENCES review_event(id) ON DELETE CASCADE,
 operator_id TEXT NOT NULL
);
CREATE INDEX review_event_experience ON review_event(experience_id,id);
CREATE VIEW visible_experience AS
WITH RECURSIVE visible(id) AS (
 SELECT e.id FROM experience e LEFT JOIN review r ON r.experience_id=e.id
 WHERE e.parent_id IS NULL AND (e.status='editorial' OR r.state='approved')
 UNION ALL
 SELECT e.id FROM experience e JOIN visible v ON e.parent_id=v.id
 LEFT JOIN review r ON r.experience_id=e.id
 WHERE e.status='editorial' OR r.state='approved'
)
SELECT e.* FROM experience e JOIN visible v ON e.id=v.id;
CREATE TABLE household (
 id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'))
);
CREATE TABLE household_security_event (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, household_id TEXT NOT NULL REFERENCES household(id) ON DELETE CASCADE,
 action TEXT NOT NULL CHECK(action IN ('provisioned','reset_issued','password_reset')),
 created_at TEXT NOT NULL DEFAULT (to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'))
);
CREATE INDEX household_security_event_owner ON household_security_event(household_id,id);
CREATE TABLE household_preferences (
 household_id TEXT PRIMARY KEY REFERENCES household(id) ON DELETE CASCADE,
 payload TEXT NOT NULL
);
CREATE TABLE household_reset (
 household_id TEXT PRIMARY KEY REFERENCES household(id) ON DELETE CASCADE,
 code_digest TEXT NOT NULL UNIQUE, expires_at BIGINT NOT NULL
);
CREATE TABLE household_session (
 token_hash TEXT PRIMARY KEY, household_id TEXT NOT NULL REFERENCES household(id) ON DELETE CASCADE,
 expires_at BIGINT NOT NULL
);
CREATE INDEX household_session_owner ON household_session(household_id);
CREATE TABLE experience_owner (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL REFERENCES household(id)
);
CREATE INDEX experience_owner_household ON experience_owner(household_id);
CREATE TABLE household_saved (
 household_id TEXT NOT NULL REFERENCES household(id), experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 PRIMARY KEY(household_id,experience_id)
);
CREATE TABLE household_completed (
 household_id TEXT NOT NULL REFERENCES household(id), experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 PRIMARY KEY(household_id,experience_id)
);
CREATE TABLE household_trial_video (
 household_id TEXT NOT NULL REFERENCES household(id), experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 version_id TEXT NOT NULL UNIQUE, duration DOUBLE PRECISION NOT NULL CHECK(duration>0 AND duration<=60.1),
 content BYTEA NOT NULL CHECK(length(content)>0 AND length(content)<=12582912),
 PRIMARY KEY(household_id,experience_id)
);
CREATE TABLE play_session (
 insertion_order BIGINT GENERATED ALWAYS AS IDENTITY,
 household_id TEXT NOT NULL REFERENCES household(id), id TEXT NOT NULL,
 experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 outcome TEXT NOT NULL CHECK(outcome IN ('completed','stopped')),
 reflection TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')),
 PRIMARY KEY(household_id,id)
);
CREATE INDEX play_session_recent ON play_session(household_id,created_at);
CREATE INDEX play_session_recommendation ON play_session(household_id,outcome,experience_id);
CREATE TABLE legacy_claim (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), household_id TEXT NOT NULL REFERENCES household(id)
);
CREATE TABLE creation_draft (
 household_id TEXT NOT NULL REFERENCES household(id) ON DELETE CASCADE,
 id TEXT NOT NULL, version INTEGER NOT NULL, payload TEXT NOT NULL,
 updated TEXT NOT NULL DEFAULT (to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')),
 PRIMARY KEY(household_id,id)
);
CREATE TABLE draft_trial (
 household_id TEXT NOT NULL, id TEXT NOT NULL,
 reported_at TEXT NOT NULL DEFAULT (to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')),
 outcome TEXT NOT NULL CHECK(outcome IN ('worked','needs_changes')),
 PRIMARY KEY(household_id,id),
 FOREIGN KEY(household_id,id) REFERENCES creation_draft(household_id,id) ON DELETE CASCADE
);
CREATE TABLE journey (
 insertion_order BIGINT GENERATED ALWAYS AS IDENTITY,
 id TEXT PRIMARY KEY,
 root TEXT UNIQUE NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 tip TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 digest TEXT UNIQUE, expires BIGINT,
 receiver TEXT REFERENCES household(id),
 pending TEXT UNIQUE REFERENCES experience(id) ON DELETE SET NULL,
 revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE journey_stop (
 journey_id TEXT REFERENCES journey(id) ON DELETE CASCADE,
 position INTEGER NOT NULL, experience_id TEXT UNIQUE NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL REFERENCES household(id),
 PRIMARY KEY(journey_id,position), UNIQUE(journey_id,household_id)
);
CREATE INDEX journey_participant ON journey_stop(household_id,journey_id);
-- One opt-in acknowledgement per approved version. Never copy a journal entry.
CREATE TABLE journey_play_ack (
 experience_id TEXT PRIMARY KEY REFERENCES journey_stop(experience_id) ON DELETE CASCADE
);
CREATE TABLE journey_draft (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL, draft_id TEXT NOT NULL,
 UNIQUE(household_id,draft_id),
 FOREIGN KEY(household_id,draft_id) REFERENCES creation_draft(household_id,id) ON DELETE CASCADE
);
CREATE TABLE journey_handoff (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 steward TEXT NOT NULL REFERENCES household(id),
 started_at BIGINT NOT NULL,
 legacy_start INTEGER NOT NULL DEFAULT 0 CHECK(legacy_start IN (0,1)),
 deadline BIGINT NOT NULL,
 renewed INTEGER NOT NULL DEFAULT 0 CHECK(renewed IN (0,1))
);
CREATE INDEX journey_steward ON journey_handoff(steward,journey_id);
CREATE TABLE journey_courier (
 journey_id TEXT NOT NULL REFERENCES journey(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL REFERENCES household(id),
 PRIMARY KEY(journey_id,household_id)
);
CREATE INDEX journey_courier_actor ON journey_courier(household_id,journey_id);
-- Kept only as migration source for existing terminal receipts.
CREATE TABLE homecoming (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 returned_at TEXT NOT NULL DEFAULT (to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')),
 seen_at TEXT,
 saved_at TEXT
);
CREATE TABLE homecoming_event (
 id TEXT PRIMARY KEY,
 journey_id TEXT NOT NULL REFERENCES journey(id) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('legacy','inspired','milestone','anniversary')),
 ordinal INTEGER NOT NULL,
 position INTEGER NOT NULL CHECK(position>0),
 tip TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 created_at TEXT NOT NULL DEFAULT (to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')),
 seen_at TEXT,
 saved_at TEXT,
 UNIQUE(journey_id,kind,ordinal)
);
CREATE INDEX homecoming_event_journey ON homecoming_event(journey_id,created_at,id);
CREATE TABLE video (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 duration DOUBLE PRECISION NOT NULL CHECK(duration > 0 AND duration <= 60.1),
 content BYTEA NOT NULL CHECK(length(content) > 0 AND length(content) <= 12582912)
);
CREATE TABLE video_identity (
 experience_id TEXT PRIMARY KEY REFERENCES video(experience_id) ON DELETE CASCADE,
 version_id TEXT NOT NULL UNIQUE
);
CREATE TABLE remix_origin (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 source_video_version_id TEXT,
 source_text_digest TEXT NOT NULL
);
CREATE TABLE video_generation (
 experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 owner_scope TEXT NOT NULL, generation INTEGER NOT NULL,
 PRIMARY KEY(experience_id,owner_scope)
);
