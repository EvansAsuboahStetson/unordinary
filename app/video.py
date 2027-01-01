"""Private, local-workspace demonstration clips. Never publish these in discovery."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
import re
import subprocess
import os
import shutil
import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from . import moderation, origin, ownership, media_protocol
# Imported for explicit host test mode; the web image contains no codec executables.
from .media_codec import _process, _probe, normalize

MAX_INPUT = media_protocol.MAX_INPUT
MAX_CLIP = media_protocol.MAX_CLIP
MAX_LIBRARY = 1024 * 1024 * 1024
MAX_HOUSEHOLD_LIBRARY = 100 * 1024 * 1024
UPLOAD_TIMEOUT = 20
_UNCHECKED = object()
MAX_SECONDS = media_protocol.MAX_SECONDS
# Bound simultaneous intake and encoding in this single-process local pilot.
_slots = BoundedSemaphore(2)
SCHEMA = """
CREATE TABLE IF NOT EXISTS video (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 duration REAL NOT NULL CHECK(duration > 0 AND duration <= 60.1),
 content BLOB NOT NULL CHECK(length(content) > 0 AND length(content) <= 12582912)
);
"""


def library_limits():
    """Logical stored bytes; no truncation or destructive migration."""
    def configured(name,default):
        value=os.getenv(name)
        if value is None:return default
        if not re.fullmatch(r'[0-9]{1,5}',value) or not 1<=int(value)<=10240:
            raise ValueError(name+' must be an integer between 1 and 10240 MiB.')
        return int(value)*1024**2
    household=configured('UNORDINARY_VIDEO_HOUSEHOLD_MIB',MAX_HOUSEHOLD_LIBRARY)
    total=configured('UNORDINARY_VIDEO_LIBRARY_MIB',MAX_LIBRARY)
    if household>total and (os.getenv('UNORDINARY_VIDEO_HOUSEHOLD_MIB') is not None or os.getenv('UNORDINARY_VIDEO_LIBRARY_MIB') is not None):
        raise ValueError('Household video storage cannot exceed total video storage.')
    return household,total

def process_upload(source,target):
    path=os.getenv('UNORDINARY_MEDIA_SOCKET')
    if path:
        # A configured but unavailable worker MUST NOT trigger a local fallback.
        with source.open('rb') as handle:
            raw=handle.read(MAX_INPUT+1)
        return media_protocol.transcode(path,raw)
    if os.getenv('UNORDINARY_TEST_IN_PROCESS_VIDEO')=='1':
        return normalize(source,target)
    raise HTTPException(503,'Video processing is unavailable. Start the isolated media worker.')

def initialize(store):
    library_limits()
    if store.is_postgres:
        return  # Included in the PostgreSQL schema migration.
    with store.connection() as conn:
        conn.execute(SCHEMA)
        origin.initialize(conn)
        conn.execute('''CREATE TABLE IF NOT EXISTS video_generation (
            experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
            owner_scope TEXT NOT NULL, generation INTEGER NOT NULL,
            PRIMARY KEY(experience_id,owner_scope))''')


def _experience(conn, experience_id):
    row = conn.execute('SELECT status,parent_id FROM experience WHERE id=?', (experience_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Experience not found.')
    return row


def _kind(experience):
    if experience['status'] == 'editorial':
        return 'tried'
    return 'remix' if experience['parent_id'] else 'demonstration'


def _authorize_change(conn,experience_id,actor):
    experience=_experience(conn,experience_id)
    if actor is not None and experience['status']!='editorial':
        ownership.require_owner(conn,actor,experience_id)
    return experience

def _generation_scope(experience,actor):
    return actor if actor is not None and experience['status']=='editorial' else ''

def _generation(conn,id,experience,actor):
    scope=_generation_scope(experience,actor)
    row=conn.execute('SELECT generation FROM video_generation WHERE experience_id=? AND owner_scope=?',(id,scope)).fetchone()
    return row[0] if row else 0

def _bump_generation(conn,id,experience,actor):
    scope=_generation_scope(experience,actor)
    conn.execute("""INSERT INTO video_generation VALUES(?,?,1)
        ON CONFLICT(experience_id,owner_scope) DO UPDATE SET generation=video_generation.generation+1""",(id,scope))

def _metadata(conn,experience_id,actor):
    experience = _experience(conn, experience_id)
    if actor is not None and experience['status']!='editorial' and not ownership.owns(conn,actor,experience_id):
        if origin.visible(conn,experience_id) is None:
            raise HTTPException(404,'Experience not found.')
        return {'kind':_kind(experience),'visibility':'household_private','video':None,'editable':False,'private_to_other':True}
    result={'kind': _kind(experience), 'visibility': 'local_only' if actor is None else 'household_private', 'video': origin.clip(conn,experience_id,actor)}
    if experience['status']=='pending' and moderation.state(conn,experience_id)['review_state'] in ('approved','rejected'):
        result['editable']=False
        if actor is not None and result['video'] is not None:result['withdrawable']=True
    return result

def metadata(store,experience_id,actor=None):
    with store.connection() as conn:
        conn.execute('BEGIN')
        return _metadata(conn,experience_id,actor)

def upload_snapshot(store,experience_id,actor):
    with store.connection() as conn:
        conn.execute('BEGIN')
        experience=_authorize_change(conn,experience_id,actor)
        return _metadata(conn,experience_id,actor),_generation(conn,experience_id,experience,actor)

def save(store, experience_id, duration, content, actor=None, *, expected_version=_UNCHECKED, expected_generation=_UNCHECKED):
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        experience=_authorize_change(conn,experience_id,actor)
        personal=actor is not None and experience['status']=='editorial'
        moderation.before_video_change(conn,experience_id)
        household_limit,library_limit=library_limits()
        canonical=conn.execute('SELECT coalesce(sum(length(content)),0) FROM video').fetchone()[0]
        trials=conn.execute('SELECT coalesce(sum(length(content)),0) FROM household_trial_video').fetchone()[0]
        previous=origin.clip(conn,experience_id,actor)
        actual=previous['version_id'] if previous else None
        if expected_generation is not _UNCHECKED and expected_generation!=_generation(conn,experience_id,experience,actor):
            raise HTTPException(409,'The video changed during processing. Reload before uploading again.')
        if expected_version is not _UNCHECKED and expected_version!=actual:
            raise HTTPException(409,'The video changed during processing. Reload before uploading again.')
        if actor is not None:
            own=conn.execute('SELECT coalesce(sum(length(v.content)),0) FROM video v JOIN experience_owner o ON o.experience_id=v.experience_id WHERE o.household_id=?',(actor,)).fetchone()[0]
            own+=conn.execute('SELECT coalesce(sum(length(content)),0) FROM household_trial_video WHERE household_id=?',(actor,)).fetchone()[0]
            if own-(previous['size'] if previous else 0)+len(content)>household_limit:
                raise HTTPException(507,'This household has reached its private video storage limit.')
        if canonical+trials-(previous['size'] if previous else 0)+len(content)>library_limit:
            raise HTTPException(507,'Local video storage is full. Remove a clip before uploading another.')
        if personal:
            conn.execute("""INSERT INTO household_trial_video(household_id,experience_id,version_id,duration,content)
                VALUES(?,?,?,?,?) ON CONFLICT(household_id,experience_id) DO UPDATE SET
                version_id=excluded.version_id,duration=excluded.duration,content=excluded.content""",
                (actor,experience_id,uuid.uuid4().hex,duration,content))
        else:
            conn.execute('INSERT INTO video(experience_id,duration,content) VALUES(?,?,?) ON CONFLICT(experience_id) DO UPDATE SET duration=excluded.duration,content=excluded.content', (experience_id, duration, content))
            origin.new_video_version(conn,experience_id)
        _bump_generation(conn,experience_id,experience,actor)
    return metadata(store, experience_id,actor)

def playback(content, range_header):
    size = len(content)
    headers = {'Accept-Ranges': 'bytes'}
    if range_header is None:
        return Response(content, media_type='video/mp4', headers=headers)
    match = re.fullmatch(r'bytes=(\d{0,12})-(\d{0,12})', range_header)
    if match and (match[1] or match[2]):
        if not match[1]:
            start, end = max(0, size - int(match[2])), size - 1
        else:
            start, end = int(match[1]), min(size - 1, int(match[2])) if match[2] else size - 1
        if 0 <= start <= end < size:
            headers['Content-Range'] = f'bytes {start}-{end}/{size}'
            return Response(content[start:end+1], status_code=206, media_type='video/mp4', headers=headers)
    headers['Content-Range'] = f'bytes */{size}'
    return Response(status_code=416, headers=headers)


def router(store,require_actor=lambda:None, *, uploads_enabled):
    api = APIRouter(prefix='/api/local/videos')

    @api.get('/{experience_id}')
    def get_metadata(experience_id: str,actor=Depends(require_actor)):
        return metadata(store, experience_id,actor)

    @api.put('/{experience_id}')
    async def upload(experience_id: str, request: Request,actor=Depends(require_actor)):
        if not uploads_enabled:
            raise HTTPException(403, "Video uploads are disabled for this installation.")
        if request.headers.get('x-adult-confirmation') != 'yes':
            raise HTTPException(403, 'An adult must confirm the video privacy guidance.')
        if request.headers.get('content-type', '').split(';')[0] not in {'video/mp4', 'video/quicktime', 'video/webm', 'application/octet-stream'}:
            raise HTTPException(415, 'Upload an MP4, MOV or WebM video.')
        current,generation=await run_in_threadpool(upload_snapshot,store,experience_id,actor)
        if current.get('private_to_other'):
            raise HTTPException(404,'Experience not found in your household.')
        if current.get('editable') is False:
            raise HTTPException(409,'This reviewed clip is locked.')
        try:
            length = int(request.headers.get('content-length', '0'))
        except ValueError:
            raise HTTPException(400, 'Invalid content length.')
        if length < 0:
            raise HTTPException(400, 'Invalid content length.')
        if length > MAX_INPUT:
            raise HTTPException(413, 'Video must be 20 MB or less.')
        if not _slots.acquire(blocking=False):
            raise HTTPException(503, 'Video processing is busy. Try again shortly.')
        try:
            with TemporaryDirectory(prefix='unordinary-video-') as directory:
                source, target = Path(directory)/'input', Path(directory)/'output.mp4'
                total = 0
                try:
                    async with asyncio.timeout(UPLOAD_TIMEOUT):
                        with source.open('wb') as handle:
                            async for chunk in request.stream():
                                total += len(chunk)
                                if total > MAX_INPUT:
                                    raise HTTPException(413, 'Video must be 20 MB or less.')
                                handle.write(chunk)
                except TimeoutError:
                    raise HTTPException(408,'Video intake timed out. Try again.')
                if total == 0:
                    raise HTTPException(422, 'Choose a video first.')
                duration, content = await run_in_threadpool(process_upload, source, target)
                expected=current['video']['version_id'] if current['video'] else None
                return await run_in_threadpool(save, store, experience_id, duration, content,actor,expected_version=expected,expected_generation=generation)
        finally:
            _slots.release()

    @api.get('/{experience_id}/content')
    def stream(experience_id: str, request: Request, version_id: str | None = None,actor=Depends(require_actor)):
        with store.connection() as conn:
            return playback(origin.versioned_bytes(conn,experience_id,version_id,actor), request.headers.get('range'))

    @api.delete('/{experience_id}')
    def delete(experience_id: str, request: Request,actor=Depends(require_actor)):
        if request.headers.get('x-adult-confirmation') != 'yes':
            raise HTTPException(403, 'Adult confirmation required.')
        with store.connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            experience=_authorize_change(conn,experience_id,actor)
            _bump_generation(conn,experience_id,experience,actor)
            if actor is not None and experience['status']=='pending':
                row=moderation.state(conn,experience_id)
                if row['review_state'] in ('approved','rejected'):
                    removed=conn.execute('DELETE FROM video WHERE experience_id=?',(experience_id,))
                    if removed.rowcount:
                        moderation.write_state(conn,experience_id,row['review_state'],row['review_reason'],row['review_version']+1)
                        moderation.log(conn,experience_id,'creator','withdraw_video','Owner withdrew private clip')
                    return {'deleted':True}
            moderation.before_video_change(conn,experience_id)
            if actor is not None and experience['status']=='editorial':
                conn.execute('DELETE FROM household_trial_video WHERE household_id=? AND experience_id=?',(actor,experience_id))
            else:
                conn.execute('DELETE FROM video WHERE experience_id=?', (experience_id,))
        return {'deleted': True}

    return api
