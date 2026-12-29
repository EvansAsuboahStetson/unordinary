"""Synthetic regressions for the local-pilot hardening boundary."""
import secrets
import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app import security, ownership, video, store

ADMIN=secrets.token_urlsafe(24)
PASSWORD=secrets.token_urlsafe(20)
DATA={'title':'Safety test game','description':'A supervised game with paper targets.','category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,'materials':['paper'],'steps':['Choose a clear space.','Take turns passing paper.'],'safety':'Use adult supervision and a clear space.'}
PREF={'players':3,'max_minutes':20}
BROWSER={'Sec-Fetch-Site':'same-origin','Sec-Fetch-Dest':'empty'}
CHECKS={'safety_checked':True,'privacy_checked':True,'video_checked':True}

@pytest.fixture
def fixture(tmp_path,monkeypatch):
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',ADMIN)
    app=create_app(tmp_path/'security.sqlite',household_auth=True)
    with TestClient(app) as c:
        assert c.post('/api/admin/login',json={'password':ADMIN}).status_code==200
        ids={}
        for name in ('first-family','second-family'):
            r=c.post('/api/admin/households',json={'username':name,'password':PASSWORD,'adult_confirmed':True})
            assert r.status_code==201,r.text
            ids[name]=r.json()['id']
        c.cookies.clear()
        yield c,ids,tmp_path/'security.sqlite'

def login(c,name):
    c.cookies.clear()
    r=c.post('/api/household/login',json={'username':name,'password':PASSWORD})
    assert r.status_code==200,r.text

def test_stale_browser_context_rejected_before_reads_and_writes(fixture):
    c,ids,_=fixture
    login(c,'first-family')
    good=BROWSER|{'X-Household-Context':ids['first-family']}
    assert c.put('/api/household/preferences',json=PREF,headers=good).status_code==200
    assert c.get('/api/workshop',headers=BROWSER).status_code==409
    login(c,'second-family')
    for method,path,body in [
        ('GET','/api/workshop',None),('GET','/api/household/discovery',None),
        ('PUT','/api/household/preferences',PREF),('DELETE','/api/household/preferences',None),
        ('POST','/api/experiences',DATA),('PUT','/api/experiences/cup-kingdom/saved',None),
        ('POST','/api/experiences/cup-kingdom/plays',{'id':str(uuid.uuid4()),'outcome':'completed'}),
        ('GET','/api/local/videos/cup-kingdom',None),
    ]:
        assert c.request(method,path,json=body,headers=good).status_code==409,(method,path)
    assert c.get('/api/household/discovery').json()['preferences'] is None
    assert c.get('/api/workshop').json()['saved']==[]
    assert c.get('/api/plays').json()['stats']['sessions']==0
    assert c.post('/api/household/logout',json={},headers=good).status_code==409
    assert c.get('/api/household/session').json()['household']['id']==ids['second-family']

def test_body_limit_declared_and_chunked(fixture,monkeypatch):
    c,_,_=fixture
    login(c,'first-family')
    monkeypatch.setattr(security,'MAX_BODY',256)
    assert c.post('/api/experiences',content=b'x'*257,headers={'Content-Type':'application/json'}).status_code==413
    assert c.post('/api/experiences',content=iter([b'x'*130,b'y'*130]),headers={'Content-Type':'application/json'}).status_code==413
    assert c.put('/api/household/preferences',json=PREF).status_code==200
    assert c.get('/api/health').status_code==200

def test_validation_does_not_echo_password_or_code(fixture):
    c,_,_=fixture
    secret='example-secret-marker'
    response=c.post('/api/household/login',json={'username':'x','password':secret,'extra':secret})
    assert response.status_code==422
    assert secret not in response.text
    response=c.post('/api/household/reset-password',json={'username':'x','password':'short','code':secret})
    assert response.status_code==422
    assert secret not in response.text

def test_scoped_submission_and_play_quotas(fixture,monkeypatch):
    c,_,_=fixture
    login(c,'first-family')
    monkeypatch.setattr(store,'MAX_HOUSEHOLD_SUBMISSIONS',1)
    monkeypatch.setattr(ownership,'MAX_HOUSEHOLD_PLAYS',1)
    r=c.post('/api/experiences',json=DATA)
    assert r.status_code==201,r.text
    id=r.json()['id']
    assert c.post('/api/experiences',json=DATA).status_code==429
    play={'id':str(uuid.uuid4()),'outcome':'completed'}
    assert c.post('/api/experiences/cup-kingdom/plays',json=play).status_code==201
    assert c.post('/api/experiences/cup-kingdom/plays',json=play).status_code==201
    assert c.post('/api/experiences/cup-kingdom/plays',json=play|{'id':str(uuid.uuid4())}).status_code==429
    assert c.delete('/api/submissions/'+id).status_code==200
    assert c.post('/api/experiences',json=DATA).status_code==201
    login(c,'second-family')
    assert c.post('/api/experiences',json=DATA).status_code==201
    assert c.post('/api/experiences/cup-kingdom/plays',json=play).status_code==201

def test_owner_withdraws_reviewed_clip_and_stale_upload_is_rejected(fixture,monkeypatch):
    c,ids,db=fixture
    login(c,'first-family')
    id=c.post('/api/experiences',json=DATA).json()['id']
    # Synthetic bytes: test storage, authorization and review state, not encoding.
    s=store.Store(db)
    meta=video.save(s,id,2,b'clip',ids['first-family'])
    version=meta['video']['version_id']
    assert c.post('/api/admin/login',json={'password':ADMIN}).status_code==200
    entry=next(x for x in c.get('/api/admin/submissions').json() if x['id']==id)
    r=c.post('/api/admin/submissions/'+id+'/decision',json={'action':'approve','version':entry['review_version'],**CHECKS})
    assert r.status_code==200,r.text
    approved=r.json()['review_version']
    login(c,'second-family')
    assert c.delete('/api/local/videos/'+id,headers={'X-Adult-Confirmation':'yes'}).status_code==404
    login(c,'first-family')
    assert c.get('/api/local/videos/'+id).json()['withdrawable'] is True
    assert c.delete('/api/local/videos/'+id,headers={'X-Adult-Confirmation':'yes'}).status_code==200
    assert c.get('/api/local/videos/'+id+'/content',params={'version_id':version}).status_code==404
    assert c.get('/api/experiences/'+id).status_code==200
    assert c.post('/api/admin/login',json={'password':ADMIN}).status_code==200
    assert c.get('/api/admin/submissions/'+id+'/video',params={'version':approved}).status_code==409
    item=next(x for x in c.get('/api/admin/submissions').json() if x['id']==id)
    assert item['review_status']=='approved' and item['video'] is None
    assert item['history'][0]['action']=='withdraw_video'
    assert c.get('/api/admin/submissions/'+id+'/video',params={'version':item['review_version']}).status_code==404
    # Editable editorial clip changed while an upload was processing.
    login(c,'first-family')
    meta=video.save(s,'cup-kingdom',2,b'first',ids['first-family'])
    from fastapi import HTTPException
    assert c.delete('/api/local/videos/cup-kingdom',headers={'X-Adult-Confirmation':'yes'}).status_code==200
    with pytest.raises(HTTPException) as err:
        video.save(s,'cup-kingdom',2,b'late',ids['first-family'],expected_version=meta['video']['version_id'])
    assert err.value.status_code==409
    assert c.get('/api/local/videos/cup-kingdom').json()['video'] is None

def test_household_video_quota_and_native_playback_context(fixture,monkeypatch):
    c,ids,db=fixture
    s=store.Store(db)
    login(c,'first-family')
    monkeypatch.setattr(video,'MAX_HOUSEHOLD_LIBRARY',8)
    meta=video.save(s,'cup-kingdom',2,b'12345678',ids['first-family'])
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as err:
        video.save(s,'seated-kingdom',2,b'x',ids['first-family'])
    assert err.value.status_code==507
    version=meta['video']['version_id']
    media={'Sec-Fetch-Site':'same-origin','Sec-Fetch-Dest':'video'}
    assert c.get('/api/local/videos/cup-kingdom/content',headers=media).status_code==409
    assert c.get('/api/local/videos/cup-kingdom/content',headers=media,params={'version_id':version}).status_code==200
    login(c,'second-family')
    other=video.save(s,'cup-kingdom',2,b'other',ids['second-family'])
    assert other['video']['version_id']!=version
    assert c.get('/api/local/videos/cup-kingdom/content',headers=media,params={'version_id':version}).status_code==409

def test_login_failure_does_not_block_other_account(fixture):
    c,_,_=fixture
    for _ in range(8):
        assert c.post('/api/household/login',json={'username':'first-family','password':'wrong-password-123'}).status_code==401
    assert c.post('/api/household/login',json={'username':'first-family','password':PASSWORD}).status_code==429
    login(c,'second-family')


def test_upload_generation_prevents_empty_clip_aba(fixture):
    c,ids,db=fixture
    login(c,'first-family')
    actor=ids['first-family']
    s=store.Store(db)
    old,generation=video.upload_snapshot(s,'cup-kingdom',actor)
    assert old['video'] is None
    video.save(s,'cup-kingdom',2,b'other',actor)
    assert c.delete('/api/local/videos/cup-kingdom',headers={'X-Adult-Confirmation':'yes'}).status_code==200
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as err:
        video.save(s,'cup-kingdom',2,b'late',actor,expected_version=None,expected_generation=generation)
    assert err.value.status_code==409
    assert c.get('/api/local/videos/cup-kingdom').json()['video'] is None

def test_media_process_environment_does_not_inherit_credentials(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD','synthetic-test-only')
    monkeypatch.setattr(video.shutil,'which',lambda name:'/usr/bin/'+name)
    captured={}
    def run(args,**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(stdout=b'')
    monkeypatch.setattr(video.subprocess,'run',run)
    video._process(['ffprobe','-version'],1)
    assert 'UNORDINARY_ADMIN_PASSWORD' not in captured['env']
