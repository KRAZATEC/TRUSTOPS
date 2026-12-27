from samples import xlsx
from preview import preview,measure

def clean(source):
    return dict(**measure(source),verdict="clean")

def reject(data,kind="xlsx",scanner=clean):
    try:
        preview(data,kind,scanner)
    except ValueError:
        return
    raise AssertionError("unexpected acceptance")

book=xlsx()
assert preview(book,"xlsx",clean)["sheets"][0]["rows"][1]["cells"]["B"]=="Is MFA enforced?"
for bad in (b"bad",book[:-60],xlsx(hidden=True),xlsx(formula=True),b"x"*((10<<20)+1),
            xlsx([["One"],["x"*8193]]),xlsx([["One"],["x"]*101])):
    reject(bad)
encrypted=bytearray(book)
for marker,offset in [(b"PK\x03\x04",6),(b"PK\x01\x02",8)]:
    encrypted[encrypted.index(marker)+offset]|=1
reject(bytes(encrypted))
reject(book,"xlsm")
reject(book,scanner=lambda _:dict(verdict="infected"))
assert len(preview(xlsx([["Question","Question"],["A","B"]]),"xlsx",clean)["sheets"][0]["rows"][0]["cells"])==2
print("XLSX bounded preview, ambiguous headers, malformed, encrypted, hidden, formula and scan denials PASS")
csv=preview(b'Question,,Question\r\n"one,\ntwo",=1+1,three\r\n',"csv",clean)["sheets"][0]
assert csv["rows"][1]==dict(row=2,end_line=3,cells={"A":"one,\ntwo","B":"=1+1","C":"three"})
for bad in (b"a,b\nx",b"a\n\xff",b'a\n"missing',b"a\n\x00",b"a\n"+b"x"*8193):
    reject(bad,"csv")
print("CSV UTF-8, multiline, duplicate and empty headers, literal formula and ragged row checks PASS")
from fixtures import pdf
rows=preview(pdf(("Question one? Question two?","Other?")),"pdf",clean)["sheets"][0]["rows"]
assert len(rows)==2 and rows[0]["cells"]["A"].count("?")==2
assert all(r["uncertain"] and r["end"]==len(r["cells"]["A"]) and r["row"]==i for i,r in enumerate(rows,1))
for bad in (b"not PDF",pdf(encrypted=True),pdf(extra="/OpenAction 4 0 R"),pdf((" ",))):
    reject(bad,"pdf")
print("PDF isolated page preview, original offsets, uncertain boundaries and denied inputs PASS")
