"""Creator-private milestones over an immutable prefix of the approved journey."""
import calendar
import json
import time
from datetime import datetime, timezone
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query

SCHEMA = """
-- Kept only as migration source for existing terminal receipts.
CREATE TABLE IF NOT EXISTS homecoming (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 returned_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 seen_at TEXT,
 saved_at TEXT
);
CREATE TABLE IF NOT EXISTS homecoming_event (
 id TEXT PRIMARY KEY,
 journey_id TEXT NOT NULL REFERENCES journey(id) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('legacy','inspired','milestone','anniversary')),
 ordinal INTEGER NOT NULL,
 position INTEGER NOT NULL CHECK(position>0),
 tip TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 seen_at TEXT,
 saved_at TEXT,
 UNIQUE(journey_id,kind,ordinal)
);
CREATE INDEX IF NOT EXISTS homecoming_event_journey ON homecoming_event(journey_id,created_at,id);
"""
PAGE_SIZE=25


def migrate(c):
    c.execute("""CREATE TABLE IF NOT EXISTS first_play_seen (
        household_id TEXT NOT NULL REFERENCES household(id) ON DELETE CASCADE,
        experience_id TEXT NOT NULL REFERENCES journey_play_ack(experience_id) ON DELETE CASCADE,
        PRIMARY KEY(household_id,experience_id)
    )""")
    # Preserve the original receipt ID and its exact position, even after a
    # journey has advanced. Repeated initialization cannot alter this receipt.
    c.execute("""INSERT OR IGNORE INTO homecoming_event
        (id,journey_id,kind,ordinal,position,tip,created_at,seen_at,saved_at)
        SELECT old.journey_id,old.journey_id,'legacy',0,s.position,s.experience_id,
               old.returned_at,old.seen_at,old.saved_at
        FROM homecoming old JOIN journey j ON j.id=old.journey_id
        JOIN journey_stop s ON s.journey_id=j.id AND s.experience_id=j.tip
        WHERE s.position>0""")


def record(c,key,kind,ordinal,position,tip):
    c.execute('''INSERT OR IGNORE INTO homecoming_event(id,journey_id,kind,ordinal,position,tip)
                 VALUES(?,?,?,?,?,?)''',(str(uuid4()),key,kind,ordinal,position,tip))


def approved(c,key,position,tip):
    if position==1:
        record(c,key,'inspired',1,position,tip)
    elif position in (3,10) or position>=25 and position%25==0:
        record(c,key,'milestone',position,position,tip)


def now():
    return int(time.time())


def anniversary_year(started,stamp):
    start=datetime.fromtimestamp(started,timezone.utc)
    today=datetime.fromtimestamp(stamp,timezone.utc)
    years=today.year-start.year
    if years<=0:return 0
    day=min(start.day,calendar.monthrange(today.year,start.month)[1])
    anniversary=start.replace(year=today.year,day=day)
    return max(0,years-int(today<anniversary))


def refresh(c,actor):
    # Only the creator's own bounded set of journeys. No request-driven
    # scan of other households and no notification backlog for missed years.
    rows=c.execute('''SELECT j.id,j.tip,h.started_at,s.position FROM journey j
        JOIN journey_handoff h ON h.journey_id=j.id
        JOIN journey_stop first ON first.journey_id=j.id AND first.position=0
        JOIN experience_owner owner ON owner.experience_id=j.root AND owner.household_id=first.household_id
        JOIN journey_stop s ON s.journey_id=j.id AND s.experience_id=j.tip
        JOIN visible_experience final ON final.id=j.tip
        WHERE first.household_id=? AND s.position>0''',(actor,)).fetchall()
    stamp=now()
    for row in rows:
        years=anniversary_year(row['started_at'],stamp)
        if not years:continue
        previous=c.execute("""SELECT max(ordinal) AS year,max(position) AS position FROM homecoming_event
                             WHERE journey_id=? AND kind='anniversary'""",(row['id'],)).fetchone()
        if (previous['year'] or 0)>=years or (previous['position'] or 0)>=row['position']:
            continue
        record(c,row['id'],'anniversary',years,row['position'],row['tip'])


# Earlier receipts survive later hidden variants; the event's own prefix
# must still be visible. No current-tip visibility condition here.
OWNED = """
SELECT h.*,j.root,e.payload AS root_payload,life.legacy_start
FROM homecoming_event h JOIN journey j ON j.id=h.journey_id
JOIN journey_handoff life ON life.journey_id=j.id
JOIN journey_stop first ON first.journey_id=j.id AND first.position=0 AND first.experience_id=j.root
JOIN experience_owner owner ON owner.experience_id=j.root AND owner.household_id=first.household_id
JOIN visible_experience e ON e.id=j.root
JOIN journey_stop stop ON stop.journey_id=j.id AND stop.position=h.position AND stop.experience_id=h.tip
JOIN visible_experience final ON final.id=h.tip
WHERE first.household_id=?
"""

FIELDS=('id','title','description','category','setting','mood','minutes',
        'min_players','max_players','materials','steps','safety','suitability')


def unavailable():
    raise HTTPException(404,'This Homecoming is unavailable.')


def owned(c,actor,key):
    row=c.execute(OWNED+' AND h.id=?',(actor,str(key))).fetchone()
    if row is None:unavailable()
    return row


