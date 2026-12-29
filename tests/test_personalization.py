import pytest
import secrets
import uuid
from fastapi.testclient import TestClient
from app.main import create_app

ADMIN=secrets.token_urlsafe(24)
PASSWORD=secrets.token_urlsafe(20)
PREF={'age_bands':['5-8','9-12'],'players':3,'max_minutes':20,'setting':'indoors','materials':['cups','soft ball'],'max_prep_minutes':5,'interests':['game'],'seated_only':True}
DATA={'title':'Paper relay','description':'An easy activity for a supervised family.','category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,'materials':['paper'],'steps':['Choose a clear space.','Take turns passing the paper.'],'safety':'Use adult supervision and a clear space.'}

def provision(c,name):
    r=c.post('/api/admin/households',json={'username':name,'password':PASSWORD,'adult_confirmed':True})
    assert r.status_code==201,r.text

def login(c,name):
    c.cookies.clear()
    assert c.post('/api/household/login',json={'username':name,'password':PASSWORD}).status_code==200

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',ADMIN)
    with TestClient(create_app(tmp_path/'discovery.sqlite',household_auth=True)) as c:
        assert c.post('/api/admin/login',json={'password':ADMIN}).status_code==200
        provision(c,'first-family');provision(c,'second-family')
        c.cookies.clear()
        yield c

def test_auth_and_private_preferences(client):
    for method,path,data in [('GET','/api/household/discovery',None),('PUT','/api/household/preferences',PREF),('DELETE','/api/household/preferences',None)]:
        assert client.request(method,path,json=data).status_code==401
    login(client,'first-family')
    neutral=client.get('/api/household/discovery').json()
    assert neutral['preferences'] is None and neutral['mode']=='editorial' and neutral['recommendation']
    r=client.put('/api/household/preferences',json=PREF)
    assert r.status_code==200,r.text
    result=r.json()
    assert result['preferences']==PREF
    assert result['mode']=='personalized'
    assert 'seated-kingdom' in result['eligible_ids']
    assert result['recommendation']['experience']['id'] in result['eligible_ids']
    assert result['recommendation']['experience']['suitability']['seated']
    assert 'cup-kingdom' not in result['eligible_ids']
    assert client.get('/api/household/discovery').json()==result
    login(client,'second-family')
    assert client.get('/api/household/discovery').json()['preferences'] is None
    assert client.put('/api/household/preferences',json=PREF|{'household_id':'first-family'}).status_code==422
    login(client,'first-family')
    assert client.get('/api/household/discovery').json()==result
    assert client.delete('/api/household/preferences').json()['preferences'] is None

def test_no_match_and_validation(client):
    login(client,'first-family')
    impossible=PREF|{'players':20,'max_minutes':5}
    result=client.put('/api/household/preferences',json=impossible).json()
    assert result['recommendation'] is None and result['eligible_ids']==[]
    for patch in [{'age_bands':['5-8','5-8']},{'age_bands':['unknown']},{'players':0},{'max_minutes':121},{'materials':['paper','paper']},{'max_prep_minutes':-1},{'interests':['game','game']}]:
        assert client.put('/api/household/preferences',json=PREF|patch).status_code==422
    assert client.get('/api/household/discovery').json()['preferences']==impossible

def test_suitability_filters_and_unreviewed_metadata(client):
    login(client,'first-family')
    seeds=client.get('/api/experiences').json()
    assert len(seeds)==50 and all(x['suitability'] for x in seeds)
    filtered=client.post('/api/discover',json={'players':3,'minutes':15,'materials':['cups','soft ball'],'age_band':'5-8','max_prep_minutes':5,'seated_only':True}).json()
    assert 'seated-kingdom' in [x['id'] for x in filtered]
    assert 'cup-kingdom' not in [x['id'] for x in filtered]
    assert all(x['suitability']['seated'] and x['suitability']['prep_minutes']<=5 for x in filtered)
    bad={'age_bands':['5-8'],'prep_minutes':3,'seated':True,'adaptation':''}
    assert client.post('/api/experiences',json=DATA|{'suitability':bad}).status_code==422
    r=client.post('/api/experiences',json=DATA|{'suitability':bad|{'adaptation':'Play at a comfortable table.'}})
    assert r.status_code==201,r.text
    id=r.json()['id']
    assert client.get('/api/experiences/'+id).status_code==404
    assert id not in client.get('/api/household/discovery').json()['eligible_ids']
    assert client.post('/api/admin/login',json={'password':ADMIN}).status_code==200
    item=next(x for x in client.get('/api/admin/submissions').json() if x['id']==id)
    assert item['suitability']['seated'] is True

def test_unknown_approved_activity_excluded_from_today_and_suitability_filter(client):
    login(client,'first-family')
    id=client.post('/api/experiences',json=DATA).json()['id']
    assert client.post('/api/admin/login',json={'password':ADMIN}).status_code==200
    r=client.post('/api/admin/submissions/'+id+'/decision',json={'action':'approve','version':0,'safety_checked':True,'privacy_checked':True,'video_checked':True})
    assert r.status_code==200,r.text
    assert client.get('/api/experiences/'+id).json()['suitability'] is None
    base={'players':3,'minutes':15,'materials':['paper']}
    assert id in [x['id'] for x in client.post('/api/discover',json=base).json()]
    assert id not in [x['id'] for x in client.post('/api/discover',json=base|{'age_band':'5-8'}).json()]
    assert id not in client.get('/api/household/discovery').json()['eligible_ids']

def test_preference_persistence_and_completion_rank(tmp_path,monkeypatch):
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',ADMIN)
    db=tmp_path/'persist.sqlite'
    with TestClient(create_app(db,household_auth=True)) as c:
        assert c.post('/api/admin/login',json={'password':ADMIN}).status_code==200
        provision(c,'family')
        login(c,'family')
        pref=PREF|{'seated_only':False,'max_minutes':30}
        result=c.put('/api/household/preferences',json=pref).json()
        first=result['recommendation']['experience']['id']
        assert c.post('/api/experiences/'+first+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).status_code==201
        second=c.get('/api/household/discovery').json()['recommendation']['experience']['id']
        assert first!=second
    with TestClient(create_app(db,household_auth=True)) as c:
        login(c,'family')
        assert c.get('/api/household/discovery').json()['preferences']==pref

def test_legacy_compatibility(tmp_path):
    with TestClient(create_app(tmp_path/'legacy.sqlite',household_auth=False)) as c:
        assert c.get('/api/household/discovery').status_code==403
        assert c.put('/api/household/preferences',json=PREF).status_code==403
        assert c.get('/api/experiences/cup-kingdom').json()['suitability'] is not None


def test_safety_constraints_never_relaxed(client):
    login(client,'first-family')
    for patch in [{'age_bands':['3-4','9-12'],'seated_only':True,'players':20},
                  {'setting':'outdoors','seated_only':True,'players':20},
                  {'max_minutes':5,'players':20},
                  {'players':20,'materials':[]}]:
        r=client.put('/api/household/preferences',json=PREF|patch)
        assert r.status_code==200
        assert r.json()['recommendation'] is None

def test_preferences_cross_origin_rejected(client):
    login(client,'first-family')
    assert client.put('/api/household/preferences',json=PREF,headers={'Origin':'https://foreign.example'}).status_code==403
    assert client.get('/api/household/discovery').json()['preferences'] is None
