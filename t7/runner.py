import fcntl
import hashlib
import json
import os
import subprocess
import sys
from contextlib import contextmanager

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode("utf8")

def decode(raw):
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):
            raise ValueError
        return dict(pairs)
    result=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    encode(result)
    return result

@contextmanager
def sealed(data):
    if not 0<len(data)<=10<<20:
        raise ValueError
    with os.fdopen(os.memfd_create("input",os.MFD_ALLOW_SEALING|os.MFD_CLOEXEC),"wb",buffering=0) as f:
        if f.write(data)!=len(data):
            raise OSError
        fcntl.fcntl(f,fcntl.F_ADD_SEALS,fcntl.F_SEAL_WRITE|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_GROW|fcntl.F_SEAL_SEAL)
        with open("/proc/self/fd/"+str(f.fileno()),"rb",buffering=0) as source:
            yield source

def measure(source):
    source.seek(0)
    digest=hashlib.file_digest(source,"sha256")
    source.seek(0)
    return dict(size_bytes=os.fstat(source.fileno()).st_size,sha256=digest.hexdigest())

def parse(source,version,timeout=30,diagnose=False):
    source.seek(0)
    with os.fdopen(os.memfd_create("result"),"w+b") as output:
        args=[sys.executable,"-I","-B","/work/parse_pdf.py",version]
        try:
            proc=subprocess.run(args+(["test"] if diagnose else []),stdin=source,stdout=output,
                env={},stderr=subprocess.DEVNULL,timeout=timeout,close_fds=True)
        except subprocess.TimeoutExpired:
            return {"code":"PARSER_TIMEOUT"}
        if proc.returncode or output.tell()>16<<20:
            return {"code":"RESOURCE_LIMIT" if proc.returncode<0 else "INVALID_RESULT"}
        output.seek(0)
        return decode(output.read())

SPACE="\t\n\v\f\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"

def validate(pages):
    if not isinstance(pages,list) or not 1<=len(pages)<=100:
        raise ValueError
    total=0
    for n,p in enumerate(pages,1):
        if set(p)!={"page_number","text"} or type(p["page_number"])!=int or p["page_number"]!=n:
            raise ValueError
        text=p["text"]
        if not isinstance(text,str) or "\0" in text or len(text)>100000:
            raise ValueError
        text.encode()
        total+=len(text)
    if total>2000000:
        raise ValueError
