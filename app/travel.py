"""Consent-based, renewable handoffs between adult households on one installation."""
import hashlib
import json
import secrets
import time
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from . import origin, ownership, homecoming

SCHEMA = """
CREATE TABLE IF NOT EXISTS journey (
 id TEXT PRIMARY KEY,
 root TEXT UNIQUE NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 tip TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 digest TEXT UNIQUE, expires INTEGER,
 receiver TEXT REFERENCES household(id),
 pending TEXT UNIQUE REFERENCES experience(id) ON DELETE SET NULL,
 revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS journey_stop (
 journey_id TEXT REFERENCES journey(id) ON DELETE CASCADE,
 position INTEGER NOT NULL, experience_id TEXT UNIQUE NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL REFERENCES household(id),
 PRIMARY KEY(journey_id,position), UNIQUE(journey_id,household_id)
);
CREATE TABLE IF NOT EXISTS passport_country (
 experience_id TEXT PRIMARY KEY REFERENCES journey_stop(experience_id) ON DELETE CASCADE,
 country TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS journey_participant ON journey_stop(household_id,journey_id);
-- One opt-in acknowledgement per approved version. Never copy a journal entry.
CREATE TABLE IF NOT EXISTS journey_play_ack (
 experience_id TEXT PRIMARY KEY REFERENCES journey_stop(experience_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS journey_draft (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL, draft_id TEXT NOT NULL,
 UNIQUE(household_id,draft_id),
 FOREIGN KEY(household_id,draft_id) REFERENCES creation_draft(household_id,id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS journey_handoff (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 steward TEXT NOT NULL REFERENCES household(id),
 started_at INTEGER NOT NULL,
 legacy_start INTEGER NOT NULL DEFAULT 0 CHECK(legacy_start IN (0,1)),
 deadline INTEGER NOT NULL,
 renewed INTEGER NOT NULL DEFAULT 0 CHECK(renewed IN (0,1))
);
CREATE INDEX IF NOT EXISTS journey_steward ON journey_handoff(steward,journey_id);
CREATE TABLE IF NOT EXISTS journey_courier (
 journey_id TEXT NOT NULL REFERENCES journey(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL REFERENCES household(id),
 PRIMARY KEY(journey_id,household_id)
);
CREATE INDEX IF NOT EXISTS journey_courier_actor ON journey_courier(household_id,journey_id);
"""
TURN_SECONDS=14*86400
INVITE_SECONDS=7*86400
PAGE_SIZE=25


def now():
    return int(time.time())


def initialize(c):
    # Existing journeys have no recorded start or acceptance time. Start tracking
    # now, giving all existing receivers a full grace period, without fake dates.
    stamp=now()
    c.execute("""INSERT OR IGNORE INTO journey_handoff
        (journey_id,steward,started_at,legacy_start,deadline)
        SELECT j.id,s.household_id,?,1,? FROM journey j
        JOIN journey_stop s ON s.journey_id=j.id AND s.experience_id=j.tip""",
              (stamp,stamp+TURN_SECONDS))


class Invitation(BaseModel):
    model_config=ConfigDict(extra='forbid')
    code: str=Field(min_length=1,max_length=80)


