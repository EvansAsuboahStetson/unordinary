"""Additive ownership and journal schema for the authenticated local pilot."""
import uuid
from typing import Annotated, Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints

MAX_HOUSEHOLD_PLAYS=2000

SCHEMA = """
CREATE TABLE IF NOT EXISTS household (
 id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS household_security_event (
 id INTEGER PRIMARY KEY, household_id TEXT NOT NULL REFERENCES household(id) ON DELETE CASCADE,
 action TEXT NOT NULL CHECK(action IN ('provisioned','reset_issued','password_reset')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS household_security_event_owner ON household_security_event(household_id,id);
CREATE TABLE IF NOT EXISTS household_preferences (
 household_id TEXT PRIMARY KEY REFERENCES household(id) ON DELETE CASCADE,
 payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS household_reset (
 household_id TEXT PRIMARY KEY REFERENCES household(id) ON DELETE CASCADE,
 code_digest TEXT NOT NULL UNIQUE, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS household_session (
 token_hash TEXT PRIMARY KEY, household_id TEXT NOT NULL REFERENCES household(id) ON DELETE CASCADE,
 expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS household_session_owner ON household_session(household_id);
CREATE TABLE IF NOT EXISTS experience_owner (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL REFERENCES household(id)
);
CREATE INDEX IF NOT EXISTS experience_owner_household ON experience_owner(household_id);
CREATE TABLE IF NOT EXISTS household_saved (
 household_id TEXT NOT NULL REFERENCES household(id), experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 PRIMARY KEY(household_id,experience_id)
);
CREATE TABLE IF NOT EXISTS household_completed (
 household_id TEXT NOT NULL REFERENCES household(id), experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 PRIMARY KEY(household_id,experience_id)
);
CREATE TABLE IF NOT EXISTS household_trial_video (
 household_id TEXT NOT NULL REFERENCES household(id), experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 version_id TEXT NOT NULL UNIQUE, duration REAL NOT NULL CHECK(duration>0 AND duration<=60.1),
 content BLOB NOT NULL CHECK(length(content)>0 AND length(content)<=12582912),
 PRIMARY KEY(household_id,experience_id)
);
CREATE TABLE IF NOT EXISTS play_session (
 household_id TEXT NOT NULL REFERENCES household(id), id TEXT NOT NULL,
 experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 outcome TEXT NOT NULL CHECK(outcome IN ('completed','stopped')),
 reflection TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 PRIMARY KEY(household_id,id)
);
CREATE INDEX IF NOT EXISTS play_session_recent ON play_session(household_id,created_at);
CREATE INDEX IF NOT EXISTS play_session_recommendation ON play_session(household_id,outcome,experience_id);
CREATE TABLE IF NOT EXISTS legacy_claim (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), household_id TEXT NOT NULL REFERENCES household(id)
);
"""

def initialize(conn):
    conn.executescript(SCHEMA)

def security_event(conn,actor,action):
    conn.execute('INSERT INTO household_security_event(household_id,action) VALUES(?,?)',(actor,action))
    # Retain the most recent 100 account-management events per household.
    conn.execute('DELETE FROM household_security_event WHERE household_id=? AND id NOT IN (SELECT id FROM household_security_event WHERE household_id=? ORDER BY id DESC LIMIT 100)',(actor,actor))

def owns(conn,actor,id):
    if actor is None: return True  # explicit legacy pilot mode only
    return conn.execute('SELECT 1 FROM experience_owner WHERE experience_id=? AND household_id=?',(id,actor)).fetchone() is not None

def require_owner(conn,actor,id):
    if not owns(conn,actor,id):
        raise HTTPException(404,'Experience not found in your household.')

def owner(conn,id):
    row=conn.execute('SELECT household_id FROM experience_owner WHERE experience_id=?',(id,)).fetchone()
    return row[0] if row else None

def claim_legacy(conn,actor):
    """Only an authenticated admin can request this, once, in the creation transaction."""
    if conn.execute('SELECT 1 FROM legacy_claim').fetchone():
        raise HTTPException(409,'The old workspace has already been assigned.')
    conn.execute('INSERT INTO legacy_claim(singleton,household_id) VALUES(1,?)',(actor,))
    conn.execute("""INSERT OR IGNORE INTO experience_owner(experience_id,household_id)
        SELECT id,? FROM experience WHERE status='pending' AND id NOT IN (SELECT experience_id FROM withdrawn_experience)""",(actor,))
    for table in ('saved','completed'):
        conn.execute(f'INSERT OR IGNORE INTO household_{table}(household_id,experience_id) SELECT ?,experience_id FROM {table}',(actor,))
        conn.execute(f'DELETE FROM {table}')
    # Editorial clips were private play recordings, not shared canonical demonstrations.
    # Preserve their bytes and version IDs in the claiming household's personal clips.
    conn.execute("""INSERT INTO household_trial_video(household_id,experience_id,version_id,duration,content)
        SELECT ?,v.experience_id,i.version_id,v.duration,v.content FROM video v
        JOIN video_identity i ON i.experience_id=v.experience_id JOIN experience e ON e.id=v.experience_id
        WHERE e.status='editorial'""",(actor,))
    conn.execute("DELETE FROM video WHERE experience_id IN (SELECT id FROM experience WHERE status='editorial')")

