"""Smoke test the actual HTTP server, separate from in-process ASGI tests."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
import httpx


def test_live_http(tmp_path):
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    env = os.environ | {'UNORDINARY_DB': str(tmp_path / 'live.sqlite')}
    proc = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(port)], cwd=Path(__file__).parents[1], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=url, timeout=2, trust_env=False) as client:
            for _ in range(100):
                try:
                    if client.get('/api/health').status_code == 200:
                        break
                except httpx.TransportError:
                    time.sleep(.1)
            else:
                raise AssertionError('HTTP server failed to start')
            assert 'unordinary' in client.get('/').text
            assert client.get('/static/app.js').status_code == 200
            assert len(client.get('/api/experiences').json()) == 50
            assert client.put('/api/experiences/cup-kingdom/completed', headers={'Origin': url}).status_code == 200
            assert client.get('/api/workshop').json()['completed'][0]['id'] == 'cup-kingdom'
    finally:
        proc.terminate()
        proc.wait(timeout=10)
