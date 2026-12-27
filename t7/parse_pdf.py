"""Linux x86-64 parser subprocess. Only stdin and a bounded JSON output survive."""
import codecs
import ctypes as c
import errno
import json
import logging
import os
import resource
import socket
import sys
import zlib


def confine():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    for kind,limit in [(resource.RLIMIT_AS,512<<20),(resource.RLIMIT_CPU,30),
                       (resource.RLIMIT_CORE,0),(resource.RLIMIT_FSIZE,16<<20)]:
        resource.setrlimit(kind,(limit,limit))
    if os.geteuid()==0 or os.uname().machine!="x86_64":
        raise RuntimeError
    # Classic BPF seccomp allowlist for CPython after imports. No open, socket,
    # clone, exec, ptrace or namespace operations. No writable scratch directory.
    class Op(c.Structure):
        _fields_=[("op",c.c_ushort),("yes",c.c_ubyte),("no",c.c_ubyte),("k",c.c_uint)]
    class Program(c.Structure):
        _fields_=[("len",c.c_ushort),("ops",c.POINTER(Op))]
    accept=Op(6,0,0,0x7fff0000)
    ops=[Op(32,0,0,4),Op(21,1,0,0xc000003e),Op(6,0,0,0x80000000),Op(32,0,0,0)]
    for number in (0,1,3,5,8,9,10,11,12,13,14,15,16,17,20,24,25,28,35,39,60,
                   72,96,97,98,102,104,107,108,131,158,186,202,204,218,228,231,262,273,302,318):
        ops.extend((Op(21,0,1,number),accept))
    ops.append(Op(6,0,0,0x50000|errno.EPERM))
    buf=(Op*len(ops))(*ops)
    libc=c.CDLL(None)
    if libc.prctl(38,1,0,0,0) or libc.prctl(22,2,c.byref(Program(len(buf),buf)),0,0):
        raise RuntimeError
    for probe in (socket.socket,lambda:os.open("/tmp/blocked",os.O_CREAT|os.O_WRONLY,0o600),
                  lambda:os.open("/etc/passwd",os.O_RDONLY)):
        try:
            probe()
        except PermissionError:
            continue
        raise RuntimeError


class Rejected(Exception):
    pass


DENIED=set("""/JS /JavaScript /OpenAction /AA /Launch /EmbeddedFiles /EmbeddedFile /EF /AF
 /FileAttachment /RichMedia /RichMediaContent /Movie /Sound /3D /Screen /GoToR /GoToE
 /SubmitForm /ImportData /AcroForm /XFA /Filespec /URL /Rendition /Collection /FDF /Ref""".split())


def inspect_pdf(source):
    if source.read(5)!=b"%PDF-":
        raise Rejected("INVALID_PDF")
    source.seek(0)
    doc=PdfReader(source,strict=True)
    if doc.is_encrypted:
        raise Rejected("ENCRYPTED")
    seen=set()
    remaining=50<<20
    def visit(obj):
        nonlocal remaining
        if isinstance(obj,IndirectObject):
            key=(obj.idnum,obj.generation)
            if key in seen:
                return
            seen.add(key)
            obj=obj.get_object()
            if obj is None:
                raise Rejected("INVALID_PDF")
        if isinstance(obj,list):
            for member in obj:
                visit(member)
        elif isinstance(obj,dict):
            if DENIED.intersection(obj) or any(isinstance(v,NameObject) and v in DENIED for v in obj.values()):
                raise Rejected("ACTIVE_CONTENT")
            if "/F" in obj and (isinstance(obj,StreamObject) or not isinstance(obj["/F"],int)):
                raise Rejected("ACTIVE_CONTENT")
            if "/A" in obj:
                action=obj["/A"]
                if (obj.get("/Subtype")!="/Link" or not isinstance(action,dict)
                    or action.get("/S")!="/URI" or "/Next" in action):
                    raise Rejected("ACTIVE_CONTENT")
            if "/URI" in obj:
                url=obj["/URI"]
                if obj.get("/S")!="/URI" or not isinstance(url,str) or not url.lower().startswith(("https://","http://")):
                    raise Rejected("ACTIVE_CONTENT")
            if isinstance(obj,StreamObject):
                remaining-=len(obj.get_data())
                if remaining<0:
                    raise Rejected("RESOURCE_LIMIT")
            for value in obj.values():
                visit(value)
    visit(doc.trailer)
    for generation,entries in doc.xref.items():
        for number,offset in entries.items():
            if number and offset and not doc.xref_free_entry.get(generation,{}).get(number,False):
                visit(IndirectObject(number,generation,doc))
    for number in doc.xref_objStm:
        visit(IndirectObject(number,0,doc))
    count=len(doc.pages)
    if not count or doc.root_object["/Pages"]["/Count"]!=count:
        raise Rejected("INVALID_PDF")
    if count>100:
        raise Rejected("RESOURCE_LIMIT")
    pages=[]
    total=0
    for n,page in enumerate(doc.pages,1):
        text=page.extract_text()
        total+=len(text)
        if len(text)>100000 or total>2000000:
            raise Rejected("RESULT_LIMIT")
        if "\x00" in text:
            raise Rejected("INVALID_RESULT")
        text.encode("utf8")
        pages.append(dict(page_number=n,text=text))
    return dict(pages=pages)


if __name__=="__main__":
    version=sys.argv[1]
    if version not in ("7.0.1","7.4.2"):
        raise SystemExit(2)
    sys.path.insert(0,"/opt/"+version)
    import pypdf
    import pypdf.filters
    # Resolve lazy imports against a trusted empty template before seccomp.
    import io
    writer=pypdf.PdfWriter()
    writer.add_blank_page(72,72)
    ready=io.BytesIO()
    writer.write(ready)
    pypdf.PdfReader(ready,strict=True).pages[0].extract_text()
    from pypdf import PdfReader
    from pypdf.generic import StreamObject,IndirectObject,NameObject
    if pypdf.__version__!=version:
        raise SystemExit(2)
    for encoding in ("utf-16-be","utf-16-le","cp1252","charmap","latin1","ascii","unicode_escape","utf8"):
        codecs.lookup(encoding)
    logging.disable(logging.CRITICAL)
    confine()
    try:
        result=inspect_pdf(sys.stdin.buffer)
    except Rejected as exc:
        result={"code":str(exc)}
    except (MemoryError,RecursionError,OverflowError):
        result={"code":"RESOURCE_LIMIT"}
    except Exception as exc:
        result={"code":"INVALID_PDF"}
        if len(sys.argv)>2:
            result["diagnostic"]=type(exc).__name__
    if len(sys.argv)>2:
        result["peak_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    sys.stdout.buffer.write(json.dumps(result,ensure_ascii=False,separators=(",",":")).encode())
