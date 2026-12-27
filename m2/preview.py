import os
import subprocess
import sys
from runner import sealed,measure,decode,parse,validate

def preview(data,kind,scan):
    with sealed(data) as source:
        observed=measure(source)
        source.seek(0)
        verdict=scan(source)
        if verdict.get("verdict")!="clean" or any(verdict.get(k)!=v for k,v in observed.items()):
            raise ValueError("scan mismatch")
        source.seek(0)
        if kind=="pdf":
            pages=parse(source,"7.4.2").get("pages")
            validate(pages)
            if not any(page["text"].strip() for page in pages):
                raise ValueError("no text")
            return dict(**observed,sheets=[dict(name="PDF",rows=[
                dict(row=page["page_number"],cells={"A":page["text"]},
                     start=0,end=len(page["text"]),uncertain=True)
                for page in pages])])
        if kind not in ("xlsx","csv"):
            raise ValueError("format")
        with os.fdopen(os.memfd_create("preview"),"w+b") as out:
            p=subprocess.run([sys.executable,"-B","/work/tabular.py",kind],env={},stdin=source,stdout=out,
                stderr=subprocess.DEVNULL,close_fds=True,timeout=30)
            if p.returncode or out.tell()>16<<20:
                raise ValueError("unsupported input")
            out.seek(0)
            sheets=decode(out.read())
        return dict(**observed,sheets=sheets)
