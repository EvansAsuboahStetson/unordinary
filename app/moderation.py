"""Local moderation lifecycle. Published visibility is derived, never client-controlled."""
import re
from typing import Annotated, Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from .domain import Submission, Remix
from . import origin

SCHEMA = """
CREATE TABLE IF NOT EXISTS review (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 state TEXT NOT NULL CHECK(state IN ('pending','approved','needs_changes','rejected','unpublished')),
 version INTEGER NOT NULL DEFAULT 0 CHECK(version>=0),
 reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS review_event (
 id INTEGER PRIMARY KEY, experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 actor TEXT NOT NULL CHECK(actor IN ('admin','creator')),
 action TEXT NOT NULL, reason TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS review_event_experience ON review_event(experience_id,id);
CREATE VIEW IF NOT EXISTS visible_experience AS
WITH RECURSIVE visible(id) AS (
 SELECT e.id FROM experience e LEFT JOIN review r ON r.experience_id=e.id
 WHERE e.parent_id IS NULL AND (e.status='editorial' OR r.state='approved')
 UNION ALL
 SELECT e.id FROM experience e JOIN visible v ON e.parent_id=v.id
 LEFT JOIN review r ON r.experience_id=e.id
 WHERE e.status='editorial' OR r.state='approved'
)
SELECT e.* FROM experience e JOIN visible v ON e.id=v.id;
"""

Reason = Annotated[str, StringConstraints(strip_whitespace=True,max_length=600)]
Version = Annotated[int, Field(strict=True,ge=0)]

class Decision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action: Literal['approve','request_changes','reject','unpublish']
    version: Version
    reason: Reason = ''
    safety_checked: bool = False
    privacy_checked: bool = False
    video_checked: bool = False
    relationship_checked: bool = False
    source_token: Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{64}

class Revision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version: Version
    experience: Submission | Remix

def initialize(conn):
    conn.executescript(SCHEMA)

def state(conn,id):
    row=conn.execute("""
        SELECT e.*,coalesce(r.state,'pending') AS review_state,
        coalesce(r.version,0) AS review_version,coalesce(r.reason,'') AS review_reason
        FROM experience e LEFT JOIN review r ON r.experience_id=e.id
        WHERE e.id=? AND e.status='pending'
    """,(id,)).fetchone()
    if row is None: raise HTTPException(404,'Submission not found.')
    return row

def local_info(conn,row):
    return dict(review_status=row['review_state'],review_version=row['review_version'],
                review_reason=row['review_reason'],published=bool(conn.execute(
                    'SELECT 1 FROM visible_experience WHERE id=?',(row['id'],)).fetchone()))

def write_state(conn,id,new_state,reason,version):
    conn.execute("""INSERT INTO review(experience_id,state,reason,version) VALUES(?,?,?,?)
        ON CONFLICT(experience_id) DO UPDATE SET state=excluded.state,reason=excluded.reason,version=excluded.version""",
        (id,new_state,reason,version))

def log(conn,id,actor,action,reason):
    conn.execute('INSERT INTO review_event(experience_id,actor,action,reason) VALUES(?,?,?,?)',
                 (id,actor,action,reason))

def version_check(row,version):
    if row['review_version']!=version:
        raise HTTPException(409,'This submission changed. Reload and review the latest version.')

def before_video_change(conn,id):
    # Called inside the same write transaction as the media mutation.
    e=conn.execute('SELECT status FROM experience WHERE id=?',(id,)).fetchone()
    if e is None: raise HTTPException(404,'Experience not found.')
    if e['status']=='editorial': return
    row=state(conn,id)
    if row['review_state']=='approved':
        raise HTTPException(409,'An approved demonstration is locked. Unpublish and review it again before changing the clip.')
    if row['review_state']=='rejected':
        raise HTTPException(409,'A rejected submission cannot be changed.')
    write_state(conn,id,row['review_state'],row['review_reason'],row['review_version']+1)

def screening(item):
    # Transparent, non-exhaustive keyword checks; not automated approval or image review.
    text=' '.join([item['title'],item['description'],item['safety'],*item['steps']])
    flags=[]
    if re.search(r'\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|(?:\+?\d[\d(). -]{7,}\d)',text,re.I):
        flags.append('Possible contact information: inspect privacy.')
    if re.search(r'\b(fire|flames?|knives?|blades?|bleach|roads?|traffic|strangers?|chok(?:e|ing))\b',text,re.I):
        flags.append('Safety-related words detected: inspect context and supervision.')
    return flags

