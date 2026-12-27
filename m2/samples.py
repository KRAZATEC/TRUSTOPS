"""Synthetic fixtures only. No browser-provided bytes enter this module."""
from io import BytesIO
from zipfile import ZipFile
from xml.sax.saxutils import escape
from workbook import S,R,P,C,letters
from fixtures import pdf

def xlsx(rows=None,hidden=False,formula=False):
    rows=rows or [["ID","Question","Category","Answer"],["1","Is MFA enforced?","Access",""],["2","Is MFA enforced?","Access",""]]
    data=BytesIO()
    with ZipFile(data,"w") as z:
        z.writestr("[Content_Types].xml",f'<Types xmlns="{C[1:-1]}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        for name,kind,target in [("_rels/.rels","officeDocument","xl/workbook.xml"),("xl/_rels/workbook.xml.rels","worksheet","worksheets/sheet1.xml")]:
            z.writestr(name,f'<Relationships xmlns="{P[1:-1]}"><Relationship Id="r1" Type="{R}/{kind}" Target="{target}"/></Relationships>')
        state="hidden" if hidden else "visible"
        z.writestr("xl/workbook.xml",f'<workbook xmlns="{S[1:-1]}" xmlns:r="{R}"><sheets><sheet name="Controls" sheetId="1" state="{state}" r:id="r1"/></sheets></workbook>')
        body=""
        for n,row in enumerate(rows,1):
            body+=f'<row r="{n}">'
            for j,val in enumerate(row,1):
                tag="<f>1+1</f>" if formula else ""
                body+=f'<c r="{letters(j)}{n}" t="inlineStr">{tag}<is><t>{escape(val)}</t></is></c>'
            body+="</row>"
        z.writestr("xl/worksheets/sheet1.xml",f'<worksheet xmlns="{S[1:-1]}"><sheetData>{body}</sheetData></worksheet>')
    return data.getvalue()
