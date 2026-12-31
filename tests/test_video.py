import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app import video

HEADERS = {'Content-Type': 'video/mp4', 'X-Adult-Confirmation': 'yes'}
ID = 'cup-kingdom'
URL = '/api/local/videos/' + ID

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path/'test.sqlite')) as c:
        yield c

@pytest.fixture(scope='module')
def clip(tmp_path_factory):
    p = tmp_path_factory.mktemp('clips')/'demo.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=24',
                    '-f','lavfi','-i','sine=frequency=440','-t','2','-c:v','libx264',
                    '-pix_fmt','yuv420p','-c:a','aac','-metadata','comment=private-test-marker',str(p)],check=True)
    return p.read_bytes()


def test_upload_playback_and_privacy(client, clip, tmp_path):
    assert client.get(URL).json() == {'kind':'tried','visibility':'local_only','video':None}
    response = client.put(URL, content=clip, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert 1 <= response.json()['video']['duration'] <= 60
    playback = client.get(URL+'/content')
    assert playback.status_code == 200 and playback.headers['content-type'] == 'video/mp4'
    assert playback.headers['cache-control'] == 'no-store'
    p = tmp_path/'encoded.mp4'; p.write_bytes(playback.content)
    probe = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]))
    assert [s['codec_type'] for s in probe['streams']] == ['video']
    assert 'private-test-marker' not in json.dumps(probe)
    for endpoint in ['/api/experiences', '/api/experiences/'+ID, '/api/experiences/'+ID+'/lineage']:
        assert '"video"' not in client.get(endpoint).text
    assert client.get(URL+'/content',headers={'Range':'bytes=0-9'}).content == playback.content[:10]
    partial = client.get(URL+'/content',headers={'Range':'bytes=-10'})
    assert partial.status_code == 206 and partial.content == playback.content[-10:]
    assert client.get(URL+'/content',headers={'Range':'bytes=99999999-'}).status_code == 416
    assert client.get(URL+'/content',headers={'Range':'bytes=0-2,4-6'}).status_code == 416


def test_failure_does_not_replace_existing_video(client, clip):
    assert client.put(URL,content=clip,headers=HEADERS).status_code == 200
    old = client.get(URL+'/content').content
    assert client.put(URL,content=b'not a video',headers=HEADERS).status_code == 422
    assert client.get(URL+'/content').content == old
    assert client.delete(URL,headers={'X-Adult-Confirmation':'yes'}).status_code == 200
    assert client.get(URL+'/content').status_code == 404
    assert client.get(URL).json()['video'] is None


def test_upload_requires_confirmation_and_same_origin(client, clip):
    assert client.put(URL,content=clip,headers={'Content-Type':'video/mp4'}).status_code == 403
    assert client.put(URL,content=clip,headers=HEADERS|{'Origin':'https://example.com'}).status_code == 403
    assert client.put(URL,content=clip,headers=HEADERS|{'Content-Type':'text/html'}).status_code == 415
    assert client.put('/api/local/videos/missing',content=clip,headers=HEADERS).status_code == 404
    assert client.delete(URL).status_code == 403


def test_upload_size_and_quota(client, clip, monkeypatch):
    monkeypatch.setattr(video,'MAX_INPUT',10)
    assert client.put(URL,content=clip,headers=HEADERS).status_code == 413
    # Streaming requests can omit Content-Length; enforce the same bound on chunks.
    assert client.put(URL,content=iter([b'a'*6,b'b'*6]),headers=HEADERS).status_code == 413
    monkeypatch.setattr(video,'MAX_INPUT',20*1024*1024)
    monkeypatch.setattr(video,'MAX_LIBRARY',10)
    assert client.put(URL,content=clip,headers=HEADERS).status_code == 507
    assert client.get(URL).json()['video'] is None


def test_long_clip_rejected(client, tmp_path):
    p=tmp_path/'long.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=32x32:r=1','-t','61','-c:v','libx264',str(p)],check=True)
    assert client.put(URL,content=p.read_bytes(),headers=HEADERS).status_code == 422


@pytest.mark.parametrize('remix',[False,True])
def test_draft_video_lifecycle(client, clip, remix):
    data={'title':'My game','description':'A simple activity for our family.','category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,'materials':[],'steps':['Choose a place to play.','Take turns playing the game.'],'safety':'Adult supervision is required.'}
    endpoint='/api/experiences'
    if remix:
        endpoint+='/cup-kingdom/remix';data['change_note']='Added a new way to play.'
    draft=client.post(endpoint,json=data).json(); url='/api/local/videos/'+draft['id']
    r=client.put(url,content=clip,headers=HEADERS)
    assert r.status_code==200 and r.json()['kind']==('remix' if remix else 'demonstration')
    assert client.get('/api/experiences/'+draft['id']).status_code==404
    assert client.delete('/api/submissions/'+draft['id']).status_code==200
    assert client.get(url+'/content').status_code==404 and client.get(url).status_code==404


def test_video_survives_restart(tmp_path, clip):
    path=tmp_path/'persistent.sqlite'
    with TestClient(create_app(path)) as c:
        assert c.put(URL,content=clip,headers=HEADERS).status_code==200
    with TestClient(create_app(path)) as c:
        assert c.get(URL).json()['video'] is not None
        assert c.get(URL+'/content').status_code==200


def test_disabled_uploads_preserve_existing_clips_and_withdrawal(monkeypatch, tmp_path):
    from app.store import Store

    database = tmp_path / "existing.sqlite"
    monkeypatch.setenv("UNORDINARY_VIDEO_UPLOADS", "0")
    monkeypatch.setattr(video, "upload_snapshot", lambda *args: pytest.fail("upload started"))
    with TestClient(create_app(database)) as client:
        existing = b"synthetic fixture"
        video.save(Store(database), ID, 1.0, existing)
        assert client.get("/api/household/session").json()["video_uploads_enabled"] is False
        assert client.put(URL, content=b"replacement", headers=HEADERS).status_code == 403
        assert client.get(URL + "/content").content == existing
        assert client.delete(URL, headers=HEADERS).status_code == 200
        assert client.put(URL, content=b"new video", headers=HEADERS).status_code == 403
        assert client.get(URL + "/content").status_code == 404


@pytest.mark.parametrize("setting", ["", "yes", "2"])
def test_invalid_upload_switch_rejects_startup(monkeypatch, tmp_path, setting):
    monkeypatch.setenv("UNORDINARY_VIDEO_UPLOADS", setting)
    with pytest.raises(RuntimeError, match="UNORDINARY_VIDEO_UPLOADS"):
        create_app(tmp_path / "unused.sqlite")
