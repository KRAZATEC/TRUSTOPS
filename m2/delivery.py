"""Only the generated single-sheet Controls template is supported."""
from hashlib import sha256
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from workbook import workbook,S
from fastapi import HTTPException

def guard(condition):
    if not condition:
        raise HTTPException(409)

def render(db,org,state,form,template):
    kind,digest,mapping=db.execute("""select x.kind,x.digest,m.spec from survey.forms f
      join survey.files x on (x.org,x.form,x.n)=(f.org,f.id,f.file_no)
      join survey.mappings m on (m.org,m.form,m.file_no,m.n)=(f.org,f.id,f.file_no,f.map_no)
      where f.org=%s and f.id=%s""",(org,state["form"])).fetchone()
    guard(kind=="xlsx" and digest==sha256(template).digest() and mapping["sheet"]==1)
    columns=mapping["columns"]
    guard(columns["question"]=="B" and columns["answer"]=="D")
    rows=workbook(template)[0]["rows"]
    expected={r["row"]:r["cells"] for r in rows[1:]}
    manifest=dict(template=digest.hex(),cells={},excluded=[])
    seen=set()
    for q in form["items"]:
        guard(len(q["sources"])==1)
        original=form["originals"][q["sources"][0]]
        row=original["locator"]["row"]
        guard(row in expected and row not in seen and not expected[row]["D"])
        seen.add(row)
        if q["excluded"]:
            guard(not q.get("required"))
            manifest["excluded"].append(dict(row=row,reason="Excluded during question review"))
            continue
        answer=state["items"][q["id"]]["answer"]
        guard(answer and answer["review"]=="approved" and answer["validated"]=="supported")
        guard(q["text"]==original["text"] and answer["answer"] in ("Yes","No","Yes.","No."))
        expected[row]["D"]=answer["answer"]
        manifest["cells"]["D"+str(row)]=dict(question=q["id"],approval=answer["seq"],
            revision=answer["revision"],retrieval=answer["retrieval"]["id"])
    guard(manifest["cells"] and seen==set(expected))
    out=BytesIO()
    with ZipFile(BytesIO(template)) as src,ZipFile(out,"w") as dest:
        for entry in src.infolist():
            raw=src.read(entry)
            if entry.filename=="xl/worksheets/sheet1.xml":
                root=ET.fromstring(raw)
                for cell in root.iter(S+"c"):
                    ref=cell.attrib["r"]
                    if ref in manifest["cells"]:
                        cell.find(S+"is/"+S+"t").text=expected[int(ref[1:])]["D"]
                raw=ET.tostring(root,encoding="utf-8")
            dest.writestr(entry,raw)
    result=out.getvalue()
    guard(workbook(result)[0]["rows"]==rows)
    manifest["sha256"]=sha256(result).hexdigest()
    return result,manifest
