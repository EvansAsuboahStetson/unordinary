"""Media parsing implementation. Run in the isolated worker, except explicit test mode."""
import json
import math
import os
import shutil
import subprocess

from fastapi import HTTPException
from .media_protocol import MAX_CLIP, MAX_SECONDS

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
