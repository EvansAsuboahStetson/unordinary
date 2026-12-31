"""Single-job media worker. Dedicated Docker service; no database or network."""
import logging
import os
import socketserver
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException
from .environment import require_development_environment
from . import media_codec, media_protocol as wire

SOCKET_PATH='/run/unordinary-media/worker.sock'

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        peer=self.request
        until=wire.deadline(wire.TRANSFER_TIMEOUT)
        try:
            length,=wire.REQUEST.unpack(wire.receive_exact(peer,wire.REQUEST.size,until))
            if not 0<length<=wire.MAX_INPUT:
                wire.send_exact(peer,wire.RESPONSE.pack(1,0,0.0),until)
                return
            raw=wire.receive_exact(peer,length,until)
        except (OSError,EOFError):
            return
        try:
            with TemporaryDirectory(prefix='unordinary-media-',dir='/tmp') as directory:
                source=Path(directory)/'source'
                target=Path(directory)/'output.mp4'
                source.write_bytes(raw)
                del raw
                duration,content=media_codec.normalize(source,target)
            until=wire.deadline(wire.TRANSFER_TIMEOUT)
            wire.send_exact(peer,wire.RESPONSE.pack(0,len(content),duration),until)
            wire.send_exact(peer,content,until)
        except HTTPException as exc:
            status=1 if exc.status_code==422 else 2
            self.reply_error(peer,status)
        except OSError:
            self.reply_error(peer,2)
        except Exception:
            # Do not emit raw parser stderr, bytes, input values or paths.
            logging.error('Media job failed unexpectedly.')
            self.reply_error(peer,2)

    @staticmethod
    def reply_error(peer,status):
        try:wire.send_exact(peer,wire.RESPONSE.pack(status,0,0.0),wire.deadline(2))
        except OSError:pass

class Server(socketserver.UnixStreamServer):
    request_queue_size=2
    def handle_error(self,request,client_address):
        logging.error('Media connection failed.')

def make_server(path=SOCKET_PATH):
    # Only a fixed operator-selected socket path, never a request field.
    # An old socket can remain after an unclean worker restart.
    try:
        mode=os.lstat(path).st_mode
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISSOCK(mode):
            raise RuntimeError('Media socket path is not a socket.')
        os.unlink(path)
    server=Server(path,Handler)
    os.chmod(path,0o660)
    return server

def main():
    require_development_environment()
    # Compose runs one worker replica; no TCP listener or shared data mount.
    with make_server() as server:
        server.serve_forever()

if __name__=='__main__':
    main()