class Action(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision: int=Field(strict=True,ge=0,le=2**53-1)


PARTICIPATING = """(j.receiver=? OR h.steward=? OR j.id IN
 (SELECT journey_id FROM journey_stop WHERE household_id=?) OR j.id IN
 (SELECT journey_id FROM journey_courier WHERE household_id=?))"""
JOIN = " FROM journey j JOIN journey_handoff h ON h.journey_id=j.id "
SELECT = """SELECT j.*,h.steward,h.started_at,h.legacy_start,h.deadline,h.renewed,
 (SELECT household_id FROM journey_stop WHERE journey_id=j.id AND position=0) AS creator"""


def require_room(c,actor):
    count=c.execute("SELECT count(*)"+JOIN+"WHERE "+PARTICIPATING,(actor,)*4).fetchone()[0]
    if count>=20:
        raise HTTPException(429,'Your household has reached the 20 journey pilot limit.')


def route(c,key):
    return c.execute(SELECT+JOIN+'WHERE j.id=?',(str(key),)).fetchone()


def unavailable():
    raise HTTPException(404,'This journey or invitation is unavailable.')


def verify(c,row):
    if not row or not origin.visible(c,row['tip']):
        unavailable()


def set_steward(c,key,actor):
    c.execute('UPDATE journey_handoff SET steward=?,deadline=?,renewed=0 WHERE journey_id=?',
              (actor,now()+TURN_SECONDS,key))


def issue(c,key):
    code=secrets.token_urlsafe(18)
    deadline=c.execute('SELECT deadline FROM journey_handoff WHERE journey_id=?',(key,)).fetchone()[0]
    expires=min(now()+INVITE_SECONDS,deadline)
    c.execute('UPDATE journey SET digest=?,expires=?,revision=revision+1 WHERE id=?',
              (hashlib.sha256(code.encode()).hexdigest(),expires,key))
    # Issuing another code does not reset stewardship indefinitely.
    return {'code':code,'expires':expires}


def invite(c,code,actor):
    row=c.execute(SELECT+JOIN+'WHERE j.digest=? AND j.expires>? AND h.deadline>?',
                  (hashlib.sha256(code.strip().encode()).hexdigest(),now(),now())).fetchone()
    verify(c,row)
    if row['receiver'] or row['steward']==actor or c.execute(
        """SELECT 1 FROM journey_stop WHERE journey_id=? AND household_id=?
           UNION ALL SELECT 1 FROM journey_courier WHERE journey_id=? AND household_id=?""",
        (row['id'],actor,row['id'],actor)).fetchone():
        unavailable()
    return row


def turns(c,actor):
    rows=c.execute('''SELECT j.id,j.revision,j.tip,d.draft_id FROM journey j
                      JOIN journey_handoff h ON h.journey_id=j.id
                      JOIN visible_experience e ON e.id=j.tip
                      LEFT JOIN journey_draft d ON j.id=d.journey_id
                      WHERE j.receiver=? AND j.pending IS NULL AND h.deadline>?''',(actor,now())).fetchall()
    return [dict(id=r['id'],revision=r['revision'],parent=r['tip'],draft=bool(r['draft_id']),
                 played=played(c,actor,r['tip'])) for r in rows]


def check_turn(c,key,actor,parent):
    row=route(c,key)
    if not row or row['receiver']!=actor or row['pending'] or row['tip']!=parent:
        unavailable()
    verify(c,row)
    if row['deadline']<=now():
        raise HTTPException(409,'Your turn expired. Release it or ask the creator to recover it.')
    if not played(c,actor,parent):
        raise HTTPException(409,'Log a completed play session with the original before reinventing it.')
    return row


def played(c,actor,parent):
    return bool(c.execute("""SELECT 1 FROM play_session WHERE household_id=? AND experience_id=?
                           AND outcome='completed' LIMIT 1""",(actor,parent)).fetchone())


def link(c,key,actor,draft_id,parent):
    check_turn(c,key,actor,parent)
    existing=c.execute('SELECT draft_id FROM journey_draft WHERE journey_id=?',(key,)).fetchone()
    if existing and existing[0]!=draft_id:
        raise HTTPException(409,'A draft already exists for this turn. Resume it in Create.')
    if not existing:
        c.execute('INSERT INTO journey_draft VALUES(?,?,?)',(key,actor,draft_id))


def detach_draft(c,key):
    """Preserve writing, fence stale tabs, remove only the journey association."""
    row=c.execute('''SELECT d.* FROM journey_draft l JOIN creation_draft d
                      ON d.household_id=l.household_id AND d.id=l.draft_id
                      WHERE l.journey_id=?''',(key,)).fetchone()
    if row:
        draft=json.loads(row['payload'])
        version=row['version']+1
        draft.update(journey_id=None,version=version,step=min(draft['step'],3))
        c.execute('''UPDATE creation_draft SET version=?,payload=?,updated=CURRENT_TIMESTAMP
                     WHERE household_id=? AND id=?''',
                  (version,json.dumps(draft,separators=(',',':')),row['household_id'],row['id']))
        c.execute('DELETE FROM draft_trial WHERE household_id=? AND id=?',(row['household_id'],row['id']))
    c.execute('DELETE FROM journey_draft WHERE journey_id=?',(key,))


def submitted(c,key,actor,draft_id,result):
    check_turn(c,key,actor,result['parent_id'])
    if not c.execute('SELECT 1 FROM journey_draft WHERE journey_id=? AND household_id=? AND draft_id=?',
                     (key,actor,draft_id)).fetchone():
        unavailable()
    c.execute('UPDATE journey SET pending=?,revision=revision+1 WHERE id=?',(result['id'],key))


def decision(c,item,action):
    if action=='unpublish':
        # Preserve the existing recursive visibility barrier.
        c.execute('''WITH RECURSIVE branch(id) AS (
                       SELECT ? UNION SELECT e.id FROM experience e JOIN branch b ON e.parent_id=b.id
                     ) UPDATE journey SET digest=NULL,expires=NULL,revision=revision+1
                       WHERE tip IN (SELECT id FROM branch) AND digest IS NOT NULL''',(item['id'],))
    row=c.execute('SELECT * FROM journey WHERE pending=?',(item['id'],)).fetchone()
    if not row:
        return
    if action=='reject':
        c.execute('UPDATE journey SET pending=NULL,revision=revision+1 WHERE id=?',(row['id'],))
        c.execute('UPDATE journey_handoff SET deadline=?,renewed=0 WHERE journey_id=?',
                  (now()+TURN_SECONDS,row['id']))
    if action!='approve':
        return
    actor=row['receiver']
    if not actor or not ownership.owns(c,actor,item['id']) or item['parent_id']!=row['tip']:
        unavailable()
    # The stop and its milestone are committed in the same moderation transaction.
    number=c.execute('SELECT max(position)+1 FROM journey_stop WHERE journey_id=?',(row['id'],)).fetchone()[0]
    c.execute('INSERT INTO journey_stop VALUES(?,?,?,?)',(row['id'],number,item['id'],actor))
    c.execute('UPDATE journey SET tip=?,receiver=NULL,pending=NULL,revision=revision+1 WHERE id=?',
              (item['id'],row['id']))
    set_steward(c,row['id'],actor)
    homecoming.approved(c,row['id'],number,item['id'])


def stops_page(c,key,start,limit=PAGE_SIZE):
    rows=c.execute("""SELECT s.position,s.experience_id,e.payload,e.change_note,p.country FROM journey_stop s LEFT JOIN passport_country p ON p.experience_id=s.experience_id
                      JOIN visible_experience e ON e.id=s.experience_id
                      WHERE s.journey_id=? AND s.position>=? ORDER BY s.position LIMIT ?""",(key,start,limit))
    return [dict(position=r[0],id=r[1],title=json.loads(r[2])['title'],country=r[4],change=r[3] if r[0] else None)
            for r in rows]


def recoverable(row,actor):
    return (actor in (row['creator'],row['steward']) and not row['pending'] and
            (row['deadline']<=now() or (not row['receiver'] and row['digest'] and row['expires']<=now())))


def summary(c,row,actor):
    key=row['id']
    result={'id':key,'revision':row['revision'],'stops':[],'state':'unavailable'}
    if not origin.visible(c,row['tip']):
        return result
    count=c.execute('SELECT count(*) FROM journey_stop WHERE journey_id=?',(key,)).fetchone()[0]
    # Compact list: original and last 24 stops, with explicit gap and page endpoint.
    start=max(1,count-(PAGE_SIZE-1))
    stops=stops_page(c,key,0,1)+stops_page(c,key,start,PAGE_SIZE-1)
    state='waiting'
    expired=row['deadline']<=now()
    if row['receiver']==actor:
        if row['pending']:
            state='submitted'
        elif expired:
            state='expired'
        elif c.execute('SELECT 1 FROM journey_draft WHERE journey_id=?',(key,)).fetchone():
            state='draft'
        else:
            state='reinvent' if played(c,actor,row['tip']) else 'play'
    elif not row['receiver'] and row['steward']==actor:
        state='expired-steward' if expired else 'invited' if row['digest'] and row['expires']>now() else 'ready'
    acknowledged=bool(c.execute('SELECT 1 FROM journey_play_ack WHERE experience_id=?',(row['tip'],)).fetchone())
    own=c.execute('SELECT experience_id FROM journey_stop WHERE journey_id=? AND household_id=?',(key,actor)).fetchone()
    return result|{'own_stamp':own[0] if own else None,'accepted':bool(row['receiver']),'play_shared':acknowledged,
        'invite_expires':row['expires'] if state=='invited' else None,'state':state,'stops':stops,'reinventions':count-1,'households':count,
        'has_earlier_stops':start>1,'deadline':row['deadline'] if row['receiver']==actor or
         (not row['receiver'] and row['steward']==actor) else None,
        'can_renew':row['receiver']==actor and not expired and not row['pending'] and not row['renewed'],
        'can_recover':bool(recoverable(row,actor)),'is_steward':row['steward']==actor}


COUNTRIES = "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW".split()


class PassportCountry(BaseModel):
    country: str = Field(max_length=2)


def router(store,require):
    api=APIRouter(prefix='/api/household/journeys')

    def adult(actor=Depends(require)):
        if not actor:
            raise HTTPException(401,'Sign in to a household.')
        return actor

    @api.get('/passport-countries')
    def countries(actor=Depends(adult)):
        return COUNTRIES

    @api.put('/{key}/passport/{experience}')
    def country(key:UUID,experience:str,data:PassportCountry,actor=Depends(adult)):
        if data.country and data.country not in COUNTRIES:
            raise HTTPException(422,'Choose a country from the list.')
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            stop=c.execute("""SELECT 1 FROM journey_stop s JOIN visible_experience e ON e.id=s.experience_id
                              WHERE s.journey_id=? AND s.experience_id=? AND s.household_id=?""",
                           (str(key),experience,actor)).fetchone()
            if not stop:unavailable()
            c.execute('DELETE FROM passport_country WHERE experience_id=?',(experience,))
            if data.country:
                c.execute('INSERT INTO passport_country VALUES(?,?)',(experience,data.country))
            return {'country':data.country}

    @api.get('')
    def listing(actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            rows=c.execute(SELECT+JOIN+'WHERE '+PARTICIPATING+' ORDER BY j.rowid DESC',(actor,)*4)
            return [summary(c,r,actor) for r in rows]

    @api.get('/{key}/stops')
    def stops(key:UUID,offset:int=Query(0,ge=0,le=2**31-1),actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            row=c.execute(SELECT+JOIN+'WHERE j.id=? AND '+PARTICIPATING,(str(key),)+(actor,)*4).fetchone()
            verify(c,row)
            page=stops_page(c,str(key),offset)
            count=c.execute('SELECT count(*) FROM journey_stop WHERE journey_id=?',(str(key),)).fetchone()[0]
            return {'stops':page,'next_offset':offset+len(page) if offset+len(page)<count else None}

    @api.post('/start/{source}',status_code=201)
    def start(source:str,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            if not ownership.owns(c,actor,source) or not origin.visible(c,source):
                unavailable()
            if c.execute('SELECT 1 FROM journey_stop WHERE experience_id=?',(source,)).fetchone():
                raise HTTPException(409,'This experience already travels. Open My collection.')
            require_room(c,actor)
            key=str(uuid4())
            c.execute('INSERT INTO journey(id,root,tip) VALUES(?,?,?)',(key,source,source))
            c.execute('INSERT INTO journey_stop VALUES(?,?,?,?)',(key,0,source,actor))
            stamp=now()
            c.execute('INSERT INTO journey_handoff(journey_id,steward,started_at,deadline) VALUES(?,?,?,?)',
                      (key,actor,stamp,stamp+TURN_SECONDS))
            return {'id':key,**issue(c,key)}

    @api.post('/preview')
    def preview(data:Invitation,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            row=invite(c,data.code,actor)
            item=store.decode_visible(origin.visible(c,row['tip']))
            return {k:item[k] for k in ('title','description','steps','safety','minutes','materials','setting','min_players','max_players')}

    @api.post('/accept')
    def accept(data:Invitation,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row=invite(c,data.code,actor)
            require_room(c,actor)
            c.execute('UPDATE journey SET receiver=?,digest=NULL,expires=NULL,revision=revision+1 WHERE id=?',
                      (actor,row['id']))
            c.execute('UPDATE journey_handoff SET deadline=?,renewed=0 WHERE journey_id=?',
                      (now()+TURN_SECONDS,row['id']))
            return summary(c,route(c,row['id']),actor)

    @api.post('/{key}/{action}')
    def change(key:UUID,action:str,data:Action,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            key=str(key)
            row=route(c,key)
            verify(c,row)
            if action in ('release','pass-along','renew','share-play'):
                if row['receiver']!=actor:unavailable()
            elif action=='recover':
                if actor not in (row['creator'],row['steward']):unavailable()
            elif action not in ('pass','withdraw') or row['receiver'] or row['steward']!=actor:
                unavailable()
            if row['revision']!=data.revision:
                raise HTTPException(409,'This journey changed. Reopen My collection.')
            if row['pending']:
                raise HTTPException(409,'This turn is protected while its submission awaits review or revision.')
            if action=='share-play':
                check_turn(c,key,actor,row['tip'])
                c.execute('INSERT OR IGNORE INTO journey_play_ack(experience_id) VALUES(?)',(row['tip'],))
                return {'ok':True}
            if action=='recover':
                if not recoverable(row,actor):
                    raise HTTPException(409,'The current turn or invitation has not expired.')
                detach_draft(c,key)
                set_steward(c,key,actor)
            elif action=='release':
                detach_draft(c,key)
                set_steward(c,key,row['steward'])
            elif action=='renew':
                if row['deadline']<=now() or row['renewed']:
                    raise HTTPException(409,'This turn cannot be renewed.')
                c.execute('UPDATE journey_handoff SET deadline=deadline+?,renewed=1 WHERE journey_id=?',
                          (TURN_SECONDS,key))
                c.execute('UPDATE journey SET revision=revision+1 WHERE id=?',(key,))
                return {'ok':True}
            elif action=='pass-along':
                if row['deadline']<=now():
                    raise HTTPException(409,'Your turn expired. Release it instead.')
                detach_draft(c,key)
                c.execute('INSERT INTO journey_courier VALUES(?,?)',(key,actor))
                set_steward(c,key,actor)
                c.execute('UPDATE journey SET receiver=NULL WHERE id=?',(key,))
                return issue(c,key)
            elif action=='pass':
                if row['deadline']<=now():
                    raise HTTPException(409,'Recover this expired handoff before issuing a code.')
                return issue(c,key)
            # Release, recovery and withdrawal revoke any outstanding code atomically.
            c.execute('UPDATE journey SET receiver=NULL,digest=NULL,expires=NULL,revision=revision+1 WHERE id=?',(key,))
            return {'ok':True}
    return api
