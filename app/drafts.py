"""Household-only work in progress. Only validated submissions enter moderation."""
import json
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from . import origin, travel
from .domain import Cover, AgeBand, Category, Material, Mood, Remix, Setting, Submission

SCHEMA = """
CREATE TABLE IF NOT EXISTS creation_draft (
 household_id TEXT NOT NULL REFERENCES household(id) ON DELETE CASCADE,
 id TEXT NOT NULL, version INTEGER NOT NULL, payload TEXT NOT NULL,
 updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(household_id,id)
);
CREATE TABLE IF NOT EXISTS draft_trial (
 household_id TEXT NOT NULL, id TEXT NOT NULL,
 reported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 outcome TEXT NOT NULL CHECK(outcome IN ('worked','needs_changes')),
 PRIMARY KEY(household_id,id),
 FOREIGN KEY(household_id,id) REFERENCES creation_draft(household_id,id) ON DELETE CASCADE
);
"""
NumberText = Annotated[str, Field(max_length=32)]
Focus = Literal['rules','materials','objective','setting','difficulty','story']


class Fields(BaseModel):
    cover: Cover = 'auto'
    model_config = ConfigDict(extra='forbid')
    title: str = Field('', max_length=80)
    description: str = Field('', max_length=400)
    category: Category = Category.GAME
    setting: Setting = Setting.EITHER
    mood: Mood = Mood.PLAYFUL
    minutes: NumberText = '15'
    min_players: NumberText = '2'
    max_players: NumberText = '6'
    materials: list[Material] = Field(default_factory=list, max_length=6)
    steps: str = Field('', max_length=3000)
    safety: str = Field('', max_length=300)
    change_note: str = Field('', max_length=300)
    suitability_age: list[AgeBand] = Field(default_factory=list, max_length=5)
    suitability_prep: NumberText = ''
    suitability_seated: bool = False
    suitability_adaptation: str = Field('', max_length=300)


class Revision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: int = Field(strict=True, ge=0, le=2**53-1)


class Trial(Revision):
    outcome: Literal['worked','needs_changes']


class Draft(Revision):
    journey_id: UUID | None = None
    fields: Fields
    step: int = Field(strict=True, ge=0, le=4)
    parent_id: str | None = Field(None, pattern=r'^[a-z0-9-]{1,80}$')
    source_token: str | None = Field(None, pattern=r'^[a-f0-9]{64}$')
    focus: Focus | None = None

    @model_validator(mode='after')
    def check_source(self):
        if bool(self.parent_id) != bool(self.source_token) or (self.focus and not self.parent_id):
            raise ValueError('Invalid reinvention source')
        return self

    def submission(self):
        f = self.fields
        data = f.model_dump(exclude={'change_note','suitability_age','suitability_prep',
                                     'suitability_seated','suitability_adaptation'})
        data['steps'] = [s.strip() for s in f.steps.splitlines() if s.strip()]
        try:
            for key in ('minutes','min_players','max_players'):
                data[key] = int(data[key])
            if f.suitability_age or f.suitability_prep or f.suitability_seated or f.suitability_adaptation.strip():
                data['suitability'] = dict(age_bands=f.suitability_age, prep_minutes=int(f.suitability_prep),
                                           seated=f.suitability_seated, adaptation=f.suitability_adaptation)
            if self.parent_id:
                return Remix(**data, change_note=f.change_note, source_token=self.source_token)
            return Submission(**data)
        except ValueError:
            raise HTTPException(422, 'Check your idea, setup, play steps and safety notes before submitting.') from None


def check_change(focus, data, source):
    def normalized(value):
        return ''.join(c for c in value.casefold() if c.isalnum())

    changed = {
        'steps': normalized(' '.join(data.steps)) != normalized(' '.join(source['steps'])),
        'description': normalized(data.description) != normalized(source['description']),
        'materials': set(data.materials) != set(source['materials']),
        'setting': data.setting != source['setting'],
        'difficulty': any(getattr(data,k) != source[k] for k in ('minutes','min_players','max_players')),
    }
    matches = {'rules': changed['steps'], 'materials': changed['materials'],
               'setting': changed['setting'], 'difficulty': changed['difficulty'] or changed['steps'],
               'objective': changed['description'] or changed['steps'],
               'story': changed['description'] or changed['steps']}
    if not matches.get(focus):
        raise HTTPException(422, 'Make a change that matches your chosen focus before submitting.')


