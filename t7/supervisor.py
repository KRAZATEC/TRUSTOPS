"""Trusted supervisor. No storage credentials, SQL access or parsing in this process."""
from runner import sealed,measure,parse,validate,encode

def process(lease,data,generation,scan,version,parser=parse):
    expected={k:lease[k] for k in ("size_bytes","sha256")}
    observations={}
    def fail(stage,code):
        return dict(stage=stage,code=code,**observations)
    if generation!=lease["generation"] or not generation or generation.strip().lower()=="null" or len(data)!=expected["size_bytes"]:
        return fail("read","DIGEST_MISMATCH")
    if not 1<=len(data)<=10<<20:
        return fail("read","RESOURCE_LIMIT")
    with sealed(data) as source:
        if measure(source)!=expected:
            return fail("read","DIGEST_MISMATCH")
        if not data.startswith(b"%PDF-"):
            return fail("read","INVALID_PDF")
        try:
            observed=scan(source)
        except (OSError,TimeoutError,ValueError):
            return fail("scan","SCANNER_UNAVAILABLE")
        if not observed or observed["verdict"] not in ("clean","infected"):
            return fail("scan","SCANNER_UNAVAILABLE")
        observations["scan"]=observed
        if any(observed.get(k)!=v for k,v in expected.items()):
            return fail("scan","DIGEST_MISMATCH")
        if observed["verdict"]=="infected":
            return fail("scan","MALWARE")
        measured=measure(source)
        if measured!=expected:
            return fail("parse","DIGEST_MISMATCH")
        try:
            result=parser(source,version)
            if set(result)=={"code"} and result["code"] in {
                "ACTIVE_CONTENT","ENCRYPTED","INVALID_PDF","PARSER_TIMEOUT","RESOURCE_LIMIT",
                "RESULT_LIMIT","INVALID_RESULT"}:
                return fail("parse",result["code"])
            if set(result)!={"pages"}:
                return fail("parse","INVALID_RESULT")
            validate(result["pages"])
        except (ValueError,TypeError,KeyError,RecursionError):
            return fail("parse","INVALID_RESULT")
        observations["extraction"]=dict(measured,parser="pypdf",parser_version=version,
                                         page_count=len(result["pages"]))
        return dict(observations,pages=result["pages"])
