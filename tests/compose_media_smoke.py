"""CI-only check of the actual Compose isolation boundary and HTTP upload path.

Run in a fresh, disposable Compose project. Never point this at an existing
household workspace. The shell job creates synthetic credentials and data.
"""
import http.cookiejar
import json
import os
import secrets
import subprocess
import time
import urllib.error
import urllib.request

BASE='http://127.0.0.1:8080'
COMPOSE=['docker','compose','-p','unordinary-isolation-ci']
HEADER={'Content-Type':'video/mp4','X-Adult-Confirmation':'yes'}
PATH='/api/local/videos/cup-kingdom'

def command(*args):
    return subprocess.check_output([*COMPOSE,*args])

def inspect(service):
    ident=command('ps','-q',service).decode().strip()
    return json.loads(subprocess.check_output(['docker','inspect',ident]))[0]

def request(opener,method,path,body=None,headers=None,expected=200):
    headers=dict(headers or {})
    if isinstance(body,dict):
        body=json.dumps(body).encode()
        headers['Content-Type']='application/json'
    req=urllib.request.Request(BASE+path,data=body,headers=headers,method=method)
    try:
        with opener.open(req,timeout=215) as response:
            status,payload=response.status,response.read()
    except urllib.error.HTTPError as error:
        status,payload=error.code,error.read()
    # Never dump response payloads containing credentials or private media.
    assert status==expected,(method,path,status,expected)
    return payload

def main():
    for _ in range(60):
        try:
            with urllib.request.urlopen(BASE+'/api/health',timeout=2) as r:
                if json.load(r)=={'status':'ok'}:break
        except (OSError,ValueError):time.sleep(1)
    else:raise AssertionError('Web service did not become ready.')
    worker,web=inspect('media-worker'),inspect('unordinary')
    host=worker['HostConfig']
    assert host['NetworkMode']=='none' and host['ReadonlyRootfs']
    assert 'ALL' in host['CapDrop']
    assert any(x.startswith('no-new-privileges') for x in host['SecurityOpt'])
    assert not host['Privileged'] and not host.get('PortBindings')
    assert 0<host['Memory']<=768*1024**2
    assert 0<host['PidsLimit']<=64 and 0<host['NanoCpus']<=1_500_000_000
    assert '/tmp' in host['Tmpfs']
    mounts={m['Destination']:m for m in worker['Mounts']}
    assert set(mounts)<= {'/run/unordinary-media','/tmp'}
    assert mounts['/run/unordinary-media']['RW']
    volume=mounts['/run/unordinary-media']['Name']
    options=json.loads(subprocess.check_output(['docker','volume','inspect',volume]))[0]['Options']
    assert options['type']=='tmpfs' and 'size=4m' in options['o'].split(',')
    web_mounts={m['Destination']:m for m in web['Mounts']}
    assert not web_mounts['/run/unordinary-media']['RW']
    assert web_mounts['/data']['RW']
    assert mounts['/run/unordinary-media']['Source']==web_mounts['/run/unordinary-media']['Source']
    assert web['Config']['User']=='10001:10001' and worker['Config']['User']=='10002:10001'
    assert not any(x.startswith(('UNORDINARY_ADMIN_PASSWORD=','UNORDINARY_DB=')) for x in worker['Config']['Env'])
    command('exec','-T','media-worker','python','-c',
            'import os; from pathlib import Path; assert os.getuid()==10002; assert not Path("/data/unordinary.sqlite3").exists(); assert not Path("/app/app/main.py").exists(); assert not Path("/var/run/docker.sock").exists()')
    command('exec','-T','unordinary','python','-c',
            'import shutil; assert not shutil.which("ffmpeg"); assert not shutil.which("ffprobe")')
    clip=command('exec','-T','media-worker','ffmpeg','-nostdin','-v','error','-f','lavfi',
                 '-i','color=c=red:s=64x64:r=24','-t','2','-c:v','libx264','-pix_fmt','yuv420p',
                 '-movflags','frag_keyframe+empty_moov','-f','mp4','pipe:1')
    assert clip[4:8]==b'ftyp'
    admin=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    adult=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    password=secrets.token_urlsafe(24)
    request(admin,'POST','/api/admin/login',{'password':os.environ['UNORDINARY_ADMIN_PASSWORD']})
    request(admin,'POST','/api/admin/households',{'username':'ci-media-family','password':password,'adult_confirmed':True},expected=201)
    request(adult,'POST','/api/household/login',{'username':'ci-media-family','password':password})
    first=json.loads(request(adult,'PUT',PATH,clip,HEADER))
    version=first['video']['version_id']
    url=PATH+'/content?version_id='+version
    stored=request(adult,'GET',url)
    assert stored[4:8]==b'ftyp'
    request(adult,'PUT',PATH,b'invalid video',HEADER,expected=422)
    assert request(adult,'GET',url)==stored
    command('stop','media-worker')
    request(adult,'PUT',PATH,clip,HEADER,expected=503)
    assert request(adult,'GET',url)==stored
    assert json.loads(request(adult,'GET',PATH))['video']['version_id']==version
    request(adult,'DELETE',PATH,headers={'X-Adult-Confirmation':'yes'})
    request(adult,'GET',url,expected=404)
    print('Compose isolation, real upload, failure preservation and withdrawal checks passed.')

if __name__=='__main__':
    main()
