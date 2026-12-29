"""Private, local-workspace demonstration clips. Never publish these in discovery."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
import json
import math
import re
import subprocess
import os
import shutil
import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from . import moderation, origin, ownership

MAX_INPUT = 20 * 1024 * 1024
MAX_CLIP = 12 * 1024 * 1024
MAX_LIBRARY = 100 * 1024 * 1024
MAX_HOUSEHOLD_LIBRARY = 25 * 1024 * 1024
UPLOAD_TIMEOUT = 20
_UNCHECKED = object()
MAX_SECONDS = 60
# Bound simultaneous intake and encoding in this single-process local pilot.
_slots = BoundedSemaphore(2)
SCHEMA = """
CREATE TABLE IF NOT EXISTS video (
 experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE,
 duration REAL NOT NULL CHECK(duration > 0 AND duration <= 60.1),
 content BLOB NOT NULL CHECK(length(content) > 0 AND length(content) <= 12582912)
);
"""


def initialize(store):
    with store.connection() as conn:
        conn.execute(SCHEMA)
        origin.initialize(conn)
        conn.execute('''CREATE TABLE IF NOT EXISTS video_generation (
            experience_id TEXT NOT NULL REFERENCES experience(id) ON DELETE CASCADE,
            owner_scope TEXT NOT NULL, generation INTEGER NOT NULL,
            PRIMARY KEY(experience_id,owner_scope))''')


def _process(args, timeout):
    try:
        executable=shutil.which(args[0])
        if executable is None:raise FileNotFoundError(args[0])
        return subprocess.run([executable,*args[1:]], check=True, capture_output=True, timeout=timeout,
                              env={'PATH':os.defpath,'LANG':'C.UTF-8','HOME':'/nonexistent'}).stdout
    except FileNotFoundError as exc:
        raise HTTPException(503, 'Video processing is unavailable. Install FFmpeg and ffprobe.') from exc
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise HTTPException(422, 'Could not process this video. Try another short MP4, MOV or WebM clip.') from exc


def _probe(path):
    try:
        info = json.loads(_process([
            'ffprobe', '-v', 'error', '-max_alloc', '134217728',
            '-protocol_whitelist', 'file', '-format_whitelist', 'mov,matroska,webm',
            '-show_entries', 'format=duration:stream=codec_type,width,height:stream_disposition=attached_pic',
            '-of', 'json', str(path)], 10))
        duration = float(info['format']['duration'])
        streams = [s for s in info['streams'] if s['codec_type'] == 'video' and not s.get('disposition', {}).get('attached_pic')]
        if len(streams) != 1 or not math.isfinite(duration):
            raise ValueError('Invalid streams')
        w, h = streams[0]['width'], streams[0]['height']
        if not (2 <= w <= 4096 and 2 <= h <= 4096):
            raise ValueError('Unsupported dimensions')
        return duration
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, 'Choose a playable video with one video track, up to 4K.') from exc


def normalize(source, target):
    duration = _probe(source)
    if not 1 <= duration <= MAX_SECONDS:
        raise HTTPException(422, 'Choose a clip between 1 and 60 seconds.')
    _process([
        'ffmpeg', '-nostdin', '-v', 'error', '-max_alloc', '134217728',
        '-protocol_whitelist', 'file', '-format_whitelist', 'mov,matroska,webm',
        '-threads', '1', '-i', str(source), '-map', '0:V:0', '-an', '-sn', '-dn',
        '-map_metadata', '-1', '-map_chapters', '-1', '-filter_threads', '1',
        '-vf', "scale=w='min(960,iw)':h='min(960,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
        '-r', '24', '-c:v', 'libx264', '-threads', '1', '-preset', 'fast', '-crf', '26',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-t', '60', '-fs', str(MAX_CLIP),
        '-f', 'mp4', str(target)], 60)
    size = target.stat().st_size
    if not 0 < size <= MAX_CLIP:
        raise HTTPException(422, 'Processed clip is too large. Try a shorter clip.')
    encoded_duration = _probe(target)
    if not 0 < encoded_duration <= 60.1 or abs(encoded_duration - duration) > 0.5:
        raise HTTPException(422, 'The entire clip could not be processed. Try a shorter clip.')
    return round(encoded_duration, 3), target.read_bytes()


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
        ON CONFLICT(experience_id,owner_scope) DO UPDATE SET generation=generation+1""",(id,scope))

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
            if own-(previous['size'] if previous else 0)+len(content)>MAX_HOUSEHOLD_LIBRARY:
                raise HTTPException(507,'This household has reached its private video storage limit.')
        if canonical+trials-(previous['size'] if previous else 0)+len(content)>MAX_LIBRARY:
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


def router(store,require_actor=lambda:None):
    api = APIRouter(prefix='/api/local/videos')

    @api.get('/{experience_id}')
    def get_metadata(experience_id: str,actor=Depends(require_actor)):
        return metadata(store, experience_id,actor)

    @api.put('/{experience_id}')
    async def upload(experience_id: str, request: Request,actor=Depends(require_actor)):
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
                duration, content = await run_in_threadpool(normalize, source, target)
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
