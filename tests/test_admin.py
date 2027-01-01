import secrets
import subprocess
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.admin import COOKIE, AdminSessions

PASSWORD=secrets.token_urlsafe(24)
DATA={'title':'Paper relay','description':'An easy activity for a supervised family.','category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,'materials':['paper'],'steps':['Choose a clear space.','Take turns passing the paper.'],'safety':'Use adult supervision and a clear space.'}
CHECKS={'safety_checked':True,'privacy_checked':True,'video_checked':True}
HEADERS={'Content-Type':'video/mp4','X-Adult-Confirmation':'yes'}

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',PASSWORD)
    with TestClient(create_app(tmp_path/'review.sqlite')) as c:
        yield c

def sign_in(c):
    response=c.post('/api/admin/login',json={'password':PASSWORD})
    assert response.status_code==200,response.text
    assert 'HttpOnly' in response.headers['set-cookie']
    assert 'SameSite=strict' in response.headers['set-cookie']
    assert 'Path=/api/admin' in response.headers['set-cookie']

def submit(c, data=None, parent=None):
    r=c.post('/api/experiences'+('/'+parent+'/remix' if parent else ''),json=data or DATA)
    assert r.status_code==201,r.text
    return r.json()['id']

def current(c,id):
    return next(x for x in c.get('/api/admin/submissions').json() if x['id']==id)

def decision(c,id,action,version,reason='',checks=None):
    return c.post('/api/admin/submissions/'+id+'/decision',json={'action':action,'version':version,'reason':reason,**(checks or {})})

def approve(c,id):
    item=current(c,id)
    checks=CHECKS|({'relationship_checked':True,'source_token':item['origin']['source_token']} if item['parent_id'] else {})
    r=decision(c,id,'approve',item['review_version'],checks=checks)
    assert r.status_code==200,r.text

def test_admin_disabled_without_config(tmp_path,monkeypatch):
    monkeypatch.delenv('UNORDINARY_ADMIN_PASSWORD',raising=False)
    with TestClient(create_app(tmp_path/'disabled.sqlite')) as c:
        assert c.get('/api/admin/submissions').status_code==503
        assert c.post('/api/admin/login',json={'password':PASSWORD}).status_code==503
        assert c.get('/api/experiences').status_code==200

def test_role_required_and_logout(client):
    id=submit(client)
    assert client.get('/admin').status_code==200
    assert client.get('/api/admin/submissions',headers={'X-Role':'admin'}).status_code==401
    assert decision(client,id,'approve',0,checks=CHECKS).status_code==401
    assert client.get('/api/admin/submissions/'+id+'/video?version=0').status_code==401
    assert client.post('/api/admin/login',json={'password':'wrong'}).status_code==401
    sign_in(client)
    assert client.get('/api/admin/session').json()=={'role':'admin'}
    assert client.post('/api/admin/submissions/'+id+'/decision',json={'action':'approve','version':0,**CHECKS},headers={'Origin':'https://foreign.example'}).status_code==403
    token=client.cookies.get(COOKIE)
    assert client.post('/api/admin/logout').status_code==200
    assert client.get('/api/admin/submissions',headers={'Cookie':COOKIE+'='+token}).status_code==401

def test_login_rate_limit(client):
    for _ in range(5):
        assert client.post('/api/admin/login',json={'password':'wrong'}).status_code==401
    assert client.post('/api/admin/login',json={'password':PASSWORD}).status_code==429

def test_session_expiration(monkeypatch):
    import app.admin as admin
    clock=[100.]
    monkeypatch.setattr(admin.time,'monotonic',lambda:clock[0])
    from starlette.requests import Request
    sessions=AdminSessions(PASSWORD)
    token=sessions.login(PASSWORD)
    req=Request({'type':'http','headers':[(b'cookie',(COOKIE+'='+token).encode())]})
    assert sessions.require(req)=='admin'
    clock[0]+=admin.TTL+1
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:sessions.require(req)
    assert exc.value.status_code==401

def test_approve_requires_review_and_updates_discovery(client):
    id=submit(client)
    assert client.get('/api/experiences/'+id).status_code==404
    sign_in(client)
    assert current(client,id)['review_status']=='pending'
    assert decision(client,id,'approve',0).status_code==422
    approve(client,id)
    item=client.get('/api/experiences/'+id).json()
    assert item['status']=='approved' and 'review_reason' not in item
    assert id in [x['id'] for x in client.post('/api/discover',json={'players':2,'minutes':30,'materials':['paper']}).json()]
    assert client.get('/api/workshop').json()['published'][0]['id']==id
    assert client.get('/api/workshop').json()['pending']==[]
    assert client.put('/api/experiences/'+id+'/saved').status_code==200
    assert client.delete('/api/submissions/'+id).status_code==409
    assert decision(client,id,'reject',0,'Stale decision').status_code==409
    assert current(client,id)['history'][0]['action']=='approve'

def test_request_changes_and_resubmit_same_id(client):
    id=submit(client)
    sign_in(client)
    assert decision(client,id,'request_changes',0).status_code==422
    assert decision(client,id,'request_changes',0,'Explain how to play safely.').status_code==200
    item=client.get('/api/workshop').json()['pending'][0]
    assert item['review_status']=='needs_changes' and 'safely' in item['review_reason']
    revised=DATA|{'title':'Updated paper relay'}
    assert client.put('/api/submissions/'+id,json={'version':0,'experience':revised}).status_code==409
    r=client.put('/api/submissions/'+id,json={'version':1,'experience':revised})
    assert r.status_code==200 and r.json()['id']==id and r.json()['review_status']=='pending'
    assert current(client,id)['title']==revised['title']
    assert client.get('/api/experiences/'+id).status_code==404
    approve(client,id)
    assert [x['action'] for x in current(client,id)['history']]==['approve','checks_confirmed','resubmit','request_changes','submit']

def test_reject_is_hidden_and_cannot_resubmit(client):
    id=submit(client)
    sign_in(client)
    assert decision(client,id,'reject',0,'Unsafe proposed activity.').status_code==200
    assert client.get('/api/experiences/'+id).status_code==404
    assert client.put('/api/submissions/'+id,json={'version':1,'experience':DATA}).status_code==409
    assert decision(client,id,'approve',1,checks=CHECKS).status_code==409

def test_unpublish_hides_descendants_and_saved_entries(client):
    parent=submit(client)
    sign_in(client);approve(client,parent)
    child=submit(client,DATA|{'title':'A paper remix','change_note':'Changed the passing rule.'},parent)
    approve(client,child)
    assert [x['id'] for x in client.get('/api/experiences/'+parent+'/lineage').json()]==[parent,child]
    client.put('/api/experiences/'+child+'/saved')
    assert decision(client,parent,'unpublish',current(client,parent)['review_version'],'Review again.').status_code==200
    assert client.get('/api/experiences/'+parent).status_code==404
    assert client.get('/api/experiences/'+child).status_code==404
    assert client.get('/api/experiences/'+child+'/lineage').status_code==404
    assert client.get('/api/workshop').json()['saved']==[]
    assert current(client,child)['published'] is False
    assert client.delete('/api/submissions/'+parent).status_code==409
    assert client.post('/api/experiences/'+parent+'/remix',json=DATA|{'change_note':'New rule here.'}).status_code==404
    approve(client,parent)
    assert client.get('/api/experiences/'+child).status_code==200

def test_screening_flags_are_advisory(client):
    id=submit(client,DATA|{'description':'A sample contact example@example.com and traffic discussion.'})
    sign_in(client)
    assert len(current(client,id)['flags'])==2
    assert current(client,id)['review_status']=='pending'

def test_media_revision_invalidates_stale_decision_and_approved_clip_locked(client,tmp_path):
    id=submit(client)
    sign_in(client)
    old=current(client,id)['review_version']
    path=tmp_path/'review.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=64x64:r=24','-t','2','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True)
    video=path.read_bytes()
    url='/api/local/videos/'+id
    assert client.put(url,content=video,headers=HEADERS).status_code==200
    version=current(client,id)['review_version']
    assert version>old
    assert decision(client,id,'approve',old,checks=CHECKS).status_code==409
    assert client.get('/api/admin/submissions/'+id+'/video?version='+str(old)).status_code==409
    assert client.get('/api/admin/submissions/'+id+'/video?version='+str(version),headers={'Range':'bytes=0-9'}).status_code==206
    approve(client,id)
    assert client.get(url).json()['editable'] is False
    assert client.put(url,content=video,headers=HEADERS).status_code==409
    assert client.delete(url,headers=HEADERS).status_code==409
    assert decision(client,id,'unpublish',current(client,id)['review_version'],'Replace the demonstration.').status_code==200
    assert client.delete(url,headers=HEADERS).status_code==200


@pytest.fixture
def source_clip(tmp_path):
    path=tmp_path/'source.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=green:s=64x64:r=24','-t','2','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True)
    return path.read_bytes()

def source_context(c,id):
    return c.get('/api/local/experiences/'+id+'/origin').json()

def test_remix_source_version_and_review_guard(client,source_clip):
    parent='cup-kingdom'
    url='/api/local/videos/'+parent
    assert client.put(url,content=source_clip,headers=HEADERS).status_code==200
    source=source_context(client,parent)
    version=source['clip']['version_id']
    id=submit(client,DATA|{'title':'Remix with a source video','change_note':'Use a paper target instead.','source_token':source['source_token']},parent)
    assert client.get('/api/local/experiences/'+id+'/origin').status_code==404
    sign_in(client)
    item=current(client,id)
    origin=item['origin']
    assert origin['source']['id']==parent
    assert origin['status']=='exact_version'
    assert origin['source_video_version_id']==version
    assert 'source_token' not in item
    assert decision(client,id,'approve',item['review_version'],checks=CHECKS).status_code==422
    # Source version access is bound to the actual parent, not an arbitrary video ID.
    endpoint='/api/admin/submissions/'+id+'/source-video'
    assert client.get(endpoint,params={'version_id':version},headers={'Range':'bytes=0-9'}).status_code==206
    old_token=origin['source_token']
    assert client.put(url,content=source_clip,headers=HEADERS).status_code==200
    new_version=source_context(client,parent)['clip']['version_id']
    assert new_version!=version
    assert client.get(endpoint,params={'version_id':version}).status_code==409
    assert client.get(url+'/content',params={'version_id':version}).status_code==409
    assert decision(client,id,'approve',item['review_version'],checks=CHECKS|{'relationship_checked':True,'source_token':old_token}).status_code==409
    now=current(client,id)['origin']
    assert now['status']=='version_unavailable'
    assert now['source_video_version_id']==version
    assert now['clip']['version_id']==new_version
    approve(client,id)
    published=source_context(client,id)
    assert published['origin']['source_video_version_id']==version
    assert published['origin']['status']=='version_unavailable'
    assert client.delete(url,headers=HEADERS).status_code==200
    after=source_context(client,id)['origin']
    assert after['source_video_version_id']==version and after['clip'] is None
    assert client.get(url+'/content',params={'version_id':version}).status_code==404

def test_remix_creation_rejects_stale_source_and_preserves_no_video_status(client,source_clip):
    parent='cup-kingdom'
    context=source_context(client,parent)
    assert context['clip'] is None
    child=submit(client,DATA|{'change_note':'Use a paper target.','source_token':context['source_token']},parent)
    assert client.put('/api/local/videos/'+parent,content=source_clip,headers=HEADERS).status_code==200
    before=len(client.get('/api/workshop').json()['pending'])
    r=client.post('/api/experiences/'+parent+'/remix',json=DATA|{'change_note':'Use a paper target.','source_token':context['source_token']})
    assert r.status_code==409
    assert len(client.get('/api/workshop').json()['pending'])==before
    sign_in(client)
    o=current(client,child)['origin']
    assert o['status']=='no_video_at_creation' and o['source_video_version_id'] is None
    assert o['clip'] is not None

def test_legacy_origin_does_not_claim_current_clip_was_source(client,source_clip):
    assert client.put('/api/local/videos/cup-kingdom',content=source_clip,headers=HEADERS).status_code==200
    origin=source_context(client,'seated-kingdom')['origin']
    assert origin['status']=='legacy' and origin['source_video_version_id'] is None
    assert origin['clip'] is not None

def test_revision_cannot_relink_source(client):
    context=source_context(client,'cup-kingdom')
    id=submit(client,DATA|{'change_note':'Use a different target.'},'cup-kingdom')
    sign_in(client)
    assert decision(client,id,'request_changes',0,'Clarify your change.').status_code==200
    revision={'version':1,'experience':DATA|{'change_note':'Use a new paper target.','source_token':context['source_token']}}
    assert client.put('/api/submissions/'+id,json=revision).status_code==422
    del revision['experience']['source_token']
    assert client.put('/api/submissions/'+id,json=revision).status_code==200

def test_origin_hidden_when_ancestor_unpublished(client):
    parent=submit(client);sign_in(client);approve(client,parent)
    child=submit(client,DATA|{'change_note':'Added a paper target.'},parent)
    approve(client,child)
    assert source_context(client,child)['origin']['source']['id']==parent
    assert decision(client,parent,'unpublish',current(client,parent)['review_version'],'Review again.').status_code==200
    assert client.get('/api/local/experiences/'+child+'/origin').status_code==404
    assert current(client,child)['origin']['status']=='source_hidden'
    assert current(client,child)['origin']['source'] is None

@pytest.mark.sqlite_file
def test_migrates_existing_video_without_inventing_historical_provenance(tmp_path,monkeypatch,source_clip):
    import sqlite3
    db=tmp_path/'old.sqlite'
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',PASSWORD)
    with TestClient(create_app(db)) as c:
        assert c.put('/api/local/videos/cup-kingdom',content=source_clip,headers=HEADERS).status_code==200
        legacy=submit(c,DATA|{'change_note':'Historical remix change.'},'cup-kingdom')
    # Emulate the old schema with existing clip and activity rows.
    with sqlite3.connect(db) as conn:
        conn.execute('DROP TABLE remix_origin')
        conn.execute('DROP TABLE video_identity')
    with TestClient(create_app(db)) as c:
        clip=source_context(c,'cup-kingdom')['clip']
        assert clip['version_id']
        sign_in(c)
        assert current(c,legacy)['origin']['status']=='legacy'
    with TestClient(create_app(db)) as c:
        assert source_context(c,'cup-kingdom')['clip']['version_id']==clip['version_id']


@pytest.mark.parametrize('invalid_token',['bad','a'*63,'a'*65,'g'*64,'a'*64+'\n'])
def test_invalid_source_tokens_rejected(client,invalid_token):
    data=DATA|{'change_note':'Added paper targets.','source_token':invalid_token}
    assert client.post('/api/experiences/cup-kingdom/remix',json=data).status_code==422
    id=submit(client,DATA|{'change_note':'Added paper targets.'},'cup-kingdom')
    sign_in(client)
    result=decision(client,id,'approve',0,checks=CHECKS|{'relationship_checked':True,'source_token':invalid_token})
    assert result.status_code==422
    assert current(client,id)['review_status']=='pending'


def test_change_note_screening_requires_acknowledgement(client):
    key=submit(client,DATA|{'change_note':'Discuss traffic on the paper map.'},'cup-kingdom')
    sign_in(client)
    entry=current(client,key)
    assert entry['flags']
    checks=CHECKS|{'relationship_checked':True,'source_token':entry['origin']['source_token']}
    assert decision(client,key,'approve',0,checks=checks).status_code==422
    assert decision(client,key,'approve',0,checks=checks|{'flags_checked':True}).status_code==200
    assert 'screening flags' in current(client,key)['history'][1]['reason']
