from contextlib import contextmanager
from pathlib import Path
import sqlite3, json, uuid
from .domain import Submission, Remix, Discovery, matches
from .seed import SEEDS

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
class NotFound(Exception): pass

class Store:
    def __init__(self, path: Path): self.path=path
    @contextmanager
    def connection(self):
        conn=sqlite3.connect(self.path, timeout=10)
        conn.row_factory=sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        try:
            with conn: yield conn
        finally: conn.close()
    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.executescript(SCHEMA)
            for s in SEEDS:
                payload=Submission.model_validate({k:v for k,v in s.items() if k not in ('id','parent_id','change_note')})
                c.execute('INSERT OR IGNORE INTO experience(id,parent_id,payload,change_note,status) VALUES(?,?,?,?,?)',(s['id'],s['parent_id'],payload.model_dump_json(),s['change_note'],'editorial'))
    @staticmethod
    def decode(row):
        return dict(id=row['id'],parent_id=row['parent_id'],change_note=row['change_note'],status=row['status'],created_at=row['created_at'],**json.loads(row['payload']))
    def all(self):
        with self.connection() as c:
            return [self.decode(r) for r in c.execute('SELECT * FROM experience ORDER BY created_at,id')]
    def discover(self, query: Discovery):
        return sorted([x for x in self.all() if x['status']=='editorial' and matches(x,query)],key=lambda x:(x['minutes'],x['title'],x['id']))
    def public(self): return [x for x in self.all() if x['status']=='editorial']
    def get_public(self,id):
        with self.connection() as c:
            row=c.execute("SELECT * FROM experience WHERE id=? AND status='editorial'",(id,)).fetchone()
            if not row: raise NotFound()
            return self.decode(row)
    def submit(self, data: Submission, parent_id=None):
        id=str(uuid.uuid4())
        note=data.change_note if isinstance(data,Remix) else None
        payload=data.model_dump_json(exclude={'change_note'})
        with self.connection() as c:
            if parent_id and not c.execute("SELECT 1 FROM experience WHERE id=? AND status='editorial'",(parent_id,)).fetchone(): raise NotFound()
            c.execute('INSERT INTO experience(id,parent_id,payload,change_note,status) VALUES(?,?,?,?,?)',(id,parent_id,payload,note,'pending'))
            return self.decode(c.execute('SELECT * FROM experience WHERE id=?',(id,)).fetchone())
    def lineage(self,id):
        self.get_public(id)
        items={x['id']:x for x in self.public()}
        root=items[id]
        while root['parent_id']: root=items[root['parent_id']]
        found=[root]; queue=[root['id']]
        while queue:
            parent=queue.pop(0)
            children=sorted((x for x in items.values() if x['parent_id']==parent),key=lambda x:x['id'])
            found.extend(children); queue.extend(x['id'] for x in children)
        return found
    def mark(self,id,kind,value=True):
        # table names are selected from internal constants, never request text.
        table={'saved':'saved','completed':'completed'}[kind]
        with self.connection() as c:
            if not c.execute("SELECT 1 FROM experience WHERE id=? AND status='editorial'",(id,)).fetchone(): raise NotFound()
            if value: c.execute(f'INSERT OR IGNORE INTO {table}(experience_id) VALUES(?)',(id,))
            else: c.execute(f'DELETE FROM {table} WHERE experience_id=?',(id,))
        return {'id':id,kind:value}
    def discard(self,id):
        with self.connection() as c:
            result=c.execute("DELETE FROM experience WHERE id=? AND status='pending'",(id,))
            if result.rowcount!=1: raise NotFound()
        return {'id':id,'deleted':True}
    def workshop(self):
        with self.connection() as c:
            return {'saved':[self.decode(r) for r in c.execute('SELECT e.* FROM experience e JOIN saved s ON s.experience_id=e.id ORDER BY e.id')], 'completed':[self.decode(r) for r in c.execute('SELECT e.* FROM experience e JOIN completed s ON s.experience_id=e.id ORDER BY e.id')], 'pending':[self.decode(r) for r in c.execute("SELECT * FROM experience WHERE status='pending' ORDER BY created_at,id")]}
