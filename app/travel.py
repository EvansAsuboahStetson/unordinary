"""Consent-based handoffs between adult households on this installation."""
import hashlib
import json
import secrets
import time
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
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
CREATE INDEX IF NOT EXISTS journey_participant ON journey_stop(household_id,journey_id);
CREATE TABLE IF NOT EXISTS journey_draft (
 journey_id TEXT PRIMARY KEY REFERENCES journey(id) ON DELETE CASCADE,
 household_id TEXT NOT NULL, draft_id TEXT NOT NULL,
 UNIQUE(household_id,draft_id),
 FOREIGN KEY(household_id,draft_id) REFERENCES creation_draft(household_id,id) ON DELETE CASCADE
);
"""
LIMIT=12


class Invitation(BaseModel):
    model_config=ConfigDict(extra='forbid')
    code: str=Field(min_length=1,max_length=80)


class Action(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision: int=Field(strict=True,ge=0,le=2**53-1)


def require_room(c,actor):
    count=c.execute("""SELECT count(*) FROM journey WHERE receiver=? OR id IN
        (SELECT journey_id FROM journey_stop WHERE household_id=?)""",(actor,actor)).fetchone()[0]
    if count>=20:
        raise HTTPException(429,'Your household has reached the 20 journey pilot limit.')


def route(c,key):
    return c.execute('SELECT * FROM journey WHERE id=?',(str(key),)).fetchone()


def unavailable():
    raise HTTPException(404,'This journey or invitation is unavailable.')


def verify(c,row):
    if not row or not origin.visible(c,row['tip']):
        unavailable()


def issue(c,key):
    code=secrets.token_urlsafe(18)
    c.execute('UPDATE journey SET digest=?,expires=?,revision=revision+1 WHERE id=?',
              (hashlib.sha256(code.encode()).hexdigest(),int(time.time())+604800,key))
    return {'code':code}


def invite(c,code,actor):
    row=c.execute('SELECT * FROM journey WHERE digest=? AND expires>?',
                  (hashlib.sha256(code.strip().encode()).hexdigest(),int(time.time()))).fetchone()
    verify(c,row)
    if homecoming.completed(c,row['id']):unavailable()
    if row['receiver'] or c.execute('SELECT 1 FROM journey_stop WHERE journey_id=? AND household_id=?',
                                    (row['id'],actor)).fetchone():
        unavailable()
    return row


def turns(c,actor):
    rows=c.execute('''SELECT j.id,j.tip,d.draft_id FROM journey j
                      JOIN visible_experience e ON e.id=j.tip
                      LEFT JOIN journey_draft d ON j.id=d.journey_id
                      WHERE j.receiver=? AND j.pending IS NULL''',(actor,)).fetchall()
    return [dict(id=r['id'],parent=r['tip'],draft=bool(r['draft_id']),
                 played=played(c,actor,r['tip'])) for r in rows]


def check_turn(c,key,actor,parent):
    row=route(c,key)
    if not row or row['receiver']!=actor or row['pending'] or row['tip']!=parent or homecoming.completed(c,key):
        unavailable()
    verify(c,row)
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


def submitted(c,key,actor,draft_id,result):
    check_turn(c,key,actor,result['parent_id'])
    if not c.execute('SELECT 1 FROM journey_draft WHERE journey_id=? AND household_id=? AND draft_id=?',
                     (key,actor,draft_id)).fetchone():
        unavailable()
    c.execute('UPDATE journey SET pending=?,revision=revision+1 WHERE id=?',(result['id'],key))


def decision(c,item,action):
    if action=='unpublish':
        # Invalidate outstanding invites even when the withdrawn activity is an ancestor.
        c.execute('''WITH RECURSIVE branch(id) AS (
                       SELECT ? UNION SELECT e.id FROM experience e JOIN branch b ON e.parent_id=b.id
                     ) UPDATE journey SET digest=NULL,expires=NULL,revision=revision+1
                       WHERE tip IN (SELECT id FROM branch) AND digest IS NOT NULL''',(item['id'],))
    row=c.execute('SELECT * FROM journey WHERE pending=?',(item['id'],)).fetchone()
    if not row:
        return
    if action=='reject':
        c.execute('UPDATE journey SET pending=NULL,revision=revision+1 WHERE id=?',(row['id'],))
    if action!='approve':
        return
    actor=row['receiver']
    if not actor or not ownership.owns(c,actor,item['id']) or item['parent_id']!=row['tip']:
        unavailable()
    number=c.execute('SELECT count(*) FROM journey_stop WHERE journey_id=?',(row['id'],)).fetchone()[0]
    if number>LIMIT:
        raise HTTPException(409,'Journey complete.')
    c.execute('INSERT INTO journey_stop VALUES(?,?,?,?)',(row['id'],number,item['id'],actor))
    c.execute('UPDATE journey SET tip=?,receiver=NULL,pending=NULL,revision=revision+1 WHERE id=?',
              (item['id'],row['id']))
    if number==LIMIT:homecoming.record(c,row['id'])


def summary(c,row,actor):
    key=row['id']
    result={'id':key,'revision':row['revision'],'stops':[],'state':'unavailable'}
    if not origin.visible(c,row['tip']):
        return result
    stops=c.execute("""SELECT s.experience_id,e.payload,e.change_note FROM journey_stop s
                      JOIN visible_experience e ON e.id=s.experience_id
                      WHERE s.journey_id=? ORDER BY s.position""",(key,))
    result['stops']=[{'id':r[0],'title':json.loads(r[1])['title'],'change':r[2] if i else None}
                     for i,r in enumerate(stops)]
    state='waiting'
    if homecoming.completed(c,key) or len(result['stops'])>LIMIT:
        state='complete'
    elif row['receiver']==actor:
        if row['pending']:
            state='submitted'
        elif c.execute('SELECT 1 FROM journey_draft WHERE journey_id=?',(key,)).fetchone():
            state='draft'
        else:
            state='reinvent' if played(c,actor,row['tip']) else 'play'
    elif not row['receiver'] and ownership.owns(c,actor,row['tip']):
        state='invited' if row['digest'] and row['expires']>time.time() else 'ready'
    return result|{'state':state,'can_return':state in ('ready','invited') and len(result['stops'])>=2}


def router(store,require):
    api=APIRouter(prefix='/api/household/journeys')

    def adult(actor=Depends(require)):
        if not actor:
            raise HTTPException(401,'Sign in to a household.')
        return actor

    @api.get('')
    def listing(actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN')
            rows=c.execute("""SELECT * FROM journey WHERE receiver=? OR id IN
                (SELECT journey_id FROM journey_stop WHERE household_id=?) ORDER BY rowid DESC""",(actor,actor))
            return [summary(c,r,actor) for r in rows]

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
            return summary(c,route(c,row['id']),actor)

    @api.post('/{key}/{action}')
    def change(key:UUID,action:str,data:Action,actor=Depends(adult)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row=route(c,key)
            verify(c,row)
            if action=='release':
                if row['receiver']!=actor:
                    unavailable()
                if row['pending'] or c.execute('SELECT 1 FROM journey_draft WHERE journey_id=?',(str(key),)).fetchone():
                    raise HTTPException(409,'Discard the linked draft or pending submission first.')
            elif action not in ('pass','withdraw','return') or row['receiver'] or not ownership.owns(c,actor,row['tip']):
                unavailable()
            if row['revision']!=data.revision:
                raise HTTPException(409,'This journey changed. Reopen My collection.')
            if homecoming.completed(c,str(key)):
                raise HTTPException(409,'Journey complete.')
            if action=='return':
                if row['pending'] or c.execute('SELECT 1 FROM journey_draft WHERE journey_id=?',(str(key),)).fetchone():
                    raise HTTPException(409,'Finish the current turn before returning this journey.')
                if c.execute('SELECT count(*) FROM journey_stop WHERE journey_id=?',(str(key),)).fetchone()[0]<2:
                    raise HTTPException(409,'An approved reinvention from another household is required before Homecoming.')
                homecoming.record(c,str(key))
                return {'ok':True}
            if action=='pass':
                if summary(c,row,actor)['state']=='complete':
                    raise HTTPException(409,'Journey complete.')
                return issue(c,str(key))
            c.execute('UPDATE journey SET receiver=NULL,digest=NULL,expires=NULL,revision=revision+1 WHERE id=?',
                      (str(key),))
            return {'ok':True}
    return api
