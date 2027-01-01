import secrets
import sqlite3
import subprocess
import uuid

import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.household import COOKIE

ADMIN=secrets.token_urlsafe(24)
PASSWORD=secrets.token_urlsafe(20)
DATA={'title':'Household relay','description':'A supervised activity with paper targets.','category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,'materials':['paper'],'steps':['Choose a clear space.','Take turns passing the paper.'],'safety':'Use adult supervision and a clear space.'}
HEADERS={'Content-Type':'video/mp4','X-Adult-Confirmation':'yes'}
CHECKS={'safety_checked':True,'privacy_checked':True,'video_checked':True}

@pytest.fixture(scope='module')
def clip(tmp_path_factory):
    path=tmp_path_factory.mktemp('household-video')/'demo.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=64x64:r=24','-t','2','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True)
    return path.read_bytes()

def admin_login(c):
    r=c.post('/api/admin/login',json={'password':ADMIN})
    assert r.status_code==200,r.text

def provision(c,username,claim=False):
    r=c.post('/api/admin/households',json={'username':username,'password':PASSWORD,'adult_confirmed':True,'claim_legacy':claim})
    assert r.status_code==201,r.text
    return r.json()

def login(c,username):
    c.cookies.clear()
    r=c.post('/api/household/login',json={'username':username,'password':PASSWORD})
    assert r.status_code==200,r.text
    assert 'HttpOnly' in r.headers['set-cookie']
    assert 'SameSite=strict' in r.headers['set-cookie']
    return r.json()

def make(c,data=None,parent=None):
    r=c.post('/api/experiences'+('/'+parent+'/remix' if parent else ''),json=data or DATA)
    assert r.status_code==201,r.text
    return r.json()['id']

def review(c,id,action,reason=''):
    entry=next(x for x in c.get('/api/admin/submissions').json() if x['id']==id)
    data={'action':action,'version':entry['review_version'],'reason':reason,**CHECKS}
    if entry['parent_id']:
        data.update(relationship_checked=True,source_token=entry['origin']['source_token'])
    r=c.post('/api/admin/submissions/'+id+'/decision',json=data)
    assert r.status_code==200,r.text

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',ADMIN)
    with TestClient(create_app(tmp_path/'household.sqlite',household_auth=True)) as c:
        yield c

def test_anonymous_requests_cannot_access_private_resources(client):
    assert client.get('/',follow_redirects=False).headers['location']=='/account'
    assert client.get('/account').status_code==200
    assert client.get('/api/household/session').json()=={'enabled':True,'household':None,'video_uploads_enabled':True}
    assert client.get('/api/experiences').status_code==200
    for method,path,body in [
        ('GET','/api/experiences/cup-kingdom/last-note',None),
        ('GET','/api/workshop',None),('GET','/api/plays',None),
        ('GET','/api/local/experiences/cup-kingdom/origin',None),
        ('GET','/api/local/videos/cup-kingdom',None),
        ('GET','/api/local/videos/cup-kingdom/content',None),
        ('PUT','/api/experiences/cup-kingdom/saved',None),
        ('DELETE','/api/experiences/cup-kingdom/saved',None),
        ('PUT','/api/experiences/cup-kingdom/completed',None),
        ('POST','/api/experiences',DATA),
        ('POST','/api/experiences/cup-kingdom/remix',DATA|{'change_note':'Added a new rule.'}),
        ('PUT','/api/submissions/not-owned',{'version':0,'experience':DATA}),
        ('DELETE','/api/submissions/not-owned',None),
        ('POST','/api/experiences/cup-kingdom/plays',{'id':str(uuid.uuid4()),'outcome':'completed'}),
    ]:
        assert client.request(method,path,json=body).status_code==401,(method,path)
    assert client.put('/api/local/videos/cup-kingdom',content=b'x',headers=HEADERS).status_code==401
    assert client.delete('/api/local/videos/cup-kingdom',headers=HEADERS).status_code==401
    assert client.post('/api/admin/households',json={'username':'adult-one','password':PASSWORD,'adult_confirmed':True}).status_code==401

def test_admin_provision_login_logout_and_roles(client):
    admin_login(client)
    assert client.post('/api/admin/households',json={'username':'kid-one','password':PASSWORD,'adult_confirmed':False}).status_code==422
    provision(client,'Adult-One')
    assert client.post('/api/admin/households',json={'username':'adult-one','password':PASSWORD,'adult_confirmed':True}).status_code==409
    account=login(client,'ADULT-ONE')
    assert account['username']=='adult-one'
    assert client.get('/').status_code==200
    assert client.get('/api/admin/submissions').status_code==401
    assert client.get('/api/admin/households').status_code==401
    assert client.post('/api/experiences',json=DATA,headers={'Origin':'https://elsewhere.example'}).status_code==403
    token=client.cookies.get(COOKIE)
    assert client.post('/api/household/logout').status_code==200
    assert client.get('/api/workshop',headers={'Cookie':COOKIE+'='+token}).status_code==401

def test_households_isolated_and_journal_records_distinct_sessions(client,clip):
    admin_login(client)
    provision(client,'family-a');provision(client,'family-b')
    login(client,'family-a')
    draft=make(client)
    assert client.put('/api/local/videos/'+draft,content=clip,headers=HEADERS).status_code==200
    assert client.put('/api/experiences/cup-kingdom/saved').status_code==200
    assert client.put('/api/local/videos/cup-kingdom',content=clip,headers=HEADERS).status_code==200
    version_a=client.get('/api/local/videos/cup-kingdom').json()['video']['version_id']
    play={'id':str(uuid.uuid4()),'outcome':'completed','reflection':'Would play again.'}
    r=client.post('/api/experiences/cup-kingdom/plays',json=play)
    assert r.status_code==201,r.text
    assert client.post('/api/experiences/cup-kingdom/plays',json=play).json()==r.json()
    assert client.post('/api/experiences/cup-kingdom/plays',json=play|{'outcome':'stopped'}).status_code==409
    assert client.post('/api/experiences/cup-kingdom/plays',json={'id':str(uuid.uuid4()),'outcome':'stopped'}).status_code==201
    assert client.get('/api/plays').json()['stats']=={'sessions':2,'completed':1,'completed_days':1}
    assert len(client.get('/api/workshop').json()['completed'])==1
    login(client,'family-b')
    assert client.get('/api/workshop').json()=={'saved':[],'completed':[],'pending':[],'published':[],'turns':[]}
    assert client.get('/api/plays').json()['stats']=={'sessions':0,'completed':0,'completed_days':0}
    assert client.get('/api/local/videos/'+draft).status_code==404
    assert client.get('/api/local/videos/'+draft+'/content').status_code==404
    assert client.put('/api/local/videos/'+draft,content=clip,headers=HEADERS).status_code==404
    assert client.delete('/api/local/videos/'+draft,headers=HEADERS).status_code==404
    assert client.put('/api/submissions/'+draft,json={'version':1,'experience':DATA}).status_code==404
    assert client.delete('/api/submissions/'+draft).status_code==404
    assert client.get('/api/local/videos/cup-kingdom').json()['video'] is None
    assert client.get('/api/local/videos/cup-kingdom/content',params={'version_id':version_a}).status_code==404
    assert client.put('/api/local/videos/cup-kingdom',content=clip,headers=HEADERS).status_code==200
    version_b=client.get('/api/local/videos/cup-kingdom').json()['video']['version_id']
    assert version_b!=version_a
    assert client.delete('/api/local/videos/cup-kingdom',headers=HEADERS).status_code==200
    login(client,'family-a')
    assert client.get('/api/local/videos/cup-kingdom').json()['video']['version_id']==version_a
    assert client.get('/api/workshop').json()['pending'][0]['id']==draft
    assert next(x for x in client.get('/api/plays').json()['entries'] if x['id']==play['id'])['reflection']=='Would play again.'
    admin_login(client)
    review(client,draft,'approve')
    login(client,'family-b')
    assert client.get('/api/experiences/'+draft).status_code==200
    assert client.get('/api/local/experiences/'+draft+'/origin').json()['clip'] is None
    assert client.get('/api/local/videos/'+draft).json()['private_to_other'] is True
    assert client.get('/api/local/videos/'+draft+'/content').status_code==404
    assert client.put('/api/local/videos/'+draft,content=clip,headers=HEADERS).status_code==404
    assert client.get('/api/workshop').json()['published']==[]
    login(client,'family-a')
    assert client.get('/api/local/videos/'+draft+'/content').status_code==200
    assert client.get('/api/workshop').json()['published'][0]['id']==draft

def test_cross_household_remix_does_not_share_private_source_video(client,clip):
    admin_login(client);provision(client,'source-owner');provision(client,'other-family')
    login(client,'source-owner')
    parent=make(client)
    assert client.put('/api/local/videos/'+parent,content=clip,headers=HEADERS).status_code==200
    admin_login(client);review(client,parent,'approve')
    login(client,'other-family')
    context=client.get('/api/local/experiences/'+parent+'/origin').json()
    assert context['clip'] is None
    child=make(client,DATA|{'title':'Adapted game','change_note':'Added a different target.','source_token':context['source_token']},parent)
    admin_login(client)
    entry=next(x for x in client.get('/api/admin/submissions').json() if x['id']==child)
    assert entry['origin']['status']=='no_video_at_creation'
    assert entry['origin']['source_video_version_id'] is None
    review(client,child,'approve')
    login(client,'other-family')
    context=client.get('/api/local/experiences/'+child+'/origin').json()['origin']
    assert context['source']['id']==parent
    assert context['clip'] is None
    assert context['source_video_version_id'] is None

def test_personal_editorial_source_only_available_for_exact_linked_version(client,clip):
    admin_login(client);provision(client,'clip-owner');provision(client,'another-adult')
    login(client,'clip-owner')
    path='/api/local/videos/cup-kingdom'
    assert client.put(path,content=clip,headers=HEADERS).status_code==200
    context=client.get('/api/local/experiences/cup-kingdom/origin').json()
    version=context['clip']['version_id']
    child=make(client,DATA|{'change_note':'Added paper targets.','source_token':context['source_token']},'cup-kingdom')
    admin_login(client)
    endpoint='/api/admin/submissions/'+child+'/source-video'
    assert client.get(endpoint,params={'version_id':version}).status_code==200
    login(client,'clip-owner')
    assert client.put(path,content=clip,headers=HEADERS).status_code==200
    replacement=client.get(path).json()['video']['version_id']
    admin_login(client)
    assert client.get(endpoint,params={'version_id':replacement}).status_code==404
    assert client.get(endpoint,params={'version_id':version}).status_code==404
    review(client,child,'approve')
    login(client,'another-adult')
    source=client.get('/api/local/experiences/'+child+'/origin').json()['origin']
    assert source['status']=='source_private' and source['clip'] is None

@pytest.mark.sqlite_file
def test_legacy_claim_preserves_records_and_does_not_invent_play_dates(tmp_path,monkeypatch,clip):
    db=tmp_path/'legacy.sqlite'
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD',ADMIN)
    with TestClient(create_app(db,household_auth=False)) as c:
        old=make(c)
        assert c.put('/api/experiences/cup-kingdom/saved').status_code==200
        assert c.put('/api/experiences/cup-kingdom/completed').status_code==200
        assert c.put('/api/local/videos/cup-kingdom',content=clip,headers=HEADERS).status_code==200
        version=c.get('/api/local/videos/cup-kingdom').json()['video']['version_id']
        assert c.put('/api/local/videos/'+old,content=clip,headers=HEADERS).status_code==200
    with TestClient(create_app(db,household_auth=True)) as c:
        admin_login(c)
        provision(c,'new-household')
        login(c,'new-household')
        assert c.get('/api/workshop').json()['pending']==[]
        assert c.get('/api/local/videos/'+old+'/content').status_code==404
        admin_login(c)
        provision(c,'original-owner',True)
        assert c.post('/api/admin/households',json={'username':'wrong-owner','password':PASSWORD,'adult_confirmed':True,'claim_legacy':True}).status_code==409
        login(c,'original-owner')
        w=c.get('/api/workshop').json()
        assert w['pending'][0]['id']==old
        assert w['saved'][0]['id']==w['completed'][0]['id']=='cup-kingdom'
        assert c.get('/api/local/videos/cup-kingdom').json()['video']['version_id']==version
        assert c.get('/api/local/videos/'+old+'/content').status_code==200
        assert c.get('/api/plays').json()['stats']['sessions']==0
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT count(*) FROM household').fetchone()[0]==2
        assert all(PASSWORD not in x[0] for x in conn.execute('SELECT password_hash FROM household'))
    with pytest.raises(RuntimeError,match='Cannot disable household authentication'):
        with TestClient(create_app(db,household_auth=False)):pass

def test_login_throttling_and_revocation(client):
    admin_login(client);provision(client,'adult-login')
    for _ in range(8):
        assert client.post('/api/household/login',json={'username':'adult-login','password':'incorrect-password-long'}).status_code==401
    assert client.post('/api/household/login',json={'username':'adult-login','password':PASSWORD}).status_code==429


def test_recovery_is_admin_issued_single_use_and_scoped(client, monkeypatch):
    from app import household
    issue = '/api/admin/households/reset-code'
    redeem = '/api/household/reset-password'
    target = {'username':'Family-One'}
    assert client.post(issue,json=target).status_code == 401
    admin_login(client)
    provision(client,'family-one')
    provision(client,'family-two')
    old = client.post(issue,json=target).json()['code']
    code = client.post(issue,json=target).json()['code']
    assert code not in client.get('/api/admin/households').text
    other = login(client,'family-two')
    other_session = client.cookies.get(COOKIE)
    original = login(client,'family-one')
    assert client.post(issue,json=target).status_code == 401
    assert client.put('/api/experiences/cup-kingdom/saved').is_success
    new = secrets.token_urlsafe(24)
    body = dict(target,code=code,password=new)
    for bad in [dict(body,code=old),dict(body,username=other['username'])]:
        assert client.post(redeem,json=bad).status_code == 400
    assert client.post(redeem,json=dict(body,password='short')).status_code == 422
    assert client.get('/api/household/session').json()['household'] == original
    assert client.post(redeem,json=body).is_success
    assert client.post(redeem,json=body).status_code == 400
    assert client.get('/api/workshop').status_code == 401
    assert client.post('/api/household/login',json=dict(target,password=PASSWORD)).status_code == 401
    assert client.post('/api/household/login',json=dict(target,password=new)).json() == original
    assert client.get('/api/workshop').json()['saved'][0]['id'] == 'cup-kingdom'
    client.cookies.clear()
    client.cookies.set(COOKIE, other_session)
    assert client.get('/api/household/session').json()['household'] == other
    admin_login(client)
    expired = client.post(issue,json=target).json()['code']
    monkeypatch.setattr(household,'reset_now',lambda: 2**40)
    assert client.post(redeem,json=dict(body,code=expired)).status_code == 400


DRAFTS = '/api/household/drafts'


def test_private_draft_lifecycle(client):
    path = DRAFTS+'/'+str(uuid.uuid4())
    text = {'version':0, 'step':0, 'fields':{'title':'Unfinished private idea','cover':'future-postcard'}}
    assert client.put(path,json=text).status_code == 401
    admin_login(client)
    provision(client,'writer-one')
    provision(client,'writer-two')
    login(client,'writer-one')
    assert client.put(path,json=text|{'fields':{'cover':'../invalid'}}).status_code==422
    assert client.post('/api/experiences',json=DATA|{'cover':'unknown'}).status_code==422
    assert client.put(path,json=text|{'video':'not allowed'}).status_code == 422
    assert client.put(path,json=text,headers={'X-Household-Context':'other'}).status_code == 409
    assert client.put(path,json=text).json() == {'version':1}
    assert client.get(DRAFTS).json()[0]['fields']['cover']=='future-postcard'
    assert client.put(path,json=text).status_code == 409
    assert client.post(path+'/submit',json={'version':1}).status_code == 422
    assert 'Unfinished private idea' not in client.get('/api/experiences').text
    login(client,'writer-two')
    assert client.get(DRAFTS).json() == []
    assert client.put(path,json=text|{'version':1}).status_code == 404
    assert client.delete(path+'?version=1').status_code == 404
    assert client.post(path+'/submit',json={'version':1}).status_code == 404
    login(client,'writer-one')
    assert client.get(DRAFTS).json()[0]['fields']['title'] == text['fields']['title']
    assert client.put(path,json=text|{'version':1,'step':1}).json() == {'version':2}
    assert client.delete(path+'?version=1').status_code == 409
    assert client.delete(path+'?version=2').status_code == 200
    assert client.get(DRAFTS).json() == []


def test_guided_reinvention_atomic_submission(client):
    admin_login(client)
    provision(client,'kingdom-family')
    login(client,'kingdom-family')
    path = DRAFTS+'/'+str(uuid.uuid4())
    source = client.get('/api/experiences/cup-kingdom').json()
    token = client.get('/api/local/experiences/cup-kingdom/origin').json()['source_token']
    fields = {k:source[k] for k in DATA}
    for key in ('minutes','min_players','max_players'):
        fields[key] = str(fields[key])
    fields.update(title='The Kingdom Rescue',change_note='Rescue the towers.',steps='\n'.join(source['steps']))
    draft = dict(version=0,fields=fields,step=3,focus='objective',parent_id=source['id'],source_token=token)
    assert client.put(path,json=draft|{'source_token':'0'*64}).status_code == 409
    assert client.put(path,json=draft).status_code == 200
    assert client.post(path+'/submit',json={'version':1}).status_code == 422
    assert client.put(path,json=draft|{'version':1,'parent_id':'paper-city'}).status_code == 409
    fields['steps'] = 'Set the cups apart.\nRoll the ball through without disturbing either tower.'
    assert client.put(path,json=draft|{'version':1}).status_code == 200
    assert client.post(path+'/submit',json={'version':1}).status_code == 409
    assert client.post(path+'/submit',json={'version':2}).status_code == 422
    assert client.post(path+'/trial',json={'version':2,'outcome':'worked'}).status_code == 200
    result = client.post(path+'/submit',json={'version':3})
    assert result.status_code == 201
    assert result.json()['parent_id'] == 'cup-kingdom'
    assert result.json()['status'] == 'pending'
    assert client.get(DRAFTS).json() == []
    assert client.post(path+'/submit',json={'version':3}).status_code == 404
    assert client.get('/api/experiences/'+result.json()['id']).status_code == 404


def test_guided_source_change_rolls_back_and_keeps_draft(client,clip):
    admin_login(client)
    provision(client,'source-change')
    login(client,'source-change')
    path = DRAFTS+'/'+str(uuid.uuid4())
    token = client.get('/api/local/experiences/cup-kingdom/origin').json()['source_token']
    fields = DATA | {'change_note':'Switch to paper targets.', 'steps':'\n'.join(DATA['steps'])}
    for key in ('minutes','min_players','max_players'):
        fields[key] = str(fields[key])
    draft = dict(version=0,fields=fields,step=3,focus='materials',parent_id='cup-kingdom',source_token=token)
    assert client.put(path,json=draft).status_code == 200
    assert client.put('/api/local/videos/cup-kingdom',content=clip,headers=HEADERS).status_code == 200
    assert client.post(path+'/submit',json={'version':1}).status_code == 409
    assert client.get(DRAFTS).json()[0]['source_token'] == token
    assert client.get('/api/workshop').json()['pending'] == []


def test_trial_is_private_versioned_and_invalidated_on_change(client):
    admin_login(client)
    provision(client,'trial-writer')
    provision(client,'trial-other')
    login(client,'trial-writer')
    path = DRAFTS+'/'+str(uuid.uuid4())
    fields = DATA | {'steps':'\n'.join(DATA['steps'])}
    for key in ('minutes','min_players','max_players'):
        fields[key] = str(fields[key])
    draft = dict(version=0,fields=fields,step=3)
    assert client.put(path,json=draft|{'trial':'worked'}).status_code==422
    assert client.put(path,json=draft).status_code==200
    report={'version':1,'outcome':'worked'}
    login(client,'trial-other')
    assert client.post(path+'/trial',json=report).status_code==404
    login(client,'trial-writer')
    assert client.post(path+'/trial',json=report|{'outcome':'needs_changes'}).status_code==200
    assert client.post(path+'/submit',json={'version':2}).status_code==422
    assert client.post(path+'/trial',json=report).status_code==409
    assert client.post(path+'/trial',json=report|{'version':2}).status_code==200
    assert client.put(path,json=draft|{'version':3,'step':2}).status_code==200
    assert client.get(DRAFTS).json()[0]['trial']=='worked'
    fields['safety']='Supervise everyone in a clear space.'
    assert client.put(path,json=draft|{'version':4}).status_code==200
    assert client.get(DRAFTS).json()[0]['trial'] is None
    assert client.post(path+'/submit',json={'version':5}).status_code==422
    assert client.post(path+'/trial',json=report|{'version':5}).status_code==200
    item=client.post(path+'/submit',json={'version':6}).json()
    key=item['id']
    admin_login(client)
    decision='/api/admin/submissions/'+key+'/decision'
    assert client.post(decision,json=CHECKS|{'action':'approve','version':0}).status_code==422
    review(client,key,'request_changes','Clarify the safety notes.')
    login(client,'trial-writer')
    revision={'version':1,'experience':DATA}
    assert client.put('/api/submissions/'+key,json=revision).status_code==422
    assert client.put('/api/submissions/'+key,json=revision|{'retested':True}).status_code==200
    admin_login(client)
    assert client.post(decision,json=CHECKS|{'action':'approve','version':2,'trial_checked':True}).status_code==200
    public=client.get('/api/experiences/'+key).json()
    assert public['id']==key
    assert not {'trial','guided','reported_at','focus'} & public.keys()


JOURNEYS='/api/household/journeys'


def travel_setup(c):
    admin_login(c)
    for user in ('first-home','second-home','third-home'):
        provision(c,user)
    login(c,'first-home')
    root=make(c)
    assert c.post(JOURNEYS+'/start/'+root).status_code==404
    admin_login(c)
    review(c,root,'approve')
    invite=c.post(JOURNEYS+'/start/'+root)
    assert invite.status_code==201
    return root,invite.json()


def contribution(c,journey,parent,title):
    token=c.get('/api/local/experiences/'+parent+'/origin').json()['source_token']
    fields=DATA|dict(title=title,minutes='10',min_players='2',max_players='4',
                     steps='Draw a doorway.\nInvent a visitor for '+title+'.',change_note='Invent a new visitor.')
    return dict(version=0,step=3,focus='rules',journey_id=journey,
                parent_id=parent,source_token=token,fields=fields)


def test_three_households_travel_and_visibility(client):
    c=client
    root,invite=travel_setup(c)
    url=JOURNEYS+'/'+invite['id']
    assert c.post(JOURNEYS+'/start/'+root).status_code==409
    assert c.post(JOURNEYS+'/accept',json={'code':invite['code']}).status_code==404
    parent=root
    for n,user in enumerate(('second-home','third-home'),1):
        login(c,user)
        assert c.get(JOURNEYS).json()==[]
        code={'code':invite['code']}
        preview=c.post(JOURNEYS+'/preview',json=code).json()
        assert 'safety' in preview and 'household' not in preview and 'id' not in preview
        assert c.get(JOURNEYS).json()==[]
        assert c.post(JOURNEYS+'/accept',json=code).json()['state']=='play'
        assert c.post(JOURNEYS+'/accept',json=code).status_code==404
        path=DRAFTS+'/'+str(uuid.uuid4())
        draft=contribution(c,invite['id'],parent,'Traveler '+str(n))
        assert c.put(path,json=draft).status_code==409
        assert c.post('/api/experiences/'+parent+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed','reflection':'Private journal'}).is_success
        assert c.put(path,json=draft).is_success
        assert c.put(DRAFTS+'/'+str(uuid.uuid4()),json=draft).status_code==409
        assert c.post(path+'/trial',json={'version':1,'outcome':'worked'}).is_success
        child=c.post(path+'/submit',json={'version':2}).json()['id']
        assert c.get(JOURNEYS).json()[0]['state']=='submitted'
        login(c,'first-home')
        timeline=c.get(JOURNEYS).json()[0]
        assert len(timeline['stops'])==n and child not in str(timeline)
        assert c.post(url+'/pass',json={'revision':timeline['revision']}).status_code==404
        admin_login(c)
        item=next(x for x in c.get('/api/admin/submissions').json() if x['id']==child)
        checks=CHECKS|dict(action='approve',version=0,relationship_checked=True,trial_checked=True,
                           source_token=item['origin']['source_token'])
        assert c.post('/api/admin/submissions/'+child+'/decision',json=checks).is_success
        login(c,user)
        route=c.get(JOURNEYS).json()[0]
        assert route['state']=='ready' and len(route['stops'])==n+1
        assert route['stops'][-1]['id']==child
        assert 'Private journal' not in str(route) and user not in str(route)
        invitation=c.post(url+'/pass',json={'revision':route['revision']}).json()
        invite['code']=invitation['code']
        parent=child
    login(c,'first-home')
    assert c.post(JOURNEYS+'/accept',json={'code':invite['code']}).status_code==404
    admin_login(c)
    review(c,root,'unpublish','Recheck the original.')
    assert c.get(JOURNEYS).json()[0]['stops']==[]


def test_journey_invite_controls(client,monkeypatch):
    from app import travel
    c=client
    root,invite=travel_setup(c)
    url=JOURNEYS+'/'+invite['id']
    assert c.post(url+'/withdraw',json={'revision':1}).is_success
    assert c.post(url+'/pass',json={'revision':1}).status_code==409
    fresh=c.post(url+'/pass',json={'revision':2}).json()
    login(c,'second-home')
    assert c.post(JOURNEYS+'/start/'+root).status_code==404
    assert c.post(JOURNEYS+'/preview',json={'code':invite['code']}).status_code==404
    with monkeypatch.context() as m:
        m.setattr(travel,'time',type('Clock',(),{'time':lambda:2**40}))
        assert c.post(JOURNEYS+'/accept',json={'code':fresh['code']}).status_code==404
    received=c.post(JOURNEYS+'/accept',json={'code':fresh['code']}).json()
    assert c.post(url+'/release',json={'revision':received['revision']}).is_success
    assert c.get(JOURNEYS).json()==[]
    login(c,'first-home')
    assert c.get(JOURNEYS).json()[0]['state']=='ready'


def test_journey_simultaneous_claim_and_rejected_turn(client):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    c=client
    root,invite=travel_setup(c)
    barrier=Barrier(2)
    accounts=('second-home','third-home')
    def claim(name):
        other=TestClient(c.app)
        try:
            login(other,name)
            barrier.wait(timeout=10)
            return other.post(JOURNEYS+'/accept',json={'code':invite['code']}).status_code
        finally:
            other.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses=list(pool.map(claim,accounts))
    assert sorted(statuses)==[200,404]
    winner=accounts[statuses.index(200)]
    login(c,winner)
    path=DRAFTS+'/'+str(uuid.uuid4())
    draft=contribution(c,invite['id'],root,'Try again')
    assert c.post('/api/experiences/'+root+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).is_success
    assert c.put(path,json=draft).is_success
    assert c.post(path+'/trial',json={'version':1,'outcome':'worked'}).is_success
    child=c.post(path+'/submit',json={'version':2}).json()['id']
    admin_login(c)
    review(c,child,'reject','The instructions need more work.')
    route=c.get(JOURNEYS).json()[0]
    assert route['state']=='reinvent' and len(route['stops'])==1
    assert c.post(JOURNEYS+'/'+invite['id']+'/release',json={'revision':route['revision']}).is_success


def test_returned_journey_still_requires_a_real_change(client):
    c=client
    root,invite=travel_setup(c)
    login(c,'second-home')
    assert c.post(JOURNEYS+'/accept',json={'code':invite['code']}).is_success
    assert c.post('/api/experiences/'+root+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).is_success
    path=DRAFTS+'/'+str(uuid.uuid4())
    assert c.put(path,json=contribution(c,invite['id'],root,'New rules')).is_success
    assert c.post(path+'/trial',json={'version':1,'outcome':'worked'}).is_success
    child=c.post(path+'/submit',json={'version':2}).json()['id']
    admin_login(c)
    review(c,child,'request_changes','Clarify the new rules.')
    login(c,'second-home')
    revision=dict(version=1,retested=True,experience=DATA|dict(title='Renamed',change_note='Try new rules.'))
    url='/api/submissions/'+child
    assert c.put(url,json=revision).status_code==422
    revision['experience']['steps']=['Fold a paper note.','Pass it using gestures only.']
    assert c.put(url,json=revision).is_success


HOMECOMINGS='/api/household/homecomings'


def approved_turn(c,invite,parent,user,title):
    login(c,user)
    assert c.post(JOURNEYS+'/accept',json={'code':invite['code']}).is_success
    assert c.post('/api/experiences/'+parent+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed','reflection':'Private test reflection'}).is_success
    path=DRAFTS+'/'+str(uuid.uuid4())
    assert c.put(path,json=contribution(c,invite['id'],parent,title)).is_success
    assert c.post(path+'/trial',json={'version':1,'outcome':'worked'}).is_success
    submitted=c.post(path+'/submit',json={'version':2})
    assert submitted.status_code==201,submitted.text
    child=submitted.json()['id']
    admin_login(c)
    item=next(x for x in c.get('/api/admin/submissions').json() if x['id']==child)
    response=c.post('/api/admin/submissions/'+child+'/decision',json=CHECKS|dict(action='approve',version=0,relationship_checked=True,trial_checked=True,source_token=item['origin']['source_token']))
    assert response.status_code==200,response.text
    login(c,user)
    return child,c.get(JOURNEYS).json()[0]


def test_living_homecoming_milestones_do_not_end_travel(client):
    c=client
    assert c.get(HOMECOMINGS).status_code==401
    root,invite=travel_setup(c)
    url=JOURNEYS+'/'+invite['id']
    assert c.post(url+'/return',json={'revision':1}).status_code==404
    admin_login(c)
    provision(c,'fourth-home')
    child,route=approved_turn(c,invite,root,'second-home','First traveler')
    assert route['state']=='ready'
    stamp=url+'/passport/'+child
    assert c.put(stamp,json={'country':'Precise address'}).status_code==422
    assert c.put(stamp,json={'country':'GH'}).is_success
    assert c.put(stamp,json={'country':''}).is_success
    assert c.put(stamp,json={'country':'JP'}).is_success
    assert c.get(HOMECOMINGS).json()==[]
    login(c,'first-home')
    first=c.get(HOMECOMINGS).json()[0]
    assert first['kind']=='inspired' and first['reinventions']==1 and first['unread']
    path=HOMECOMINGS+'/'+first['id']
    assert c.put(stamp,json={'country':'CA'}).status_code==404
    stops=c.get(path).json()['stops']
    assert [s['country'] for s in stops]==[None,'JP']
    assert stops[1]['change']
    assert c.post(path+'/seen').is_success
    assert c.put(path+'/keepsake').is_success
    login(c,'second-home')
    assert c.get(path).status_code==404
    onward=c.post(url+'/pass',json={'revision':route['revision']}).json()
    child2,route=approved_turn(c,invite|onward,child,'third-home','Second traveler')
    assert route['state']=='ready'
    onward=c.post(url+'/pass',json={'revision':route['revision']}).json()
    child3,route=approved_turn(c,invite|onward,child2,'fourth-home','Third traveler')
    assert route['state']=='ready'
    assert c.post(url+'/return',json={'revision':route['revision']}).status_code==404
    assert c.post(url+'/pass',json={'revision':route['revision']}).is_success
    login(c,'first-home')
    items=c.get(HOMECOMINGS).json()
    assert len(items)==2
    milestone=next(x for x in items if x['kind']=='milestone')
    assert milestone['reinventions']==3 and milestone['households']==4 and milestone['unread']
    story=c.get(HOMECOMINGS+'/'+milestone['id']).json()
    assert [x['id'] for x in story['stops']]==[root,child,child2,child3]
    assert story['final']['id']==child3
    assert c.get(path).json()['final']['id']==child
    assert c.get(path).json()['saved'] and not c.get(path).json()['unread']
    assert not story['saved'] and not story['tried_final']
    assert c.post('/api/experiences/'+child3+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).is_success
    assert c.get(HOMECOMINGS+'/'+milestone['id']).json()['tried_final']
    assert all(x not in str(story) for x in ('Private test reflection','first-home','second-home','third-home','fourth-home','source_token','digest'))
    admin_login(c)
    review(c,child2,'unpublish','Review later variation.')
    assert c.get(HOMECOMINGS+'/'+milestone['id']).status_code==404
    assert c.get(path).json()['final']['id']==child
    assert len(c.get(HOMECOMINGS).json())==1


def test_pass_along_and_recover_preserve_private_work(client,monkeypatch):
    from app import travel
    c=client
    root,invite=travel_setup(c)
    url=JOURNEYS+'/'+invite['id']
    login(c,'second-home')
    route=c.post(JOURNEYS+'/accept',json={'code':invite['code']}).json()
    assert route['state']=='play'
    assert c.post('/api/experiences/'+root+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).is_success
    draft=contribution(c,invite['id'],root,'Unfinished idea')
    draftpath=DRAFTS+'/'+str(uuid.uuid4())
    assert c.put(draftpath,json=draft).is_success
    route=c.get(JOURNEYS).json()[0]
    onward=c.post(url+'/pass-along',json={'revision':route['revision']})
    assert onward.status_code==200,onward.text
    retained=c.get(DRAFTS).json()[0]
    assert retained['journey_id'] is None and retained['fields']['title']=='Unfinished idea'
    assert retained['version']==2
    assert c.put(draftpath,json=draft|{'version':1}).status_code==409
    assert c.get(JOURNEYS).json()[0]['reinventions']==0
    assert c.post(JOURNEYS+'/accept',json={'code':onward.json()['code']}).status_code==404
    login(c,'third-home')
    accepted=c.post(JOURNEYS+'/accept',json={'code':onward.json()['code']}).json()
    assert accepted['state']=='play'
    clock=travel.now()
    monkeypatch.setattr(travel,'now',lambda:clock+travel.TURN_SECONDS-1)
    assert c.post(url+'/renew',json={'revision':accepted['revision']}).is_success
    updated=c.get(JOURNEYS).json()[0]
    assert c.post(url+'/renew',json={'revision':updated['revision']}).status_code==409
    login(c,'first-home')
    assert c.post(url+'/recover',json={'revision':updated['revision']}).status_code==409
    monkeypatch.setattr(travel,'now',lambda:clock+travel.TURN_SECONDS*3)
    assert c.post(url+'/recover',json={'revision':updated['revision']}).is_success
    route=c.get(JOURNEYS).json()[0]
    assert route['state']=='ready' and route['reinventions']==0
    assert c.get(HOMECOMINGS).json()==[]
    assert c.post(url+'/pass',json={'revision':route['revision']}).is_success


def test_anniversary_refresh_is_idempotent_and_requires_progress(client,monkeypatch):
    from app import homecoming, travel
    from datetime import datetime, timezone
    start=int(datetime(2024,2,29,12,tzinfo=timezone.utc).timestamp())
    monkeypatch.setattr(travel,'now',lambda:start)
    c=client
    root,invite=travel_setup(c)
    child,route=approved_turn(c,invite,root,'second-home','Anniversary traveler')
    assert c.post(HOMECOMINGS+'/refresh').is_success
    assert c.get(HOMECOMINGS).json()==[]
    login(c,'first-home')
    monkeypatch.setattr(homecoming,'now',lambda:int(datetime(2025,2,28,11,tzinfo=timezone.utc).timestamp()))
    assert c.post(HOMECOMINGS+'/refresh').is_success
    assert len(c.get(HOMECOMINGS).json())==1
    monkeypatch.setattr(homecoming,'now',lambda:int(datetime(2025,2,28,12,tzinfo=timezone.utc).timestamp()))
    for _ in range(2):assert c.post(HOMECOMINGS+'/refresh').is_success
    items=c.get(HOMECOMINGS).json()
    annual=next(x for x in items if x['kind']=='anniversary')
    assert annual['ordinal']==1 and annual['reinventions']==1 and not annual['legacy_start']
    assert len(items)==2
    monkeypatch.setattr(homecoming,'now',lambda:int(datetime(2027,3,1,tzinfo=timezone.utc).timestamp()))
    assert c.post(HOMECOMINGS+'/refresh').is_success
    assert len(c.get(HOMECOMINGS).json())==2


def test_legacy_receipt_migrates_without_closing_or_rewriting_history(client,tmp_path):
    from app.store import Store
    c=client
    root,invite=travel_setup(c)
    child,route=approved_turn(c,invite,root,'second-home','Old return')
    key=invite['id']
    db=Store(tmp_path/'household.sqlite')
    with db.connection() as conn:
        # Reconstruct only the old-format receipt and pre-upgrade handoff.
        conn.execute('DELETE FROM homecoming_event WHERE journey_id=?',(key,))
        conn.execute('DELETE FROM journey_handoff WHERE journey_id=?',(key,))
        conn.execute("""INSERT INTO homecoming(journey_id,returned_at,seen_at,saved_at)
                        VALUES(?,?,?,?)""",(key,'2026-01-02T12:00:00Z','2026-01-03T12:00:00Z','2026-01-04T12:00:00Z'))
    db.initialize()
    assert c.get(JOURNEYS).json()[0]['state']=='ready'
    onward=c.post(JOURNEYS+'/'+key+'/pass',json={'revision':route['revision']}).json()
    final,route=approved_turn(c,invite|onward,child,'third-home','Later variation')
    db.initialize()
    login(c,'first-home')
    story=c.get(HOMECOMINGS+'/'+key).json()
    assert story['kind']=='legacy' and story['returned_at']=='2026-01-02T12:00:00Z'
    assert story['saved'] and not story['unread'] and story['legacy_start']
    assert story['final']['id']==child and story['reinventions']==1
    assert c.delete(HOMECOMINGS+'/'+key+'/keepsake').is_success
    db.initialize()
    assert not c.get(HOMECOMINGS+'/'+key).json()['saved']


def test_long_journey_crosses_old_cap_and_paginates(client,tmp_path):
    from app import homecoming
    from app.store import Store
    import json
    c=client
    root,invite=travel_setup(c)
    key=invite['id']
    db=Store(tmp_path/'household.sqlite')
    # Synthetic approved history in a disposable test database avoids 24 password
    # hash/login cycles. The next turn below uses the real guided API and approval.
    with db.connection() as conn:
        parent=root
        original=json.loads(conn.execute('SELECT payload FROM experience WHERE id=?',(root,)).fetchone()[0])
        for n in range(1,25):
            actor=str(uuid.uuid4())
            child=str(uuid.uuid4())
            conn.execute('INSERT INTO household(id,username,password_hash) VALUES(?,?,?)',
                         (actor,'fixture-'+str(n),'not-a-valid-password-hash'))
            data=original|{'title':'Synthetic variation '+str(n)}
            conn.execute("INSERT INTO experience(id,parent_id,payload,change_note,status) VALUES(?,?,?,?,'pending')",
                         (child,parent,json.dumps(data),'Test fixture variation.'))
            conn.execute('INSERT INTO experience_owner VALUES(?,?)',(child,actor))
            conn.execute("INSERT INTO review(experience_id,state,version) VALUES(?,'approved',1)",(child,))
            conn.execute('INSERT INTO journey_stop VALUES(?,?,?,?)',(key,n,child,actor))
            homecoming.approved(conn,key,n,child)
            parent=child
        conn.execute('UPDATE journey SET tip=? WHERE id=?',(parent,key))
    child,route=approved_turn(c,invite,parent,'second-home','Twenty-fifth variation')
    assert route['state']=='ready' and route['reinventions']==25 and route['has_earlier_stops']
    assert len(route['stops'])==25
    page=c.get(JOURNEYS+'/'+key+'/stops').json()
    assert [s['position'] for s in page['stops']]==list(range(25))
    assert page['next_offset']==25
    page=c.get(JOURNEYS+'/'+key+'/stops?offset=25').json()
    assert page['stops'][0]['id']==child and page['next_offset'] is None
    assert c.post(JOURNEYS+'/'+key+'/pass',json={'revision':route['revision']}).is_success
    login(c,'first-home')
    items=c.get(HOMECOMINGS).json()
    assert {i['reinventions'] for i in items}=={1,3,10,25}
    event=next(i for i in items if i['reinventions']==25)
    path=HOMECOMINGS+'/'+event['id']
    detail=c.get(path).json()
    assert detail['final']['id']==child and len(detail['stops'])==25 and detail['next_offset']==25
    assert c.get(path+'/stops?offset=25').json()['stops'][0]['id']==child


def test_recovery_protects_pending_and_expired_draft(client,monkeypatch):
    from app import travel
    c=client
    root,invite=travel_setup(c)
    url=JOURNEYS+'/'+invite['id']
    login(c,'second-home')
    assert c.post(JOURNEYS+'/accept',json={'code':invite['code']}).is_success
    assert c.post('/api/experiences/'+root+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).is_success
    path=DRAFTS+'/'+str(uuid.uuid4())
    draft=contribution(c,invite['id'],root,'Saved draft')
    assert c.put(path,json=draft).is_success
    clock=travel.now()
    monkeypatch.setattr(travel,'now',lambda:clock+travel.TURN_SECONDS+1)
    assert c.post(path+'/trial',json={'version':1,'outcome':'worked'}).status_code==409
    assert c.put(path,json=draft|{'version':1}).status_code==409
    route=c.get(JOURNEYS).json()[0]
    assert route['state']=='expired'
    login(c,'first-home')
    assert c.post(url+'/recover',json={'revision':route['revision']}).is_success
    login(c,'second-home')
    retained=c.get(DRAFTS).json()[0]
    assert retained['journey_id'] is None and retained['fields']['title']=='Saved draft'
    assert retained['version']==2 and retained['trial'] is None
    login(c,'first-home')
    route=c.get(JOURNEYS).json()[0]
    onward=c.post(url+'/pass',json={'revision':route['revision']}).json()
    login(c,'third-home')
    assert c.post(JOURNEYS+'/accept',json={'code':onward['code']}).is_success
    assert c.post('/api/experiences/'+root+'/plays',json={'id':str(uuid.uuid4()),'outcome':'completed'}).is_success
    newpath=DRAFTS+'/'+str(uuid.uuid4())
    assert c.put(newpath,json=contribution(c,invite['id'],root,'Pending traveler')).is_success
    assert c.post(newpath+'/trial',json={'version':1,'outcome':'worked'}).is_success
    child=c.post(newpath+'/submit',json={'version':2}).json()['id']
    monkeypatch.setattr(travel,'now',lambda:clock+travel.TURN_SECONDS*3)
    route=c.get(JOURNEYS).json()[0]
    assert route['state']=='submitted'
    assert c.post(url+'/release',json={'revision':route['revision']}).status_code==409
    login(c,'first-home')
    assert c.post(url+'/recover',json={'revision':route['revision']}).status_code==409
    admin_login(c)
    entry=next(x for x in c.get('/api/admin/submissions').json() if x['id']==child)
    assert c.post('/api/admin/submissions/'+child+'/decision',json=CHECKS|dict(action='approve',version=0,relationship_checked=True,trial_checked=True,source_token=entry['origin']['source_token'])).is_success
    assert c.get(HOMECOMINGS).json()[0]['kind']=='inspired'


def test_last_note_is_private_and_independent_of_journal_page(client):
    admin_login(client)
    provision(client,'note-a')
    provision(client,'note-b')
    login(client,'note-a')
    path='/api/experiences/cup-kingdom'
    def record(note):
        play={'id':str(uuid.uuid4()),'outcome':'stopped','reflection':note}
        assert client.post(path+'/plays',json=play).status_code==201
    record('Use three cups')
    record('Use four cups')
    for _ in range(51):
        record('')
    assert client.get(path+'/last-note').json()=={'reflection':'Use four cups'}
    assert client.get('/api/experiences/mirror-makers/last-note').json()=={'reflection':None}
    login(client,'note-b')
    assert client.get(path+'/last-note').json()=={'reflection':None}


def test_journey_play_ack_requires_consent_and_active_completed_turn(client,monkeypatch):
    from app import travel
    c=client
    stamp=travel.now()
    monkeypatch.setattr(travel,'now',lambda:stamp)
    root,invite=travel_setup(c)
    assert invite['expires']==stamp+travel.INVITE_SECONDS
    url=JOURNEYS+'/'+invite['id']
    assert c.get(JOURNEYS).json()[0]['invite_expires']==invite['expires']
    login(c,'second-home')
    route=c.post(JOURNEYS+'/accept',json={'code':invite['code']}).json()
    revision={'revision':route['revision']}
    def share():
        return c.post(url+'/share-play',json=revision)
    assert route['accepted'] and not route['play_shared']
    for outcome in ('stopped','completed'):
        assert c.post('/api/experiences/'+root+'/plays',json={
            'id':str(uuid.uuid4()),'outcome':outcome,'reflection':'Private note'}).is_success
        if outcome=='stopped':
            assert share().status_code==409
    login(c,'first-home')
    assert not c.get(JOURNEYS).json()[0]['play_shared']
    assert share().status_code==404
    login(c,'second-home')
    assert share().is_success and share().is_success
    login(c,'first-home')
    status=c.get(JOURNEYS).json()[0]
    assert status['play_shared'] and status['reinventions']==0
    assert 'Private note' not in str(status) and 'second-home' not in str(status)
    login(c,'third-home')
    assert share().status_code==404 and c.get(JOURNEYS).json()==[]


def test_replacement_code_is_capped_by_remaining_handoff(client,monkeypatch):
    from app import travel
    stamp=travel.now()
    monkeypatch.setattr(travel,'now',lambda:stamp)
    _,invite=travel_setup(client)
    url=JOURNEYS+'/'+invite['id']
    monkeypatch.setattr(travel,'now',lambda:stamp+travel.TURN_SECONDS-60)
    replacement=client.post(url+'/pass',json={'revision':1}).json()
    assert replacement['expires']==stamp+travel.TURN_SECONDS
    login(client,'second-home')
    route=client.post(JOURNEYS+'/accept',json={'code':replacement['code']}).json()
    path = '/api/experiences/'+route['stops'][0]['id']+'/plays'
    play = {'id':str(uuid.uuid4()),'outcome':'completed','reflection':'Played before the turn expired'}
    monkeypatch.setattr(travel,'now',lambda:route['deadline'])
    response = client.post(path, json={**play, 'share_with_journey':invite['id']})
    assert response.status_code == 409 and 'Private play saved' in response.json()['detail']
    assert client.post(path, json=play).is_success
    entries = client.get('/api/plays').json()['entries']
    assert len(entries) == 1 and entries[0]['reflection'] == play['reflection']
    assert client.post(url+'/share-play',json={'revision':route['revision']}).status_code==409
    assert not client.get(JOURNEYS).json()[0]['play_shared']


def test_export_and_delete_isolate_two_households(client):
    c = client
    url = '/api/household/data'
    assert c.get(url).status_code == 401
    admin_login(c)
    for name in ('privacy-one', 'privacy-two'):
        provision(c, name)
    login(c, 'privacy-one')
    source = make(c)
    admin_login(c)
    review(c, source, 'approve')
    assert c.post('/api/household/journeys/start/'+source).is_success
    for name in ('privacy-one', 'privacy-two'):
        account = login(c, name)
        note = 'A private rule from '+name
        assert c.put('/api/household/drafts/'+str(uuid.uuid4()), json={
            'version':0, 'step':0, 'fields':{'change_note':note}}).is_success
        assert c.post('/api/experiences/'+source+'/plays', json={
            'id':str(uuid.uuid4()),'outcome':'completed','reflection':note}).is_success
        assert c.put('/api/experiences/'+source+'/saved').is_success
        archive = c.get(url).json()
        assert archive['creation_draft'][0]['payload']['fields']['change_note'] == note
        assert archive['play_session'][0]['reflection'] == note
        assert archive['household']['id'] == account['id']
        assert 'password_hash' not in archive['household']
    before = archive
    account = login(c, 'privacy-one')
    headers = {'X-Household-Context':account['id']}
    assert c.request('DELETE',url,json={'username':'privacy-two'},headers=headers).status_code == 400
    assert c.request('DELETE',url,json={'username':'privacy-one'},headers=headers).is_success
    assert c.get(url).status_code == 401
    assert c.post('/api/household/login',json={'username':'privacy-one','password':PASSWORD}).status_code == 401
    login(c,'privacy-two')
    assert c.get(url).json() == before
    assert c.get('/api/experiences/'+source).status_code == 404
    admin_login(c)
    assert source not in {row['id'] for row in c.get('/api/admin/submissions').json()}
    assert c.post('/api/admin/submissions/'+source+'/decision',json={
        'action':'approve', 'version':2, **CHECKS}).status_code == 404


def test_first_play_discover_notice_is_only_for_visible_origin_and_its_creator(client):
    c=client
    root,invite=travel_setup(c)
    refresh='/api/household/homecomings/refresh'
    assert c.post(refresh).json()['first_play'] is None
    seen='/api/household/homecomings/first-play/'+root+'/seen'
    assert c.post(seen).status_code==404
    login(c,'second-home')
    route=c.post(JOURNEYS+'/accept',json={'code':invite['code']}).json()
    assert c.post('/api/experiences/'+root+'/plays',json={
        'id':str(uuid.uuid4()),'outcome':'completed','reflection':'Private family note'
    }).is_success
    assert c.post(JOURNEYS+'/'+invite['id']+'/share-play',json={'revision':route['revision']}).is_success
    assert c.post(refresh).json()['first_play'] is None
    login(c,'third-home')
    assert c.post(refresh).json()['first_play'] is None
    assert c.post(seen).status_code==404
    login(c,'first-home')
    assert c.post(refresh).json()['first_play']=={'id':root,'title':c.get('/api/experiences/'+root).json()['title']}
    assert c.post(seen).is_success and c.post(seen).is_success
    login(c,'first-home')
    assert c.post(refresh).json()['first_play'] is None
    assert c.get('/api/household/data').json()['first_play_seen'][0]['experience_id']==root
    admin_login(c)
    review(c,root,'unpublish','Withdraw test activity')
    assert c.post(refresh).json()['first_play'] is None


def test_save_play_with_journey_notice(client):
    root, invite = travel_setup(client)
    path = '/api/experiences/' + root + '/plays'
    play = {'id': str(uuid.uuid4()), 'outcome': 'completed', 'reflection': 'Private family note',
            'share_with_journey': invite['id']}
    login(client, 'second-home')
    assert client.post(JOURNEYS + '/accept', json={'code': invite['code']}).is_success
    stopped = {**play, 'id': str(uuid.uuid4()), 'outcome': 'stopped'}
    assert client.post(path, json=stopped).status_code == 422
    assert client.get('/api/plays').json()['entries'][0]['outcome'] == 'stopped'
    login(client, 'third-home')
    assert client.post(path, json=play).status_code == 404
    assert client.get('/api/plays').json()['entries'][0]['reflection'] == play['reflection']
    login(client, 'first-home')
    assert not client.get(JOURNEYS).json()[0]['play_shared']
    login(client, 'second-home')
    assert client.post(path, json=play).status_code == 201
    assert client.post(path, json=play).status_code == 201
    assert len(client.get('/api/plays').json()['entries']) == 2
    login(client, 'first-home')
    route = client.get(JOURNEYS).json()[0]
    assert route['play_shared'] and route['reinventions'] == 0
    assert play['reflection'] not in str(route) and 'second-home' not in str(route)


def test_previous_withdrawals_repaired_on_restart(tmp_path, monkeypatch):
    from app.privacy import WITHDRAWN_PAYLOAD
    from app.store import Store

    path = tmp_path / 'previous-withdrawal.db'
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD', ADMIN)
    with TestClient(create_app(path, household_auth=True)) as c:
        admin_login(c)
        provision(c, 'withdraw-one')
        provision(c, 'withdraw-two')
        login(c, 'withdraw-one')
        root = make(c)
        admin_login(c)
        review(c, root, 'approve')
        login(c, 'withdraw-two')
        child = make(c, DATA | {'change_note': 'Add a second turn.'}, parent=root)
        admin_login(c)
        review(c, child, 'approve')
    with Store(path).connection() as db:
        # Reproduce stored data from before the withdrawal marker existed.
        db.execute("DELETE FROM experience_owner WHERE experience_id=?", (root,))
        db.execute("UPDATE experience SET payload=? WHERE id=?", (WITHDRAWN_PAYLOAD, root))
    with TestClient(create_app(path, household_auth=True)) as c:
        admin_login(c)
        assert c.get('/api/experiences/'+root).status_code == 404
        assert c.get('/api/experiences/'+child).status_code == 404
        assert {row['id'] for row in c.get('/api/admin/submissions').json()} == {child}
        assert c.post('/api/admin/submissions/'+root+'/decision',json={
            'action':'approve', 'version':2, **CHECKS}).status_code == 404