def summary(row):
    return dict(id=row['id'],title=json.loads(row['root_payload'])['title'],
                kind=row['kind'],ordinal=row['ordinal'],legacy_start=bool(row['legacy_start']),
                households=row['position']+1,reinventions=row['position'],
                returned_at=row['created_at'],unread=row['seen_at'] is None,
                saved=row['saved_at'] is not None)


def page(c,row,offset):
    stops=c.execute('''SELECT s.position,e.id,e.payload,e.change_note,p.country
                        FROM journey_stop s LEFT JOIN passport_country p ON p.experience_id=s.experience_id JOIN visible_experience e ON e.id=s.experience_id
                        WHERE s.journey_id=? AND s.position BETWEEN ? AND ?
                        ORDER BY s.position LIMIT ?''',
                    (row['journey_id'],offset,row['position'],PAGE_SIZE)).fetchall()
    expected=max(0,min(PAGE_SIZE,row['position']-offset+1))
    if len(stops)!=expected:unavailable()
    return {'stops':[dict(position=s['position'],id=s['id'],title=json.loads(s['payload'])['title'],
                            country=s['country'],change=s['change_note'] if s['position'] else None) for s in stops],
            'next_offset':offset+len(stops) if offset+len(stops)<=row['position'] else None}


def detail(c,store,row,actor):
    def public(id):
        record=c.execute('SELECT * FROM visible_experience WHERE id=?',(id,)).fetchone()
        if record is None:unavailable()
        item=store.decode_visible(record)
        return {k:item[k] for k in FIELDS} | {'cover':item.get('cover','auto')}
    tried=bool(c.execute("""SELECT 1 FROM play_session WHERE household_id=? AND experience_id=?
                            AND outcome='completed' LIMIT 1""",(actor,row['tip'])).fetchone())
    return summary(row)|page(c,row,0)|dict(original=public(row['root']),final=public(row['tip']),tried_final=tried)


# Only the originator can receive the early notice, while the original is still current.
FIRST_PLAY = """SELECT e.id,e.payload FROM journey_stop s
    JOIN journey j ON j.id=s.journey_id AND j.root=s.experience_id AND j.tip=j.root
    JOIN experience_owner o ON o.experience_id=j.root AND o.household_id=s.household_id
    JOIN visible_experience e ON e.id=j.root
    JOIN journey_play_ack a ON a.experience_id=e.id
    JOIN journey_handoff h ON h.journey_id=j.id
    WHERE s.position=0 AND s.household_id=?"""


def router(store,require):
    api=APIRouter(prefix='/api/household/homecomings')

    def adult(actor=Depends(require)):
        if not actor:raise HTTPException(401,'Sign in to a household.')
        return actor

    @api.post('/refresh')
    def refresh_anniversaries(actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            refresh(c,actor)
            played = c.execute(FIRST_PLAY + """
                AND NOT EXISTS (SELECT 1 FROM first_play_seen seen
                    WHERE seen.household_id=s.household_id AND seen.experience_id=e.id)
                ORDER BY h.started_at DESC,j.id LIMIT 1""", (actor,)).fetchone()
            return {'ok':True, 'first_play': {
                'id':played['id'], 'title':json.loads(played['payload'])['title']
            } if played else None}

    @api.post('/first-play/{root}/seen')
    def mark_first_play_seen(root:UUID,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute(FIRST_PLAY+' AND e.id=?',(actor,str(root))).fetchone():
                unavailable()
            c.execute('INSERT OR IGNORE INTO first_play_seen(household_id,experience_id) VALUES(?,?)',
                      (actor,str(root)))
            return {'ok':True}

    @api.get('')
    def listing(offset:int=Query(0,ge=0,le=2**31-1),unread:bool=False,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            where=' AND h.seen_at IS NULL' if unread else ''
            return [summary(row) for row in c.execute(OWNED+where+
                ' ORDER BY h.created_at DESC,h.position DESC,h.id LIMIT ? OFFSET ?',(actor,PAGE_SIZE,offset))]

    @api.get('/{key}')
    def reveal(key:UUID,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            return detail(c,store,owned(c,actor,key),actor)

    @api.get('/{key}/stops')
    def stops(key:UUID,offset:int=Query(0,ge=0,le=2**31-1),actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            return page(c,owned(c,actor,key),offset)

    def update(key,actor,operation):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            owned(c,actor,key)
            statements={
                'seen':"UPDATE homecoming_event SET seen_at=coalesce(seen_at,strftime('%Y-%m-%dT%H:%M:%fZ','now')) WHERE id=?",
                'save':"UPDATE homecoming_event SET saved_at=coalesce(saved_at,strftime('%Y-%m-%dT%H:%M:%fZ','now')) WHERE id=?",
                'remove':"UPDATE homecoming_event SET saved_at=NULL WHERE id=?"
            }
            c.execute(statements[operation],(str(key),))
            return summary(owned(c,actor,key))

    @api.post('/{key}/seen')
    def seen(key:UUID,actor=Depends(adult)):
        return update(key,actor,'seen')

    @api.put('/{key}/keepsake')
    def save(key:UUID,actor=Depends(adult)):
        return update(key,actor,'save')

    @api.delete('/{key}/keepsake')
    def remove(key:UUID,actor=Depends(adult)):
        return update(key,actor,'remove')

    return api