def list_submissions(store, limit=50, offset=0):
    with store.connection() as conn:
        conn.execute('BEGIN')
        rows=conn.execute("SELECT id FROM experience WHERE status='pending' ORDER BY created_at DESC,id LIMIT ? OFFSET ?",(limit,offset)).fetchall()
        items=[]
        for entry in rows:
            row=state(conn,entry['id'])
            item=store.decode(row)|local_info(conn,row)
            item['video']=origin.clip(conn,row['id'])
            item['origin']=origin.describe(conn,row,store.decode_visible)
            item['flags']=screening(item)
            item['history']=[dict(event) for event in conn.execute(
                'SELECT actor,action,reason,created_at FROM review_event WHERE experience_id=? ORDER BY id DESC LIMIT 50',(row['id'],))]
            items.append(item)
        return items

def decide(store,id,data):
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=state(conn,id)
        version_check(row,data.version)
        current=row['review_state']
        next_state={'approve':'approved','request_changes':'needs_changes','reject':'rejected','unpublish':'unpublished'}[data.action]
        permitted={'pending':{'approved','needs_changes','rejected'},'approved':{'unpublished'},'needs_changes':{'rejected'},'rejected':set(),'unpublished':{'approved','needs_changes','rejected'}}
        if next_state not in permitted[current]:
            raise HTTPException(409,'This review action is not allowed for the current status.')
        if data.action=='approve':
            if not (data.safety_checked and data.privacy_checked and data.video_checked):
                raise HTTPException(422,'Confirm instructions, safety, privacy and video review before approving.')
            if row['parent_id']:
                source=origin.describe(conn,row,store.decode_visible)
                if source['source'] is None:
                    raise HTTPException(409,'The original activity must be visible before approving a remix.')
                if not data.relationship_checked:
                    raise HTTPException(422,'Compare the source and the remix and confirm their relevance.')
                if data.source_token!=source['source_token']:
                    raise HTTPException(409,'The source activity or video changed. Refresh before approving.')
        elif not data.reason:
            raise HTTPException(422,'Provide a reason for this decision.')
        write_state(conn,id,next_state,data.reason,row['review_version']+1)
        log(conn,id,'admin',data.action,data.reason)
        return local_info(conn,state(conn,id))

def revise(store,id,data):
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=state(conn,id)
        version_check(row,data.version)
        if row['review_state'] not in ('needs_changes','unpublished'):
            raise HTTPException(409,'Only submissions returned for changes or unpublished can be revised.')
        experience=data.experience
        if bool(row['parent_id']) != isinstance(experience,Remix):
            raise HTTPException(422,'A revision cannot change the original ancestry.')
        if isinstance(experience,Remix) and 'source_token' in experience.model_fields_set:
            raise HTTPException(422,'A revision cannot replace the recorded source.')
        note=experience.change_note if isinstance(experience,Remix) else None
        conn.execute('UPDATE experience SET payload=?,change_note=? WHERE id=?',
                     (experience.model_dump_json(exclude={'change_note','source_token'}),note,id))
        write_state(conn,id,'pending','',row['review_version']+1)
        log(conn,id,'creator','resubmit','Revised for review')
        return store.decode(state(conn,id))|local_info(conn,state(conn,id))
)] | None = None

class Revision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version: Version
    experience: Submission | Remix

def initialize(conn):
    conn.executescript(SCHEMA)

def state(conn,id):
    row=conn.execute("""
        SELECT e.*,coalesce(r.state,'pending') AS review_state,
        coalesce(r.version,0) AS review_version,coalesce(r.reason,'') AS review_reason
        FROM experience e LEFT JOIN review r ON r.experience_id=e.id
        WHERE e.id=? AND e.status='pending'
    """,(id,)).fetchone()
    if row is None: raise HTTPException(404,'Submission not found.')
    return row

def local_info(conn,row):
    return dict(review_status=row['review_state'],review_version=row['review_version'],
                review_reason=row['review_reason'],published=bool(conn.execute(
                    'SELECT 1 FROM visible_experience WHERE id=?',(row['id'],)).fetchone()))

def write_state(conn,id,new_state,reason,version):
    conn.execute("""INSERT INTO review(experience_id,state,reason,version) VALUES(?,?,?,?)
        ON CONFLICT(experience_id) DO UPDATE SET state=excluded.state,reason=excluded.reason,version=excluded.version""",
        (id,new_state,reason,version))

