from contextlib import contextmanager
from pathlib import Path
import sqlite3, json, uuid
from . import postgres, privacy
from fastapi import HTTPException
from .domain import Submission, Remix, Discovery, matches
from .seed import SEEDS, EDITORIAL_SUITABILITY
from . import moderation, origin, ownership, drafts, travel, homecoming

SCHEMA = '''
CREATE TABLE IF NOT EXISTS experience (
 id TEXT PRIMARY KEY, parent_id TEXT REFERENCES experience(id),
 payload TEXT NOT NULL, change_note TEXT, status TEXT NOT NULL CHECK(status IN ('editorial','pending')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 CHECK ((parent_id IS NULL AND change_note IS NULL) OR (parent_id IS NOT NULL AND change_note IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS experience_parent ON experience(parent_id);
CREATE TABLE IF NOT EXISTS saved (experience_id TEXT PRIMARY KEY REFERENCES experience(id));
CREATE TABLE IF NOT EXISTS completed (experience_id TEXT PRIMARY KEY REFERENCES experience(id));
'''
MAX_HOUSEHOLD_SUBMISSIONS=200

class NotFound(Exception): pass

class Store:
    def __init__(self, path: Path | str):
        self.is_postgres = isinstance(path, str) and path.startswith(('postgresql://', 'postgres://'))
        self.path = path if self.is_postgres else Path(path)
    @contextmanager
    def connection(self):
        if self.is_postgres:
            with postgres.connection(self.path) as conn:
                yield conn
            return
        conn=sqlite3.connect(self.path, timeout=10)
        conn.row_factory=sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        try:
            with conn: yield conn
        finally: conn.close()
    def initialize(self):
        if self.is_postgres:
            with self.connection() as c:
                postgres.initialize(c)
                travel.initialize(c)
                homecoming.migrate(c)
                privacy.initialize_withdrawals(c)
                self.seed_editorial(c)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.executescript(SCHEMA)
            moderation.initialize(c)
            ownership.initialize(c)
            c.executescript(drafts.SCHEMA)
            c.executescript(travel.SCHEMA)
            c.executescript(homecoming.SCHEMA)
            c.execute('BEGIN IMMEDIATE')
            travel.initialize(c)
            homecoming.migrate(c)
            privacy.initialize_withdrawals(c)
            self.seed_editorial(c)

    @staticmethod
    def seed_editorial(c):
        for s in SEEDS:
            payload=Submission.model_validate({k:v for k,v in s.items() if k not in ('id','parent_id','change_note')})
            c.execute('INSERT OR IGNORE INTO experience(id,parent_id,payload,change_note,status) VALUES(?,?,?,?,?)',(s['id'],s['parent_id'],payload.model_dump_json(exclude_none=True),s['change_note'],'editorial'))
    @staticmethod
    def decode(row):
        payload=json.loads(row['payload'])
        if row['status']=='editorial':payload['suitability']=EDITORIAL_SUITABILITY.get(row['id'])
        else:payload.setdefault('suitability',None)
        return dict(id=row['id'],parent_id=row['parent_id'],change_note=row['change_note'],status=row['status'],created_at=row['created_at'],**payload)
    def decode_visible(self,row):
        item=self.decode(row)
        if item['status']=='pending': item['status']='approved'
        return item
    def all(self):
        with self.connection() as c:
            return [self.decode(r) for r in c.execute('SELECT * FROM experience ORDER BY created_at,id')]
    def discover(self, query: Discovery):
        return sorted([x for x in self.public() if matches(x,query)],key=lambda x:(x['minutes'],x['title'],x['id']))
    def public(self):
        with self.connection() as c:
            return [self.decode_visible(r) for r in c.execute('SELECT * FROM visible_experience ORDER BY created_at,id')]
    def browse_summary(self,actor=None):
        """Private saved IDs and direct child counts from one visibility snapshot."""
        with self.connection() as c:
            c.execute('BEGIN')
            if actor is None:
                rows=c.execute('SELECT e.id FROM visible_experience e JOIN saved s ON s.experience_id=e.id ORDER BY e.id')
            else:
                rows=c.execute('SELECT e.id FROM visible_experience e JOIN household_saved s ON s.experience_id=e.id WHERE s.household_id=? ORDER BY e.id',(actor,))
            saved=[r['id'] for r in rows]
            counts={r['parent_id']:r['n'] for r in c.execute('SELECT parent_id,count(*) AS n FROM visible_experience WHERE parent_id IS NOT NULL GROUP BY parent_id')}
            return {'saved_ids':saved,'reinventions':counts}
    def get_public(self,id):
        with self.connection() as c:
            row=c.execute('SELECT * FROM visible_experience WHERE id=?',(id,)).fetchone()
            if not row: raise NotFound()
            return self.decode_visible(row)
    def submit(self, data: Submission, parent_id=None, actor=None):
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            return self.insert_submission(c,data,parent_id,actor)

    def insert_submission(self,c,data,parent_id,actor):
        """Caller holds the write transaction, including any draft removal."""
        id=str(uuid.uuid4())
        note=data.change_note if isinstance(data,Remix) else None
        payload=data.model_dump_json(exclude={'change_note','source_token'})
        if parent_id and not c.execute('SELECT 1 FROM visible_experience WHERE id=?',(parent_id,)).fetchone(): raise NotFound()
        if actor is not None and c.execute('SELECT count(*) FROM experience_owner WHERE household_id=?',(actor,)).fetchone()[0]>=MAX_HOUSEHOLD_SUBMISSIONS:
            raise HTTPException(429,'This household has reached its local submission limit.')
        c.execute('INSERT INTO experience(id,parent_id,payload,change_note,status) VALUES(?,?,?,?,?)',(id,parent_id,payload,note,'pending'))
        if actor is not None:
            c.execute('INSERT INTO experience_owner VALUES(?,?)',(id,actor))
        if parent_id:
            origin.capture(c,id,parent_id,data.source_token if isinstance(data,Remix) else None,actor)
        moderation.log(c,id,'creator','submit','Submitted for review')
        return self.decode(c.execute('SELECT * FROM experience WHERE id=?',(id,)).fetchone())

    def lineage(self,id):
        items={x['id']:x for x in self.public()}
        if id not in items: raise NotFound()
        root=items[id]
        while root['parent_id']: root=items[root['parent_id']]
        found=[root]; queue=[root['id']]
        while queue:
            parent=queue.pop(0)
            children=sorted((x for x in items.values() if x['parent_id']==parent),key=lambda x:x['id'])
            found.extend(children); queue.extend(x['id'] for x in children)
        return found
    def mark(self,id,kind,value=True,actor=None):
        table={'saved':'saved','completed':'completed'}[kind]
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM visible_experience WHERE id=?',(id,)).fetchone(): raise NotFound()
            if actor is None:
                if value: c.execute(f'INSERT OR IGNORE INTO {table}(experience_id) VALUES(?)',(id,))
                else: c.execute(f'DELETE FROM {table} WHERE experience_id=?',(id,))
            elif value: c.execute(f'INSERT OR IGNORE INTO household_{table}(household_id,experience_id) VALUES(?,?)',(actor,id))
            else: c.execute(f'DELETE FROM household_{table} WHERE household_id=? AND experience_id=?',(actor,id))
        return {'id':id,kind:value}
    def discard(self,id,actor=None):
        from fastapi import HTTPException
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("SELECT e.id,coalesce(r.state,'pending') AS state FROM experience e LEFT JOIN review r ON r.experience_id=e.id WHERE e.id=? AND e.status='pending' AND e.id NOT IN (SELECT experience_id FROM withdrawn_experience)",(id,)).fetchone()
            if not row: raise NotFound()
            ownership.require_owner(c,actor,id)
            if c.execute('SELECT 1 FROM play_session WHERE experience_id=?',(id,)).fetchone():
                raise HTTPException(409,'An activity with recorded play sessions cannot be discarded.')
            if row['state']=='approved' or c.execute('SELECT 1 FROM experience WHERE parent_id=?',(id,)).fetchone():
                raise HTTPException(409,'Cannot discard an approved activity or an activity with remixes.')
            c.execute('DELETE FROM saved WHERE experience_id=?',(id,))
            c.execute('DELETE FROM completed WHERE experience_id=?',(id,))
            c.execute('UPDATE journey SET revision=revision+1 WHERE pending=?',(id,))
            c.execute('DELETE FROM experience WHERE id=?',(id,))
        return {'id':id,'deleted':True}
    def workshop(self,actor=None):
        with self.connection() as c:
            c.execute('BEGIN')
            drafts=[]
            sql="SELECT id FROM experience WHERE status='pending' AND id NOT IN (SELECT experience_id FROM withdrawn_experience) ORDER BY created_at,id" if actor is None else "SELECT e.id FROM experience e JOIN experience_owner o ON o.experience_id=e.id WHERE e.status='pending' AND e.id NOT IN (SELECT experience_id FROM withdrawn_experience) AND o.household_id=? ORDER BY e.created_at,e.id"
            args=() if actor is None else (actor,)
            for r in c.execute(sql,args).fetchall():
                row=moderation.state(c,r['id'])
                drafts.append(self.decode(row)|moderation.local_info(c,row))
            def marks(kind):
                table={'saved':'saved','completed':'completed'}[kind]
                if actor is None:
                    rows=c.execute(f'SELECT e.* FROM visible_experience e JOIN {table} s ON s.experience_id=e.id ORDER BY e.id')
                else:
                    rows=c.execute(f'SELECT e.* FROM visible_experience e JOIN household_{table} s ON s.experience_id=e.id WHERE s.household_id=? ORDER BY e.id',(actor,))
                return [self.decode_visible(r) for r in rows]
            return {**({'turns':travel.turns(c,actor)} if actor else {}),'saved':marks('saved'),'completed':marks('completed'),
                    'pending':[x for x in drafts if x['review_status']!='approved'],
                    'published':[x for x in drafts if x['review_status']=='approved']}
