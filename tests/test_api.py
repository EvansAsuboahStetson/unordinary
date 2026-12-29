import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.seed import SEEDS
from app.domain import Discovery, matches, Submission

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path/'test.sqlite')) as c: yield c

@pytest.fixture
def submission():
    return {'title':'A new game','description':'A simple indoor game for a family.','category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,'materials':['paper'],'steps':['Draw a friendly creature.','Take turns adding a detail.'],'safety':'Use ordinary paper and adult supervision.'}

def test_seed_validity():
    for s in SEEDS: Submission.model_validate({k:v for k,v in s.items() if k not in ('id','parent_id','change_note')})

def test_catalog_and_lineage(client):
    assert len(client.get('/api/experiences').json())==50
    chain=client.get('/api/experiences/seated-kingdom/lineage').json()
    assert [x['id'] for x in chain]==['cup-kingdom','seated-kingdom']
    assert chain[1]['parent_id']==chain[0]['id']

def test_discover_no_materials(client):
    results=client.post('/api/discover',json={'players':3,'minutes':15,'setting':'indoors','materials':[]}).json()
    assert results and all(not x['materials'] and x['minutes']<=15 and x['setting']!='outdoors' for x in results)
    assert 'cup-kingdom' not in [x['id'] for x in results]

def test_discover_uses_all_constraints(client):
    results=client.post('/api/discover',json={'players':2,'minutes':15,'setting':'outdoors','materials':['cups','soft ball'],'mood':'playful','category':'game'}).json()
    assert {x['id'] for x in results}=={'cup-kingdom','story-circle','slow-motion-museum','pattern-pass'}

def test_discover_empty(client):
    assert client.post('/api/discover',json={'players':20,'minutes':5}).json()==[]

@pytest.mark.parametrize('patch',[{'minutes':0},{'minutes':'10'},{'min_players':10,'max_players':2},{'materials':['unknown']},{'materials':['paper','paper']},{'steps':['too few']},{'title':'  '},{'safety':'short'},{'status':'editorial'},{'parent_id':'fake'},{'category':'unsafe'}])
def test_invalid_submission(client,submission,patch):
    assert client.post('/api/experiences',json=submission|patch).status_code==422

def test_private_submission(client,submission):
    r=client.post('/api/experiences',json=submission); assert r.status_code==201
    x=r.json(); assert x['status']=='pending' and x['parent_id'] is None
    assert client.get('/api/experiences/'+x['id']).status_code==404
    assert x['id'] not in [x['id'] for x in client.get('/api/experiences').json()]
    assert client.get('/api/workshop').json()['pending'][0]['id']==x['id']
    assert client.put('/api/experiences/'+x['id']+'/saved').status_code==404

def test_remix_does_not_modify_original(client,submission):
    before=client.get('/api/experiences/cup-kingdom').json()
    r=client.post('/api/experiences/cup-kingdom/remix',json=submission|{'change_note':'Changed how the game is played.'}); assert r.status_code==201
    x=r.json(); assert x['parent_id']=='cup-kingdom' and x['status']=='pending'
    assert client.get('/api/experiences/cup-kingdom').json()==before
    assert len(client.get('/api/experiences/cup-kingdom/lineage').json())==2
    assert client.post('/api/experiences/'+x['id']+'/remix',json=submission|{'change_note':'Changed the pending version.'}).status_code==404

def test_remix_missing_change_note(client,submission):
    assert client.post('/api/experiences/cup-kingdom/remix',json=submission).status_code==422

def test_idempotent_completion_and_save(client):
    for _ in range(2):
        assert client.put('/api/experiences/cup-kingdom/saved').status_code==200
        assert client.put('/api/experiences/cup-kingdom/completed').status_code==200
    w=client.get('/api/workshop').json();assert len(w['saved'])==len(w['completed'])==1
    for _ in range(2): assert client.delete('/api/experiences/cup-kingdom/saved').status_code==200
    assert client.get('/api/workshop').json()['saved']==[]

def test_unknown_id(client,submission):
    assert client.get('/api/experiences/missing').status_code==404
    assert client.get('/api/experiences/missing/lineage').status_code==404
    assert client.put('/api/experiences/missing/completed').status_code==404
    assert client.post('/api/experiences/missing/remix',json=submission|{'change_note':'Changed the original version.'}).status_code==404

def test_cross_origin_write_rejected(client,submission):
    assert client.post('/api/experiences',json=submission,headers={'Origin':'https://other.example'}).status_code==403
    assert client.post('/api/experiences',json=submission,headers={'Origin':'http://testserver'}).status_code==201

def test_security_headers(client):
    r=client.get('/');assert r.status_code==200
    assert "script-src 'self'" in r.headers['content-security-policy'];assert r.headers['x-content-type-options']=='nosniff'

def test_persistence_and_idempotent_seed(tmp_path,submission):
    path=tmp_path/'db.sqlite'
    with TestClient(create_app(path)) as c:
        c.put('/api/experiences/cup-kingdom/saved');c.post('/api/experiences',json=submission)
    with TestClient(create_app(path)) as c:
        assert len(c.get('/api/experiences').json())==50
        w=c.get('/api/workshop').json();assert len(w['pending'])==len(w['saved'])==1

@pytest.mark.parametrize('players,minutes,materials,expected',[(2,15,['cups','soft ball'],True),(1,15,['cups','soft ball'],False),(2,14,['cups','soft ball'],False),(2,15,['cups'],False),(6,15,['cups','soft ball','paper'],True)])
def test_match_boundaries(players,minutes,materials,expected):
    assert matches(SEEDS[0],Discovery(players=players,minutes=minutes,materials=materials))==expected

def test_discard_pending_only(client, submission):
    item=client.post('/api/experiences',json=submission).json()
    assert client.delete('/api/submissions/'+item['id']).json()=={'id':item['id'],'deleted':True}
    assert client.get('/api/workshop').json()['pending']==[]
    assert client.delete('/api/submissions/'+item['id']).status_code==404
    assert client.delete('/api/submissions/cup-kingdom').status_code==404
    assert client.get('/api/experiences/cup-kingdom').status_code==200

def test_host_restriction(client):
    assert client.get('/api/workshop',headers={'Host':'evil.example'}).status_code==400

def test_static_assets(client):
    for url in ('/','/static/app.js','/static/style.css','/?experience=cup-kingdom'):
        assert client.get(url).status_code==200
    assert client.get('/static/app.js').headers['content-type'].startswith('text/javascript')

def test_concurrent_completion_is_idempotent(client):
    from concurrent.futures import ThreadPoolExecutor
    def complete(_):
        return client.put('/api/experiences/cup-kingdom/completed').status_code
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(complete, range(12)))==[200]*12
    assert len(client.get('/api/workshop').json()['completed'])==1
