import re
from collections import Counter
from fastapi.testclient import TestClient
from app.domain import Submission, Suitability
from app.main import create_app
from app import store
from app.seed import SEEDS, EDITORIAL_SUITABILITY

ORIGINAL_IDS={'cup-kingdom','seated-kingdom','invisible-restaurant','color-safari','story-circle','paper-city','quiet-gallery','memory-minute','cardboard-world'}

def test_catalog_editorial_contract():
    assert len(SEEDS)==50
    assert len({a['id'] for a in SEEDS})==50
    assert len({a['title'].casefold() for a in SEEDS})==50
    assert {a['id'] for a in SEEDS[:9]}==ORIGINAL_IDS
    assert set(EDITORIAL_SUITABILITY)=={a['id'] for a in SEEDS}
    assert Counter(a['category'] for a in SEEDS)=={'game':15,'creative':14,'adventure':12,'tradition':9}
    assert sum(a['mood']=='calm' for a in SEEDS)>=8
    assert sum(not a['materials'] for a in SEEDS)>=15
    assert sum(EDITORIAL_SUITABILITY[a['id']]['seated'] for a in SEEDS)>=15
    assert sum('3-4' in EDITORIAL_SUITABILITY[a['id']]['age_bands'] for a in SEEDS)>=8
    assert sum(a['setting'] in ('outdoors','either') for a in SEEDS)>=8
    assert any(a['min_players']==1 for a in SEEDS)
    for a in SEEDS:
        assert re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',a['id'])
        Submission.model_validate({k:v for k,v in a.items() if k not in ('id','parent_id','change_note')})
        s=Suitability.model_validate(EDITORIAL_SUITABILITY[a['id']])
        assert s.adaptation
        if a['id'] not in ORIGINAL_IDS:
            assert a['parent_id'] is None and a['change_note'] is None
            assert 3<=len(a['steps'])<=5

def test_existing_catalog_upgrade_preserves_rows(tmp_path,monkeypatch):
    db=tmp_path/'upgrade.sqlite'
    monkeypatch.setattr(store,'SEEDS',SEEDS[:9])
    with TestClient(create_app(db,household_auth=False)) as c:
        assert len(c.get('/api/experiences').json())==9
        assert c.put('/api/experiences/cup-kingdom/saved').is_success
        draft=c.post('/api/experiences',json={
            'title':'Private test activity','description':'A private game for the household.',
            'category':'game','setting':'indoors','mood':'playful','minutes':10,
            'min_players':2,'max_players':4,'materials':[],
            'steps':['Choose a clear area.','Take turns making a pose.'],
            'safety':'Use adult supervision and gentle movements.'
        })
        assert draft.status_code==201
        draft_id=draft.json()['id']
    with store.Store(db).connection() as conn:
        before={r['id']:dict(r) for r in conn.execute('SELECT * FROM experience')}
    monkeypatch.setattr(store,'SEEDS',SEEDS)
    for _ in range(2):
        with TestClient(create_app(db,household_auth=False)) as c:
            entries=c.get('/api/experiences').json()
            assert len(entries)==50 and all(x['status']=='editorial' for x in entries)
            assert all(x['suitability'] for x in entries)
            assert draft_id not in {x['id'] for x in entries}
            assert c.get('/api/experiences/'+draft_id).status_code==404
            w=c.get('/api/workshop').json()
            assert w['saved'][0]['id']=='cup-kingdom'
            assert w['pending'][0]['id']==draft_id
            assert [x['id'] for x in c.get('/api/experiences/seated-kingdom/lineage').json()]==['cup-kingdom','seated-kingdom']
        with store.Store(db).connection() as conn:
            after={r['id']:dict(r) for r in conn.execute('SELECT * FROM experience')}
            assert len(after)==51
            assert all(after[id]==row for id,row in before.items())

def test_expanded_catalog_filters_and_detail(tmp_path):
    with TestClient(create_app(tmp_path/'catalog.sqlite',household_auth=False)) as c:
        query={'players':2,'minutes':15,'setting':'indoors','materials':[],
               'age_band':'3-4','max_prep_minutes':0,'seated_only':True}
        result=c.post('/api/discover',json=query).json()
        assert len(result)>=4
        assert any(x['id'] not in ORIGINAL_IDS for x in result)
        assert all(not x['materials'] and x['minutes']<=15 and x['setting']!='outdoors'
                   and x['min_players']<=2<=x['max_players']
                   and x['suitability']['seated'] and '3-4' in x['suitability']['age_bands']
                   and x['suitability']['prep_minutes']==0 for x in result)
        for a in result:
            assert c.get('/api/experiences/'+a['id']).json()==a
        assert c.post('/api/discover',json=query|{'players':20,'minutes':5}).json()==[]


def test_authenticated_upgrade_preserves_journal_preferences_and_video(tmp_path,monkeypatch):
    import secrets
    import uuid
    from app import video
    admin_password=secrets.token_urlsafe(24)
    password=secrets.token_urlsafe(24)
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',admin_password)
    db=tmp_path/'household-upgrade.sqlite'
    credentials={'username':'upgrade-family','password':password}
    preferences={'players':2,'max_minutes':20,'age_bands':['5-8'],'materials':[],'seated_only':True}
    monkeypatch.setattr(store,'SEEDS',SEEDS[:9])
    with TestClient(create_app(db,household_auth=True)) as c:
        assert c.post('/api/admin/login',json={'password':admin_password}).status_code==200
        assert c.post('/api/admin/households',json=credentials|{'adult_confirmed':True}).status_code==201
        c.cookies.clear()
        actor=c.post('/api/household/login',json=credentials).json()['id']
        assert c.put('/api/household/preferences',json=preferences).status_code==200
        saved_preferences=c.get('/api/household/discovery').json()['preferences']
        assert c.put('/api/experiences/cup-kingdom/saved').is_success
        assert c.post('/api/experiences/cup-kingdom/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).status_code==201
        journal=c.get('/api/plays').json()
        # Synthetic bytes exercise persistence, not codec behavior.
        clip=video.save(store.Store(db),'cup-kingdom',2,b'synthetic-clip',actor)['video']
        context=c.get('/api/local/experiences/cup-kingdom/origin').json()
    monkeypatch.setattr(store,'SEEDS',SEEDS)
    with TestClient(create_app(db,household_auth=True)) as c:
        assert c.post('/api/household/login',json=credentials).json()['id']==actor
        assert len(c.get('/api/experiences').json())==50
        discovery=c.get('/api/household/discovery').json()
        assert discovery['preferences']==saved_preferences
        assert 'mirror-makers' in discovery['eligible_ids']
        assert 'cup-kingdom' not in discovery['eligible_ids']
        assert c.get('/api/plays').json()==journal
        assert c.get('/api/workshop').json()['saved'][0]['id']=='cup-kingdom'
        assert c.get('/api/local/experiences/cup-kingdom/origin').json()==context
        assert c.get('/api/local/videos/cup-kingdom').json()['video']==clip
        assert c.get('/api/local/videos/cup-kingdom/content',params={'version_id':clip['version_id']}).content==b'synthetic-clip'
