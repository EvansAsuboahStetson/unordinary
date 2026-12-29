"""Small bounded binary protocol shared by the web service and media worker.

No identity, credentials, paths, filenames or caller-controlled commands cross
this boundary. The reply is a status, byte length, duration and optional MP4.
"""
import math
import socket
import struct
import time

from fastapi import HTTPException

MAX_INPUT = 20 * 1024 * 1024
MAX_CLIP = 12 * 1024 * 1024
MAX_SECONDS = 60
REQUEST = struct.Struct('!I')
RESPONSE = struct.Struct('!BId')
# Two bounded web upload slots may queue behind one worker. Allow for at
# most two 80-second normalization budgets plus bounded socket transfers.
CLIENT_TIMEOUT = 200
TRANSFER_TIMEOUT = 20

def deadline(seconds):
    return time.monotonic()+seconds

def remaining(until):
    left=until-time.monotonic()
    if left<=0:raise TimeoutError('Media transport deadline exceeded.')
    return left

def receive_exact(peer,length,until):
    data=bytearray()
    while len(data)<length:
        peer.settimeout(remaining(until))
        chunk=peer.recv(min(65536,length-len(data)))
        if not chunk:raise EOFError('Incomplete media frame.')
        data.extend(chunk)
    return bytes(data)

def send_exact(peer,data,until):
    peer.settimeout(remaining(until))
    peer.sendall(data)

def transcode(path,raw):
    if not 0<len(raw)<=MAX_INPUT:
        raise HTTPException(422,'Choose a video between 1 byte and 20 MB.')
    until=deadline(CLIENT_TIMEOUT)
    unavailable='Video processing is unavailable. Try again shortly.'
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as peer:
            peer.settimeout(min(5,remaining(until)))
            peer.connect(path)
            send_exact(peer,REQUEST.pack(len(raw)),until)
            send_exact(peer,raw,until)
            status,length,duration=RESPONSE.unpack(receive_exact(peer,RESPONSE.size,until))
            if status in (1,2) and length==0 and duration==0:
                if status==1:
                    raise HTTPException(422,'Could not process this video. Try another short MP4, MOV or WebM clip.')
                raise HTTPException(503,unavailable)
            if status!=0 or not 8<=length<=MAX_CLIP or not math.isfinite(duration) or not 0<duration<=60.1:
                raise ValueError('Invalid media reply.')
            content=receive_exact(peer,length,until)
            # This fixed-offset check is not media parsing. Never run ffprobe
            # on the web side or trust a worker-supplied path or MIME type.
            if content[4:8]!=b'ftyp':raise ValueError('Invalid output envelope.')
            return duration,content
    except (OSError,EOFError,ValueError,struct.error) as exc:
        raise HTTPException(503,unavailable) from exc
