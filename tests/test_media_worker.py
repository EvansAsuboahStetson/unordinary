import socket
import threading
import subprocess

import pytest
from fastapi import HTTPException
from app import media_protocol, media_worker, video

def test_storage_defaults_and_config(monkeypatch):
    monkeypatch.delenv('UNORDINARY_VIDEO_HOUSEHOLD_MIB',raising=False)
    monkeypatch.delenv('UNORDINARY_VIDEO_LIBRARY_MIB',raising=False)
    assert video.library_limits()==(100*1024**2,1024*1024**2)
    monkeypatch.setenv('UNORDINARY_VIDEO_HOUSEHOLD_MIB','150')
    monkeypatch.setenv('UNORDINARY_VIDEO_LIBRARY_MIB','2048')
    assert video.library_limits()==(150*1024**2,2048*1024**2)
    for bad in ('0','-1','2.5','abc','10241','3000'):
        monkeypatch.setenv('UNORDINARY_VIDEO_HOUSEHOLD_MIB',bad)
        with pytest.raises(ValueError):
            video.library_limits()

def test_missing_worker_never_falls_back(tmp_path,monkeypatch):
    monkeypatch.setenv('UNORDINARY_MEDIA_SOCKET',str(tmp_path/'absent.sock'))
    monkeypatch.setenv('UNORDINARY_TEST_IN_PROCESS_VIDEO','1')
    source=tmp_path/'raw';source.write_bytes(b'not a video')
    with pytest.raises(HTTPException) as err:
        video.process_upload(source,tmp_path/'out.mp4')
    assert err.value.status_code==503

def test_unconfigured_worker_fails_closed(tmp_path,monkeypatch):
    monkeypatch.delenv('UNORDINARY_MEDIA_SOCKET',raising=False)
    monkeypatch.delenv('UNORDINARY_TEST_IN_PROCESS_VIDEO',raising=False)
    source=tmp_path/'raw';source.write_bytes(b'not a video')
    with pytest.raises(HTTPException) as err:
        video.process_upload(source,tmp_path/'out.mp4')
    assert err.value.status_code==503

def test_protocol_rejects_bad_response(tmp_path):
    for index,(status,length,duration,payload) in enumerate([
        (0,media_protocol.MAX_CLIP+1,2.0,b''),
        (0,8,float('nan'),b'0000ftyp'),
        (0,8,2.0,b'1234'),
        (0,8,0.0,b'0000ftyp'),
        (0,0,2.0,b''),
        (99,0,0.0,b''),
        (1,1,0.0,b'x'),
        (0,8,2.0,b'badbytes'),
    ]):
        path=str(tmp_path/f's{index}.sock')
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as listener:
            listener.bind(path);listener.listen(1)
            def send():
                with listener.accept()[0] as peer:
                    end=media_protocol.deadline(5)
                    n,=media_protocol.REQUEST.unpack(media_protocol.receive_exact(peer,media_protocol.REQUEST.size,end))
                    media_protocol.receive_exact(peer,n,end)
                    peer.sendall(media_protocol.RESPONSE.pack(status,length,duration)+payload)
            thread=threading.Thread(target=send);thread.start()
            try:
                with pytest.raises(HTTPException) as err:
                    media_protocol.transcode(path,b'raw')
                assert err.value.status_code==503
            finally:thread.join(timeout=5)
            assert not thread.is_alive()

def test_worker_real_normalization(tmp_path):
    source=tmp_path/'source.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=24','-t','2','-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True)
    path=str(tmp_path/'worker.sock')
    server=media_worker.make_server(path)
    thread=threading.Thread(target=server.serve_forever);thread.start()
    try:
        duration,data=media_protocol.transcode(path,source.read_bytes())
        assert 1.9<=duration<=2.1 and 0<len(data)<=media_protocol.MAX_CLIP
        assert data[4:8]==b'ftyp'
        with pytest.raises(HTTPException) as err:
            media_protocol.transcode(path,b'invalid video')
        assert err.value.status_code==422
        # Worker remains usable after rejected input.
        assert media_protocol.transcode(path,source.read_bytes())[0]>0
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
    assert not thread.is_alive()

def test_worker_rejects_oversized_frame(tmp_path):
    path=str(tmp_path/'worker.sock')
    server=media_worker.make_server(path)
    thread=threading.Thread(target=server.serve_forever);thread.start()
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as peer:
            peer.settimeout(5);peer.connect(path)
            peer.sendall(media_protocol.REQUEST.pack(media_protocol.MAX_INPUT+1))
            response=media_protocol.receive_exact(peer,media_protocol.RESPONSE.size,media_protocol.deadline(5))
            assert media_protocol.RESPONSE.unpack(response)==(1,0,0.0)
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)


def test_transport_deadline_is_absolute():
    peer,other=socket.socketpair()
    with peer,other:
        # A past deadline is rejected before blocking on the socket.
        with pytest.raises(TimeoutError):
            media_protocol.receive_exact(peer,1,media_protocol.deadline(-1))
