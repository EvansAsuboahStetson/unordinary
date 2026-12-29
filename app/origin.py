"""Immutable provenance identifiers; removed/replaced video bytes are not archived."""
import hashlib
import json
import uuid
from fastapi import HTTPException

SCHEMA = """
CREATE TABLE IF NOT EXISTS video_identity (
 experience_id TEXT PRIMARY KEY REFERENCES video(experience_id) ON DELETE CASCADE,
 version_id TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS remix_origin (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 source_video_version_id TEXT,
 source_text_digest TEXT NOT NULL
);
"""

def initialize(conn):
    conn.executescript(SCHEMA)
    # Existing clips get a stable identifier, but old remixes are not retroactively linked.
    conn.execute("""INSERT OR IGNORE INTO video_identity(experience_id,version_id)
        SELECT experience_id,lower(hex(randomblob(16))) FROM video""")

def new_video_version(conn,id):
    conn.execute("""INSERT INTO video_identity(experience_id,version_id) VALUES(?,?)
        ON CONFLICT(experience_id) DO UPDATE SET version_id=excluded.version_id""",
        (id,uuid.uuid4().hex))

def clip(conn,id):
    row=conn.execute("""SELECT v.duration,length(v.content) AS size,i.version_id
        FROM video v JOIN video_identity i ON v.experience_id=i.experience_id
        WHERE v.experience_id=?""",(id,)).fetchone()
    return dict(row) if row else None

def text_digest(row):
    return hashlib.sha256(json.dumps([row['payload'],row['change_note']],separators=(',',':')).encode()).hexdigest()

def token(row,media):
    return hashlib.sha256(json.dumps([row['id'],text_digest(row),media['version_id'] if media else None],separators=(',',':')).encode()).hexdigest()

def visible(conn,id):
    return conn.execute('SELECT * FROM visible_experience WHERE id=?',(id,)).fetchone()

def capture(conn,id,parent_id,expected_token=None):
    parent=visible(conn,parent_id)
    if parent is None:
        raise HTTPException(404,'The source experience is not visible.')
    media=clip(conn,parent_id)
    if expected_token is not None and expected_token!=token(parent,media):
        raise HTTPException(409,'The source activity or video changed. Refresh the source before submitting your remix.')
    conn.execute('INSERT INTO remix_origin(experience_id,source_video_version_id,source_text_digest) VALUES(?,?,?)',
                 (id,media['version_id'] if media else None,text_digest(parent)))

def describe(conn,row,decode):
    parent_id=row['parent_id']
    if not parent_id: return None
    parent=visible(conn,parent_id)
    if parent is None:
        return {'status':'source_hidden','parent_id':parent_id,'source':None,'clip':None,'source_token':None}
    record=conn.execute('SELECT * FROM remix_origin WHERE experience_id=?',(row['id'],)).fetchone()
    media=clip(conn,parent_id)
    current=media['version_id'] if media else None
    captured=record['source_video_version_id'] if record else None
    if record is None: status='legacy'
    elif captured is None: status='no_video_at_creation'
    elif captured==current: status='exact_version'
    else: status='version_unavailable'
    source=decode(parent)
    return {'status':status,'parent_id':parent_id,'source':source,'clip':media,
            'source_video_version_id':captured,
            'source_text_changed':bool(record and record['source_text_digest']!=text_digest(parent)),
            'source_token':token(parent,media)}

def local_context(store,id):
    with store.connection() as conn:
        conn.execute('BEGIN')
        row=visible(conn,id)
        if row is None: raise HTTPException(404,'Experience not found.')
        media=clip(conn,id)
        return {'origin':describe(conn,row,store.decode_visible),'clip':media,'source_token':token(row,media)}

def versioned_bytes(conn,id,version_id):
    row=conn.execute("""SELECT v.content,i.version_id FROM video v JOIN video_identity i
        ON v.experience_id=i.experience_id WHERE v.experience_id=?""",(id,)).fetchone()
    if row is None: raise HTTPException(404,'Video not found.')
    if version_id is not None and row['version_id']!=version_id:
        raise HTTPException(409,'That video version is no longer available.')
    return row['content']
