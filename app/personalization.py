"""Private, deterministic recommendations for the adult-managed local pilot."""
import hashlib
from datetime import datetime, timezone
from typing import Annotated
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .domain import AgeBand, Category, Material, Setting

class Preferences(BaseModel):
    model_config=ConfigDict(extra='forbid')
    age_bands: Annotated[list[AgeBand],Field(max_length=5)]=[]
    players: Annotated[int,Field(strict=True,ge=1,le=20)]
    max_minutes: Annotated[int,Field(strict=True,ge=5,le=120)]
    setting: Setting=Setting.EITHER
    materials: Annotated[list[Material],Field(max_length=6)]=[]
    max_prep_minutes: Annotated[int,Field(strict=True,ge=0,le=60)]=60
    interests: Annotated[list[Category],Field(max_length=4)]=[]
    seated_only: bool=False
    @model_validator(mode='after')
    def unique_choices(self):
        for choices in (self.age_bands,self.materials,self.interests):
            if len(set(choices))!=len(choices): raise ValueError('Choose each option only once')
        return self

def eligible(activity,prefs):
    s=activity.get('suitability')
    if not s: return False
    if prefs is None: return activity['status']=='editorial'
    return (set(prefs.age_bands).issubset(s['age_bands'])
        and activity['min_players']<=prefs.players<=activity['max_players']
        and activity['minutes']+s['prep_minutes']<=prefs.max_minutes
        and (prefs.setting==Setting.EITHER or activity['setting'] in (prefs.setting,Setting.EITHER))
        and set(activity['materials']).issubset(prefs.materials)
        and s['prep_minutes']<=prefs.max_prep_minutes
        and (not prefs.seated_only or s['seated']))

def require_household(actor):
    if actor is None: raise HTTPException(403,'Sign in to a household to personalize discovery.')

def result(conn,store,actor):
    row=conn.execute('SELECT payload FROM household_preferences WHERE household_id=?',(actor,)).fetchone()
    prefs=Preferences.model_validate_json(row['payload']) if row else None
    items=[store.decode_visible(r) for r in conn.execute('SELECT * FROM visible_experience ORDER BY id')]
    candidates=[a for a in items if eligible(a,prefs)]
    counts={r['experience_id']:r['n'] for r in conn.execute("""SELECT experience_id,count(*) AS n FROM play_session
        WHERE household_id=? AND outcome='completed' GROUP BY experience_id""",(actor,))} if prefs else {}
    day=datetime.now(timezone.utc).date().isoformat()
    def rank(x):
        interest=bool(prefs and x['category'] in prefs.interests)
        # Editorial mode intentionally ignores private history: no personalization claim.
        count=counts.get(x['id'],0) if prefs else 0
        tie=hashlib.sha256((day+':'+x['id']).encode()).hexdigest()
        return (not interest,count,tie,x['id'])
    candidates.sort(key=rank)
    suggestion=None
    if candidates:
        a=candidates[0];s=a['suitability']
        if prefs:
            reasons=[f"Fits {prefs.players} players and your {prefs.max_minutes}-minute total time budget.",
                     'Uses only the materials you selected.']
            if prefs.age_bands:reasons.append('Matches all selected suggested age bands.')
            if prefs.seated_only:reasons.append('Includes a seated-play option.')
            if a['category'] in prefs.interests:reasons.append('Matches a preferred activity category.')
            if counts.get(a['id'],0)==0:reasons.append('No completed play sessions for this activity yet.')
        else:reasons=['An editorial suggestion to get started. Add household preferences for a tailored pick.']
        suggestion={'experience':a,'reasons':reasons,'total_minutes':a['minutes']+s['prep_minutes']}
    return {'preferences':prefs.model_dump(mode='json') if prefs else None,'mode':'personalized' if prefs else 'editorial',
            'date_utc':day,'eligible_ids':[a['id'] for a in candidates],'recommendation':suggestion}

def read(store,actor):
    require_household(actor)
    with store.connection() as conn:
        conn.execute('BEGIN')
        return result(conn,store,actor)

def save(store,actor,data):
    require_household(actor)
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if data is None:conn.execute('DELETE FROM household_preferences WHERE household_id=?',(actor,))
        else:conn.execute("""INSERT INTO household_preferences VALUES(?,?)
            ON CONFLICT(household_id) DO UPDATE SET payload=excluded.payload""",(actor,data.model_dump_json()))
        return result(conn,store,actor)
