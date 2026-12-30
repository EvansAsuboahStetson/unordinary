"""Private return receipts. No copied activity text, household IDs or media."""
import json
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException

SCHEMA = """
CREATE TABLE IF NOT EXISTS homecoming (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 returned_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 seen_at TEXT,
 saved_at TEXT
);
"""

def completed(c,key):
    return bool(c.execute('SELECT 1 FROM homecoming WHERE journey_id=?',(key,)).fetchone())

def record(c,key):
    """Caller holds the journey write transaction; all completion paths converge here."""
    inserted=c.execute('INSERT OR IGNORE INTO homecoming(journey_id) VALUES(?)',(key,))
    if inserted.rowcount:
        c.execute('UPDATE journey SET digest=NULL,expires=NULL,revision=revision+1 WHERE id=?',(key,))

def backfill(c,limit):
    # The timestamp is when the return was recorded, not a guessed historical date.
    rows=c.execute('''SELECT j.id FROM journey j
        JOIN journey_stop s ON s.journey_id=j.id
        WHERE j.receiver IS NULL AND j.pending IS NULL
        GROUP BY j.id HAVING count(*)>?''',(limit,)).fetchall()
    for row in rows:record(c,row['id'])

# Root and final visibility are derived, never accepted from the client.
# The recursive visible view also hides any descendants of a withdrawn ancestor.
OWNED = """
SELECT h.*,j.root,j.tip,e.payload AS root_payload,
       (SELECT count(*) FROM journey_stop s WHERE s.journey_id=j.id) AS households
FROM homecoming h JOIN journey j ON j.id=h.journey_id
JOIN journey_stop first ON first.journey_id=j.id AND first.position=0 AND first.experience_id=j.root
JOIN experience_owner owner ON owner.experience_id=j.root AND owner.household_id=first.household_id
JOIN visible_experience e ON e.id=j.root
JOIN visible_experience final ON final.id=j.tip
WHERE first.household_id=?
"""

FIELDS=('id','title','description','category','setting','mood','minutes',
        'min_players','max_players','materials','steps','safety','suitability')

def unavailable():
    raise HTTPException(404,'This Homecoming is unavailable.')

def owned(c,actor,key):
    row=c.execute(OWNED+' AND h.journey_id=?',(actor,str(key))).fetchone()
    if row is None or row['households']<2:unavailable()
    return row

def summary(row):
    return dict(id=row['journey_id'],title=json.loads(row['root_payload'])['title'],
                households=row['households'],reinventions=row['households']-1,
                returned_at=row['returned_at'],unread=row['seen_at'] is None,
                saved=row['saved_at'] is not None)

def detail(c,store,row,actor):
    stops=c.execute('''SELECT e.* FROM journey_stop s JOIN visible_experience e
                        ON e.id=s.experience_id WHERE s.journey_id=? ORDER BY s.position''',
                    (row['journey_id'],)).fetchall()
    if len(stops)!=row['households'] or stops[0]['id']!=row['root'] or stops[-1]['id']!=row['tip']:
        unavailable()
    if any(child['parent_id']!=parent['id'] for parent,child in zip(stops,stops[1:])):
        unavailable()
    def public(record):
        item=store.decode_visible(record)
        return {k:item[k] for k in FIELDS}
    tried=bool(c.execute("""SELECT 1 FROM play_session WHERE household_id=? AND experience_id=?
                            AND outcome='completed' LIMIT 1""",(actor,row['tip'])).fetchone())
    return summary(row)|dict(stops=[dict(id=s['id'],title=json.loads(s['payload'])['title'],
                            change=s['change_note'] if i else None) for i,s in enumerate(stops)],
                            original=public(stops[0]),final=public(stops[-1]),tried_final=tried)

def router(store,require):
    api=APIRouter(prefix='/api/household/homecomings')

    def adult(actor=Depends(require)):
        if not actor:raise HTTPException(401,'Sign in to a household.')
        return actor

    @api.get('')
    def listing(actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            return [summary(row) for row in c.execute(OWNED+' ORDER BY h.returned_at DESC,h.journey_id',(actor,))
                    if row['households']>=2]

    @api.get('/{key}')
    def reveal(key:UUID,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            return detail(c,store,owned(c,actor,key),actor)

    def update(key,actor,operation):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            owned(c,actor,key)
            statements={
                'seen':"UPDATE homecoming SET seen_at=coalesce(seen_at,strftime('%Y-%m-%dT%H:%M:%fZ','now')) WHERE journey_id=?",
                'save':"UPDATE homecoming SET saved_at=coalesce(saved_at,strftime('%Y-%m-%dT%H:%M:%fZ','now')) WHERE journey_id=?",
                'remove':"UPDATE homecoming SET saved_at=NULL WHERE journey_id=?"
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