def legacy_status(conn):
    return {'claimed':bool(conn.execute('SELECT 1 FROM legacy_claim').fetchone()),
            'unassigned_drafts':conn.execute("SELECT count(*) FROM experience e LEFT JOIN experience_owner o ON o.experience_id=e.id WHERE e.status='pending' AND e.id NOT IN (SELECT experience_id FROM withdrawn_experience) AND o.experience_id IS NULL").fetchone()[0],
            'saved':conn.execute('SELECT count(*) FROM saved').fetchone()[0],
            'completed':conn.execute('SELECT count(*) FROM completed').fetchone()[0],
            'editorial_clips':conn.execute("SELECT count(*) FROM video v JOIN experience e ON e.id=v.experience_id WHERE e.status='editorial'").fetchone()[0]}

class Play(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id: uuid.UUID
    outcome: Literal['completed','stopped']
    share_with_journey: uuid.UUID | None = None
    reflection: Annotated[str,StringConstraints(strip_whitespace=True,max_length=300)]=''

def record_play(store,actor,id,data):
    if actor is None: raise HTTPException(403,'Sign in to a household to record play sessions.')
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        key=str(data.id)
        old=conn.execute('SELECT * FROM play_session WHERE household_id=? AND id=?',(actor,key)).fetchone()
        if old:
            if (old['experience_id'],old['outcome'],old['reflection'])!=(id,data.outcome,data.reflection):
                raise HTTPException(409,'This play-session ID is already used.')
            created_at = old['created_at']
        else:
            if not conn.execute('SELECT 1 FROM visible_experience WHERE id=?',(id,)).fetchone():
                raise HTTPException(404,'Activity is not available.')
            if conn.execute('SELECT count(*) FROM play_session WHERE household_id=?',(actor,)).fetchone()[0]>=MAX_HOUSEHOLD_PLAYS:
                raise HTTPException(429,'This household has reached its local play journal limit.')
            conn.execute('INSERT INTO play_session(household_id,id,experience_id,outcome,reflection) VALUES(?,?,?,?,?)',
                         (actor,key,id,data.outcome,data.reflection))
            if data.outcome=='completed':
                conn.execute('INSERT OR IGNORE INTO household_completed(household_id,experience_id) VALUES(?,?)',(actor,id))
            created_at=conn.execute('SELECT created_at FROM play_session WHERE household_id=? AND id=?',(actor,key)).fetchone()[0]
    # Older clients send both intents in one request. Commit the private journal
    # first so a changed turn can only prevent the optional acknowledgement.
    if data.share_with_journey:
        from . import travel
        if data.outcome != 'completed':
            raise HTTPException(422, 'Private play saved. Only a completed play can be shared.')
        try:
            with store.connection() as conn:
                conn.execute('BEGIN IMMEDIATE')
                travel.check_turn(conn, str(data.share_with_journey), actor, id)
                conn.execute('INSERT OR IGNORE INTO journey_play_ack(experience_id) VALUES(?)', (id,))
        except HTTPException as exc:
            raise HTTPException(exc.status_code, 'Private play saved. The journey milestone could not be shared.') from exc
    return dict(id=key,experience_id=id,outcome=data.outcome,reflection=data.reflection,created_at=created_at)

def last_note(store,actor,id):
    if actor is None:
        raise HTTPException(403,'Sign in to a household to view your journal.')
    with store.connection() as conn:
        row=conn.execute("""SELECT p.reflection FROM play_session p
            JOIN visible_experience v ON v.id=p.experience_id
            WHERE p.household_id=? AND p.experience_id=? AND trim(p.reflection)<>''
            ORDER BY p.created_at DESC,p.rowid DESC LIMIT 1""",(actor,id)).fetchone()
        return {'reflection':row['reflection'] if row else None}

def journal(store,actor,limit=50,offset=0):
    if actor is None: raise HTTPException(403,'Sign in to a household to view your journal.')
    with store.connection() as conn:
        conn.execute('BEGIN')
        rows=conn.execute("""SELECT p.id,p.experience_id,p.outcome,p.reflection,p.created_at,e.payload,
            v.id AS visible_id FROM play_session p JOIN experience e ON e.id=p.experience_id
            LEFT JOIN visible_experience v ON v.id=e.id WHERE p.household_id=?
            ORDER BY p.created_at DESC,p.id LIMIT ? OFFSET ?""",(actor,limit,offset)).fetchall()
        import json
        entries=[dict(id=r['id'],experience_id=r['experience_id'],outcome=r['outcome'],reflection=r['reflection'],
                      created_at=r['created_at'],title=json.loads(r['payload'])['title'] if r['visible_id'] else 'Unavailable activity',
                      available=bool(r['visible_id'])) for r in rows]
        stats=conn.execute("""SELECT count(*) AS sessions, count(CASE WHEN outcome='completed' THEN 1 END) AS completed,
            count(DISTINCT CASE WHEN outcome='completed' THEN substr(created_at,1,10) END) AS completed_days
            FROM play_session WHERE household_id=?""",(actor,)).fetchone()
        return dict(entries=entries,stats=dict(stats))
