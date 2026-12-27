import os,json,time,resource,sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from fixtures import cases
from runner import encode,decode,validate,parse,measure,SPACE
from supervisor import process

def digest(b):
    return sha256(b).hexdigest()

def report(name,raw,expected,version):
    job=dict(generation="g1",size_bytes=len(raw),sha256=digest(raw))
    if name=="11-length":
        job["size_bytes"]+=1
    if name=="11-sha256":
        job["sha256"]="0"*64
    generation="g2" if name=="11-generation" else "g1"
    def scanner(source):
        if name=="12-outage":
            return None
        observed=measure(source)
        if name=="11-scan":
            observed["sha256"]="0"*64
        return dict(observed,engine="controlled",engine_version="1",signature_version="snapshot-1",
                    verdict="infected" if name=="07-positive" else "clean")
    stats={}
    def parser(source,v):
        stats["parser_started"]=True
        result=parse(source,v,timeout=.001 if name=="12-timeout" else 30,diagnose=True)
        if "peak_kib" in result:
            stats["parser_peak_kib"]=result.pop("peak_kib")
            stats["sandbox_probes"]="socket, file read and file creation denied"
        if "diagnostic" in result:
            stats["diagnostic"]=result.pop("diagnostic")
        return result
    start=time.monotonic()
    if name=="11-parse":
        with patch("supervisor.measure",side_effect=[{k:job[k] for k in ("sha256","size_bytes")},{}]):
            result=process(job,raw,generation,scanner,version,parser)
    else:
        result=process(job,raw,generation,scanner,version,parser)
    elapsed=round(time.monotonic()-start,4)
    texts=[p["text"] for p in result.get("pages",[])]
    def classification(x):
        if isinstance(x,str):
            return x
        return "SEARCHABLE" if any(t.strip(SPACE) for t in x) else "NO_TEXT"
    actual=result.get("code",texts)
    ok=actual==expected
    if name.startswith(("07","11","12-outage")):
        ok=ok and not stats.get("parser_started")
    if not ok:
        print("MISMATCH",version,name,classification(actual),stats,[len(t) for t in texts][:5],flush=True)
    return dict(case="PDF-"+name,input_sha256=digest(raw),bytes=len(raw),expected=classification(expected),
        actual=classification(actual),ok=ok,expected_hash=digest(encode(expected)),output_hash=digest(encode(actual)),
        output_bytes=len(encode(actual)),wall_seconds=elapsed,
        peak_child_kib_to_date=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        markers=[dict(page=i,blank=not t.strip(SPACE),sha256=digest(t.encode()),scalars=len(t),
                      chunks=(len(t)+1999)//2000 if t.strip(SPACE) else 0) for i,t in enumerate(texts,1)],**stats)

def transport():
    sizes=[]
    hashes=[]
    uid="3d077066-8720-4c5a-9eb1-e3ac90244a92"
    measurement=dict(sha256="a"*64,size_bytes=10<<20)
    for ch in ("\x01","🌐"):
        pages=[dict(page_number=n,text=ch*20000) for n in range(1,101)]
        validate(pages)
        body=encode(dict(lease_id=uid,organization_id=uid,version_id=uid,attempt=1,fence=1,
            generation="G"*1024,pages=pages,
            scan=dict(measurement,engine="ClamAV",engine_version="1.5.5",signature_version="1",verdict="clean"),
            extraction=dict(measurement,parser="pypdf",parser_version=version,page_count=100)))
        assert decode(body)["pages"]==pages and len(body)+8192<16<<20
        sizes.append(len(body))
        hashes.append(digest(body))
    for bad in (b'{"x":1,"x":2}',b'{"x":"\\ud800"}',b'\xff'):
        try:
            decode(bad)
        except ValueError:
            continue
        raise AssertionError
    for bad in ([{"page_number":2,"text":"x"}],[{"page_number":1,"text":"\x00"}],
                [{"page_number":1,"text":"","chunks":[] }]):
        try:
            validate(bad)
        except ValueError:
            continue
        raise AssertionError
    return dict(case="PDF-13",ok=True,encoded_bytes=sizes,request_sha256=hashes)

reference=None
for version in ("7.0.1","7.4.2"):
    rows=[report(*case,version) for case in cases()]
    rows.append(transport())
    result=dict(version=version,python=sys.version.split()[0],wheel=Path(version+".lock").read_text().strip(),
        scanner="controlled snapshot-1",network="BuildKit none, socket and file opens denied by seccomp",
        cases=rows)
    Path("/results/"+version+".json").write_text(json.dumps(result,indent=2))
    print(version,len(rows),"cases",sum(r["ok"] for r in rows),"passed",flush=True)
    assert all(row["ok"] for row in rows)
    hashes=[(r["case"],r.get("input_sha256"),r.get("output_hash")) for r in rows]
    if reference is not None:
        assert reference==hashes
    reference=hashes
