import secrets
from fastapi.testclient import TestClient
from app.main import create_app
from app.seed import SEEDS
from pathlib import Path
import xml.etree.ElementTree as ET

def test_summary_is_private_and_counts_only_visible_children(tmp_path,monkeypatch):
    admin=secrets.token_urlsafe(24)
    password=secrets.token_urlsafe(24)
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',admin)
    with TestClient(create_app(tmp_path/'browse.sqlite',household_auth=True)) as c:
        assert c.get('/api/discovery/summary').status_code==401
        assert c.post('/api/admin/login',json={'password':admin}).status_code==200
        for name in ('browse-first','browse-second'):
            assert c.post('/api/admin/households',json={'username':name,'password':password,'adult_confirmed':True}).status_code==201
        c.cookies.clear()
        first=c.post('/api/household/login',json={'username':'browse-first','password':password}).json()
        assert c.put('/api/experiences/cup-kingdom/saved').is_success
        data={'title':'Private variation','description':'A private family variation for testing.',
              'category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,
              'materials':[],'steps':['Choose a safe place.','Take turns gently making a pose.'],
              'safety':'Adult supervision and voluntary participation.','change_note':'Added a new imaginary theme.'}
        child=c.post('/api/experiences/cup-kingdom/remix',json=data).json()['id']
        result=c.get('/api/discovery/summary').json()
        assert result=={'saved_ids':['cup-kingdom'],'reinventions':{'cup-kingdom':1}}
        assert child not in result['reinventions']
        assert c.post('/api/admin/login',json={'password':admin}).status_code==200
        item=next(x for x in c.get('/api/admin/submissions').json() if x['id']==child)
        decision={'action':'approve','version':item['review_version'],'safety_checked':True,'privacy_checked':True,'video_checked':True,
                  'relationship_checked':True,'source_token':item['origin']['source_token']}
        approved=c.post('/api/admin/submissions/'+child+'/decision',json=decision)
        assert approved.status_code==200
        assert c.get('/api/discovery/summary').json()['reinventions']['cup-kingdom']==2
        assert c.put('/api/experiences/'+child+'/saved').is_success
        assert c.post('/api/admin/submissions/'+child+'/decision',json={'action':'unpublish','version':approved.json()['review_version'],'reason':'Hide this variation.'}).status_code==200
        assert c.get('/api/discovery/summary').json()==result
        c.cookies.clear()
        second=c.post('/api/household/login',json={'username':'browse-second','password':password}).json()
        assert first['id']!=second['id']
        assert c.get('/api/discovery/summary').json()=={'saved_ids':[],'reinventions':{'cup-kingdom':1}}
        assert c.get('/api/discovery/summary',headers={'X-Household-Context':first['id']}).status_code==409

def test_editorial_illustrations_are_local_distinct_and_safe():
    root=Path(__file__).parents[1]/'app'/'static'/'art'
    contents=set()
    for seed in SEEDS:
        path=root/(seed['id']+'.svg')
        raw=path.read_bytes()
        doc=ET.fromstring(raw)
        assert doc.tag=='{http://www.w3.org/2000/svg}svg'
        assert raw not in contents
        contents.add(raw)
        for node in doc.iter():
            assert node.tag.split('}')[-1] not in ('script','foreignObject','image','a')
            for name,value in node.attrib.items():
                assert not name.lower().startswith('on')
                if name.split('}')[-1]=='href':assert value.startswith('#')
    assert len(contents)==50

def test_summary_in_legacy_mode_and_module_asset(tmp_path):
    with TestClient(create_app(tmp_path/'legacy-browse.sqlite',household_auth=False)) as c:
        assert c.get('/api/discovery/summary').json()=={'saved_ids':[],'reinventions':{'cup-kingdom':1}}
        assert c.put('/api/experiences/cup-kingdom/saved').is_success
        assert c.get('/api/discovery/summary').json()['saved_ids']==['cup-kingdom']
        response=c.get('/static/browse.mjs')
        assert response.status_code==200
        assert 'javascript' in response.headers['content-type']
