"""Clamd over a private Unix socket. Each scan pins the active signature snapshot."""
import calendar
from hashlib import sha256
import socket
import struct
import time


def scan(source,path="/run/scan/clamd.sock"):
    deadline=time.monotonic()+30
    def remaining():
        seconds=deadline-time.monotonic()
        if seconds<=0:
            raise TimeoutError
        return seconds

    def request(command,digest=None):
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(remaining())
            sock.connect(path)
            sock.sendall(b"z"+command+b"\0")
            if digest is not None:
                source.seek(0)
                while data:=source.read(65536):
                    sock.settimeout(remaining())
                    sock.sendall(struct.pack(">I",len(data))+data)
                    digest.update(data)
                sock.sendall(bytes(4))
            response=bytearray()
            while len(response)<1024:
                sock.settimeout(remaining())
                data=sock.recv(1024-len(response))
                if not data:
                    break
                response.extend(data)
                if response.endswith(b"\0"):
                    return response[:-1].decode("ascii")
            raise ValueError

    def version():
        engine,number,date=request(b"VERSION").split("/")
        stamp=calendar.timegm(time.strptime(date,"%a %b %d %H:%M:%S %Y"))
        if (engine!="ClamAV 1.5.5" or not number.isdecimal() or not 0<=time.time()-stamp<=86400):
            raise ValueError
        return number+"@"+str(stamp)

    before=version()
    digest=sha256()
    response=request(b"INSTREAM",digest)
    if version()!=before:
        raise ValueError
    if response=="stream: OK":
        verdict="clean"
    elif response.startswith("stream: ") and response.endswith(" FOUND"):
        verdict="infected"
    else:
        raise ValueError
    return dict(engine="ClamAV",engine_version="1.5.5",signature_version=before,
                verdict=verdict,sha256=digest.hexdigest(),size_bytes=source.tell())