def log(conn,id,actor,action,reason):
    conn.execute('INSERT INTO review_event(experience_id,actor,action,reason) VALUES(?,?,?,?)',
                 (id,actor,action,reason))

def version_check(row,version):
    if row['review_version']!=version:
        raise HTTPException(409,'This submission changed. Reload and review the latest version.')

def before_video_change(conn,id):
    # Called inside the same write transaction as the media mutation.
    e=conn.execute('SELECT status FROM experience WHERE id=?',(id,)).fetchone()
    if e is None: raise HTTPException(404,'Experience not found.')
    if e['status']=='editorial': return
    row=state(conn,id)
    if row['review_state']=='approved':
        raise HTTPException(409,'An approved demonstration is locked. Unpublish and review it again before changing the clip.')
    if row['review_state']=='rejected':
        raise HTTPException(409,'A rejected submission cannot be changed.')
    write_state(conn,id,row['review_state'],row['review_reason'],row['review_version']+1)

def screening(item):
    # Transparent, non-exhaustive keyword checks; not automated approval or image review.
    text=' '.join([item['title'],item['description'],item['safety'],*item['steps']])
    flags=[]
    if re.search(r'\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|(?:\+?\d[\d(). -]{7,}\d)',text,re.I):
        flags.append('Possible contact information: inspect privacy.')
    if re.search(r'\b(fire|flames?|knives?|blades?|bleach|roads?|traffic|strangers?|chok(?:e|ing))\b',text,re.I):
        flags.append('Safety-related words detected: inspect context and supervision.')
    return flags

def list_submissions(store, limit=50, offset=0):
    with store.connection() as conn:
        conn.execute('BEGIN')
        rows=conn.execute("SELECT id FROM experience WHERE status='pending' ORDER BY created_at DESC,id LIMIT ? OFFSET ?",(limit,offset)).fetchall()
        items=[]
        for entry in rows:
            row=state(conn,entry['id'])
            item=store.decode(row)|local_info(conn,row)
            clip=conn.execute('SELECT duration,length(content) AS size FROM video WHERE experience_id=?',(row['id'],)).fetchone()
            item['video']=dict(clip) if clip else None
            item['flags']=screening(item)
            item['history']=[dict(event) for event in conn.execute(
                'SELECT actor,action,reason,created_at FROM review_event WHERE experience_id=? ORDER BY id DESC LIMIT 50',(row['id'],))]
            items.append(item)
        return items

def decide(store,id,data):
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=state(conn,id)
        version_check(row,data.version)
        current=row['review_state']
        next_state={'approve':'approved','request_changes':'needs_changes','reject':'rejected','unpublish':'unpublished'}[data.action]
        permitted={'pending':{'approved','needs_changes','rejected'},'approved':{'unpublished'},'needs_changes':{'rejected'},'rejected':set(),'unpublished':{'approved','needs_changes','rejected'}}
        if next_state not in permitted[current]:
            raise HTTPException(409,'This review action is not allowed for the current status.')
        if data.action=='approve':
            if not (data.safety_checked and data.privacy_checked and data.video_checked):
                raise HTTPException(422,'Confirm instructions, safety, privacy and video review before approving.')
            if row['parent_id'] and not conn.execute('SELECT 1 FROM visible_experience WHERE id=?',(row['parent_id'],)).fetchone():
                raise HTTPException(409,'The original activity must be visible before approving a remix.')
        elif not data.reason:
            raise HTTPException(422,'Provide a reason for this decision.')
        write_state(conn,id,next_state,data.reason,row['review_version']+1)
        log(conn,id,'admin',data.action,data.reason)
        return local_info(conn,state(conn,id))

def revise(store,id,data):
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=state(conn,id)
        version_check(row,data.version)
        if row['review_state'] not in ('needs_changes','unpublished'):
            raise HTTPException(409,'Only submissions returned for changes or unpublished can be revised.')
        experience=data.experience
        if bool(row['parent_id']) != isinstance(experience,Remix):
            raise HTTPException(422,'A revision cannot change the original ancestry.')
        note=experience.change_note if isinstance(experience,Remix) else None
        conn.execute('UPDATE experience SET payload=?,change_note=? WHERE id=?',
                     (experience.model_dump_json(exclude={'change_note'}),note,id))
        write_state(conn,id,'pending','',row['review_version']+1)
        log(conn,id,'creator','resubmit','Revised for review')
        return store.decode(state(conn,id))|local_info(conn,state(conn,id))
