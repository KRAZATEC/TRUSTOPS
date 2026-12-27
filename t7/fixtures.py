"""Deterministic, synthetic PDF generator. Action dictionaries contain no executable code."""
import zlib

def stream(body,extra=b""):
    return b"<< "+extra+b" /Length %d >>\nstream\n"%len(body)+body+b"\nendstream"

def pdf(lines=("PAGE_ONE","PAGE_TWO"),extra="",annotation="",expand=0,size=0,encrypted=False):
    count=len(lines)
    # 1 catalog, 2 pages, 3 font, 4 image, 5 annotation, 6 optional stream, 7 cmap
    objects=[f"<< /Type /Catalog /Pages 2 0 R {extra} >>".encode(),
        ("<< /Type /Pages /Kids ["+" ".join(f"{8+i*2} 0 R" for i in range(count))+f"] /Count {count} >>").encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 7 0 R >>",
        stream(b"\xff",b"/Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8"),
        (annotation or "<< >>").encode(),b"<< >>",
        stream(b"begincmap\n2 beginbfchar\n<7e> <2003>\n<7c> <200B>\nendbfchar\nendcmap")]
    for i,line in enumerate(lines):
        ref=" /Annots [5 0 R]" if i==0 and annotation else ""
        objects.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
          "<< /Font << /F1 3 0 R >> /XObject << /Im 4 0 R >> >>"
          f" /Contents {9+i*2} 0 R{ref} >>").encode())
        content=b"/Im Do" if line is None else b"BT /F1 12 Tf 72 700 Td ("+line.encode()+b") Tj ET"
        objects.append(stream(content))
    if expand:
        overhead=sum(len(o.split(b"\nstream\n")[1].split(b"\nendstream")[0]) for o in objects if b"\nstream\n" in o)
        objects[5]=stream(zlib.compress(b" "*(expand-overhead)),b"/Filter /FlateDecode")
    trailer=""
    if encrypted:
        objects[5]=b"<< /Filter /Standard /V 1 /R 2 /O <"+b"00"*32+b"> /U <"+b"00"*32+b"> /P -4 >>"
        trailer=" /Encrypt 6 0 R /ID [<12345678><12345678>]"
    data=bytearray(b"%PDF-1.7\n")
    offsets=[]
    for n,obj in enumerate(objects,1):
        offsets.append(len(data))
        data.extend(f"{n} 0 obj\n".encode()+obj+b"\nendobj\n")
    tail=bytearray(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        tail.extend(f"{offset:010d} 00000 n \n".encode())
    tail.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R{trailer} >>\nstartxref\n".encode())
    if size:
        # Both byte-boundary cases have an eight-digit startxref.
        data.extend(b" "*(size-len(data)-len(tail)-15))
    result=bytes(data+tail)+f"{len(data)}\n%%EOF\n".encode()
    assert not size or len(result)==size
    return result

def cases():
    yield "01-link",pdf(annotation="<< /Type /Annot /Subtype /Link /Rect [0 0 10 10] /A << /S /URI /URI (https://example.invalid/) >> >>"),["PAGE_ONE","PAGE_TWO"]
    yield "02-scan",pdf([None]),[""]
    yield "03-mixed",pdf(["FIRST","",None,"LAST"]),["FIRST","","","LAST"]
    yield "04-space",pdf(["~~~"]),["\u2003"*3]
    yield "04-format",pdf(["|"]),["\u200b"]
    yield "05-truncated",pdf()[:-32],"INVALID_PDF"
    yield "05-tree",pdf().replace(b"/Kids",b"/Lost"),"INVALID_PDF"
    yield "06-encrypted",pdf(encrypted=True),"ENCRYPTED"
    yield "07-positive",pdf(),"MALWARE"
    for name,field in dict(js="/S /JavaScript",opening="/OpenAction []",additional="/AA << >>",
        launch="/S /Launch",attachment="/Subtype /FileAttachment",embedded="/Type /EmbeddedFile",
        media="/Subtype /RichMedia",remote="/S /GoToR",external="/FS /URL",form="/AcroForm << >>",xfa="/XFA []").items():
        yield "08-"+name,pdf(extra="/Marker 5 0 R",annotation="<< "+field+" >>"),"ACTIVE_CONTENT"
    for delta in (0,1):
        normal=["PAGE_ONE","PAGE_TWO"]
        yield "09-bytes"+str(delta),pdf(size=(10<<20)+delta),"RESOURCE_LIMIT" if delta else normal
        yield "09-expanded"+str(delta),pdf(extra="/Metadata 6 0 R",expand=(50<<20)+delta),"RESOURCE_LIMIT" if delta else normal
        for label,lines,code in [
            ("pages",["X"]*(100+delta),"RESOURCE_LIMIT"),
            ("page-text",["A"*(100000+delta)],"RESULT_LIMIT"),
            ("all-text",["A"*20000]*99+["A"*(20000+delta)],"RESULT_LIMIT")]:
            yield "09-"+label+str(delta),pdf(lines),code if delta else lines
    yield "09-split",pdf(["Z"*2001]),["Z"*2001]
    maximum=["A"*20001]*99+["A"*19901]
    yield "09-1099-chunks",pdf(maximum),maximum
    yield "09-1100-chunks",pdf(["A"*20001]*100),"RESULT_LIMIT"
    yield "09-1101-chunks",pdf(["A"*20001]*99+["A"*22001]),"RESULT_LIMIT"
    yield "10-signature",b"invalid","INVALID_PDF"
    for name in ("generation","length","sha256","scan","parse"):
        yield "11-"+name,pdf(),"DIGEST_MISMATCH"
    yield "12-outage",pdf(),"SCANNER_UNAVAILABLE"
    yield "12-timeout",pdf(),"PARSER_TIMEOUT"
    yield "12-resource",pdf(["X"]*101),"RESOURCE_LIMIT"
