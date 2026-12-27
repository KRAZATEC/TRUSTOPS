"""Strict, text-oriented XLSX subset for synthetic mapping previews."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import re
from xml.etree import ElementTree as ET

S="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P="{http://schemas.openxmlformats.org/package/2006/relationships}"
C="{http://schemas.openxmlformats.org/package/2006/content-types}"

def require(ok):
    if not ok:
        raise ValueError("unsupported workbook")

def letters(n):
    out=""
    while n:
        n,k=divmod(n-1,26)
        out=chr(65+k)+out
    return out

def workbook(data):
    require(0<len(data)<=10<<20)
    with ZipFile(BytesIO(data)) as z:
        members=z.infolist()
        require(len(members)<=64 and sum(m.file_size for m in members)<=50<<20)
        parts={}
        for m in members:
            name=m.filename
            require(name not in parts and name==m.orig_filename and not m.flag_bits&1)
            require(m.compress_type in (ZIP_STORED,ZIP_DEFLATED) and m.file_size<=100*m.compress_size)
            require(re.fullmatch(r'\[Content_Types\]\.xml|_rels/\.rels|docProps/(core|app)\.xml|xl/(_rels/workbook\.xml\.rels|workbook\.xml|styles\.xml|sharedStrings\.xml|theme/theme1\.xml|worksheets/sheet[1-9][0-9]?\.xml)',name))
            raw=z.read(m).decode("utf-8-sig")
            require("<!" not in raw and "\x00" not in raw)
            parts[name]=ET.fromstring(raw)
    types=parts["[Content_Types].xml"]
    require(types.tag==C+"Types")
    mime={e.get("PartName"):e.get("ContentType") for e in types.findall(C+"Override")}
    require(mime.get("/xl/workbook.xml")=="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml")
    require(all("macro" not in e.get("ContentType","").lower() for e in types))
    def rels(path):
        root=parts[path]
        require(root.tag==P+"Relationships")
        d={}
        for e in root:
            key=e.get("Id")
            require(key and key not in d and e.tag==P+"Relationship" and e.get("TargetMode","Internal")=="Internal")
            target=e.attrib["Target"]
            require(":" not in target and ".." not in target)
            d[key]=(e.attrib["Type"],target)
        return d
    require(any(t==R+"/officeDocument" and v.lstrip("/")=="xl/workbook.xml" for t,v in rels("_rels/.rels").values()))
    refs=rels("xl/_rels/workbook.xml.rels")
    require(all(t in {R+"/"+k for k in ("worksheet","sharedStrings","theme","styles")} for t,v in refs.values()))
    book=parts["xl/workbook.xml"]
    require(book.tag==S+"workbook" and book.find(S+"externalReferences") is None and book.find(S+"definedNames") is None)
    sheets=book.find(S+"sheets")
    require(1<=len(sheets)<=10)
    def string(e):
        val="".join(t.text or "" for t in e.iter(S+"t"))
        require(len(val)<=8192)
        return val
    shared=[]
    if "xl/sharedStrings.xml" in parts:
        table=parts["xl/sharedStrings.xml"]
        require(table.tag==S+"sst" and len(table)<=100000)
        shared=[string(e) for e in table]
    out=[]
    seen=set()
    budget=0
    for sheet in sheets:
        label=sheet.attrib["name"]
        require(sheet.tag==S+"sheet" and sheet.get("state","visible")=="visible" and 0<len(label)<=31)
        require(label.casefold() not in {s["name"].casefold() for s in out})
        kind,path=refs[sheet.attrib["{"+R+"}id"]]
        path=path[1:] if path.startswith("/") else "xl/"+path
        require(kind==R+"/worksheet" and path not in seen and path.startswith("xl/worksheets/"))
        require(mime.get("/"+path)=="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")
        seen.add(path)
        root=parts[path]
        require(root.tag==S+"worksheet" and len(root.findall(S+"sheetData"))==1)
        for el in root.iter():
            require(el.tag not in {S+k for k in ("f","mergeCells","hyperlinks","oleObjects","drawing","controls","tableParts")})
            require(el.get("hidden","0") in ("0","false"))
        rows=[]
        for row in root.find(S+"sheetData"):
            n=int(row.attrib["r"])
            require(row.tag==S+"row" and 1<=n<=10000 and (not rows or n>rows[-1]["row"]))
            cells={}
            for cell in row:
                ref=cell.attrib["r"]
                match=re.fullmatch(r"([A-Z]{1,2})([1-9][0-9]*)",ref)
                require(cell.tag==S+"c" and match and int(match[2])==n)
                col=match[1]
                require(col not in cells and col in COLUMNS)
                typ=cell.get("t","n")
                value=cell.findtext(S+"v","")
                if typ=="s":
                    require(value.isdecimal() and int(value)<len(shared))
                    value=shared[int(value)]
                elif typ=="inlineStr":
                    value=string(cell.find(S+"is"))
                else:
                    require(typ in ("n","b","str"))
                budget+=len(value)+16
                require(len(value)<=8192 and budget<=2000000)
                cells[col]=value
            rows.append(dict(row=n,cells=cells))
        require(len(rows)>=2)
        out.append(dict(name=label,rows=rows))
    require(seen=={k for k in parts if k.startswith("xl/worksheets/")})
    return out

COLUMNS=[letters(n) for n in range(1,101)]
