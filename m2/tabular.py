import codecs
import csv
from io import StringIO
import json
import sys
import encodings.cp437
from parse_pdf import confine
from workbook import workbook,require,COLUMNS

def comma(data):
    csv.field_size_limit(8192)
    text=data.decode("utf-8-sig")
    require("\x00" not in text)
    reader=csv.reader(StringIO(text,newline=""),strict=True)
    rows=[]
    size=0
    for i,fields in enumerate(reader,1):
        if i==1:
            width=len(fields)
            require(1<=width<=100)
        require(i<=10000 and len(fields)==width)
        size+=sum(len(x)+16 for x in fields)
        require(size<=2000000)
        rows.append(dict(row=i,end_line=reader.line_num,cells=dict(zip(COLUMNS,fields))))
    require(len(rows)>=2)
    return [dict(name="CSV",rows=rows)]

if __name__=="__main__":
    codecs.lookup("utf-8-sig")
    confine()
    try:
        data=sys.stdin.buffer.read((10<<20)+1)
        result=comma(data) if sys.argv[1]=="csv" else workbook(data)
        sys.stdout.buffer.write(json.dumps(result).encode())
    except Exception:
        sys.exit(2)