def router(store, require):
    api = APIRouter(prefix='/api/household/drafts')

    def owner(actor=Depends(require)):
        if not actor:
            raise HTTPException(401, 'Sign in to save private drafts.')
        return actor

    def current(c, actor, key, version):
        row = c.execute('SELECT * FROM creation_draft WHERE household_id=? AND id=?',
                        (actor,str(key))).fetchone()
        if not row and version:
            raise HTTPException(404, 'Draft unavailable. Reopen Create.')
        if row and row['version'] != version:
            raise HTTPException(409, 'Draft changed in another tab. Reopen Create for the latest version.')
        return Draft.model_validate_json(row['payload']) if row else None

    def validated(c, actor, draft):
        if not draft:
            raise HTTPException(404,'Draft unavailable.')
        if draft.journey_id:
            travel.check_turn(c,str(draft.journey_id),actor,draft.parent_id)
        data = draft.submission()
        if draft.parent_id:
            row = origin.visible(c,draft.parent_id)
            if not row or origin.token(row,origin.clip(c,draft.parent_id,actor)) != draft.source_token:
                raise HTTPException(409,'The original activity or video changed. Reopen Create.')
            check_change(draft.focus,data,store.decode_visible(row))
        return data

    @api.get('')
    def listing(actor=Depends(owner)):
        with store.connection() as c:
            rows = c.execute('''SELECT d.*,t.outcome FROM creation_draft d
                                LEFT JOIN draft_trial t USING(household_id,id)
                                WHERE d.household_id=? ORDER BY d.updated DESC,d.id''',(actor,))
            return [json.loads(r['payload']) | {'id':r['id'],'version':r['version'],'trial':r['outcome']} for r in rows]

    @api.put('/{key}')
    def save(key: UUID, draft: Draft, actor=Depends(owner)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            old = current(c, actor, key, draft.version)
            if old and old.journey_id != draft.journey_id:
                raise HTTPException(409,'A draft cannot switch journeys.')
            if old and (old.parent_id,old.source_token) != (draft.parent_id,draft.source_token):
                raise HTTPException(409, 'Start a new idea to change the source.')
            if not old:
                if c.execute('SELECT count(*) FROM creation_draft WHERE household_id=?',(actor,)).fetchone()[0]>=20:
                    raise HTTPException(429, 'You have 20 drafts. Discard one before starting another.')
                if draft.parent_id:
                    row = origin.visible(c,draft.parent_id)
                    if not row or origin.token(row,origin.clip(c,draft.parent_id,actor)) != draft.source_token:
                        raise HTTPException(409,'Source unavailable or changed. Reopen the experience.')
            if old and (old.fields != draft.fields or old.focus != draft.focus):
                c.execute('DELETE FROM draft_trial WHERE household_id=? AND id=?',(actor,str(key)))
            draft.version += 1
            c.execute("""INSERT INTO creation_draft(household_id,id,version,payload) VALUES(?,?,?,?)
                         ON CONFLICT(household_id,id) DO UPDATE SET version=excluded.version,
                         payload=excluded.payload,updated=CURRENT_TIMESTAMP""",
                      (actor,str(key),draft.version,draft.model_dump_json()))
            if draft.journey_id:
                travel.link(c,str(draft.journey_id),actor,str(key),draft.parent_id)
            return {'version':draft.version}

    @api.delete('/{key}')
    def discard(key: UUID, version: int = Query(ge=1,le=2**53-1), actor=Depends(owner)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            current(c,actor,key,version)
            c.execute('DELETE FROM creation_draft WHERE household_id=? AND id=?',(actor,str(key)))
            return {'discarded':True}

    @api.post('/{key}/trial')
    def trial(key: UUID, report: Trial, actor=Depends(owner)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            draft = current(c,actor,key,report.version)
            validated(c,actor,draft)
            draft.version += 1
            draft.step = 4 if report.outcome=='worked' else 3
            c.execute('''UPDATE creation_draft SET version=?,payload=?,updated=CURRENT_TIMESTAMP
                         WHERE household_id=? AND id=?''',
                      (draft.version,draft.model_dump_json(),actor,str(key)))
            c.execute('''INSERT INTO draft_trial(household_id,id,outcome) VALUES(?,?,?)
                         ON CONFLICT(household_id,id) DO UPDATE SET outcome=excluded.outcome,reported_at=CURRENT_TIMESTAMP''',
                      (actor,str(key),report.outcome))
            return {'version':draft.version,'trial':report.outcome}

    @api.post('/{key}/submit',status_code=201)
    def submit(key: UUID, revision: Revision, actor=Depends(owner)):
        with store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            draft = current(c,actor,key,revision.version)
            data = validated(c,actor,draft)
            trial = c.execute('SELECT outcome,reported_at FROM draft_trial WHERE household_id=? AND id=?',
                              (actor,str(key))).fetchone()
            if not trial or trial['outcome']!='worked':
                raise HTTPException(422,'Try this version first and confirm how it went.')
            result = store.insert_submission(c,data,draft.parent_id,actor)
            if draft.journey_id:
                travel.submitted(c,str(draft.journey_id),actor,str(key),result)
            c.execute('INSERT INTO submission_trial(experience_id,focus,reported_at) VALUES(?,?,?)',
                      (result['id'],draft.focus,trial['reported_at']))
            c.execute('DELETE FROM creation_draft WHERE household_id=? AND id=?',(actor,str(key)))
            return result

    return api
